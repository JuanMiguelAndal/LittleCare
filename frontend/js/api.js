/**
 * LittleCare Universal API Client
 * 
 * Provides unified HTTP communication with Bearer token injection,
 * timeout handling (for Render cold starts), and normalized error handling.
 */

import { config, ENDPOINTS } from './config.js';

/**
 * Standardized LittleCare API Error.
 */
export class ApiError extends Error {
  /**
   * @param {string} message - Human-readable error description
   * @param {number} status - HTTP status code (400, 401, 403, 404, 500)
   * @param {string} code - Backend error code, e.g. 'UNAUTHENTICATED', 'FORBIDDEN'
   * @param {object} [details={}] - Optional validation field errors or metadata
   */
  constructor(message, status, code = 'UNKNOWN_ERROR', details = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details || {};
  }

  get isAuthError() {
    return this.status === 401 || this.code === 'UNAUTHENTICATED';
  }

  get isForbidden() {
    return this.status === 403 || this.code === 'FORBIDDEN' || this.code === 'UNVERIFIED_DOCTOR';
  }

  get isNotFound() {
    return this.status === 404 || this.code === 'NOT_FOUND';
  }

  get isValidationError() {
    return this.status === 400 || this.code === 'VALIDATION_ERROR';
  }

  get isConflict() {
    return this.status === 409 || this.code === 'CONFLICT';
  }

  get isServerError() {
    return this.status >= 500;
  }
}

// Token provider function (overridden by session.js / auth.js)
let tokenProvider = null;

// Unauthorized callback handler
let unauthorizedHandler = null;

/**
 * Register a token provider function that returns the active Supabase JWT string.
 * @param {Function} providerFn - Async or sync function returning string token or null
 */
export function setTokenProvider(providerFn) {
  if (typeof providerFn === 'function') {
    tokenProvider = providerFn;
  }
}

/**
 * Register a callback triggered when an API call returns 401 UNAUTHENTICATED.
 * @param {Function} handlerFn - Callback receiving the ApiError
 */
export function onUnauthorized(handlerFn) {
  if (typeof handlerFn === 'function') {
    unauthorizedHandler = handlerFn;
  }
}

/**
 * Core HTTP request execution engine.
 * 
 * @param {string} endpoint - Relative path (e.g. '/parent/dashboard') or absolute URL
 * @param {object} [options={}] - Request configuration
 * @param {string} [options.method='GET'] - HTTP method
 * @param {any} [options.body=null] - Request payload (objects will be JSON.stringify'd)
 * @param {object} [options.headers={}] - Custom headers
 * @param {number} [options.timeout] - Timeout in milliseconds
 * @param {boolean} [options.skipAuth=false] - If true, omits Authorization header
 * @returns {Promise<any>} Resolves with the parsed response object
 */
export async function request(endpoint, options = {}) {
  const {
    method = 'GET',
    body = null,
    headers = {},
    timeout = config.requestTimeoutMs,
    skipAuth = false
  } = options;

  // Resolve full URL
  const isAbsolute = /^https?:\/\//i.test(endpoint);
  const targetUrl = isAbsolute ? endpoint : `${config.apiBaseUrl}${endpoint}`;

  // Assemble headers
  const reqHeaders = {
    ...config.headers,
    ...headers
  };

  // Inject Bearer token if available and not skipped
const apiOrigin = new URL(config.apiBaseUrl).origin;
const targetOrigin = new URL(targetUrl).origin;

if (!skipAuth && tokenProvider && targetOrigin === apiOrigin) {
    try {
      const token = await tokenProvider();
      if (token && typeof token === 'string') {
        reqHeaders['Authorization'] = `Bearer ${token.trim()}`;
      }
    } catch (tokenErr) {
      console.warn('LittleCare API: Failed to resolve auth token:', tokenErr);
    }
  }

  // Setup abort controller for timeout
  const controller = new AbortController();
  const timeoutId = setTimeout(() => {
    controller.abort();
  }, timeout);

  // Prepare fetch configuration
  const fetchConfig = {
    method: method.toUpperCase(),
    headers: reqHeaders,
    signal: controller.signal
  };

  // Format request body
  if (body !== null && body !== undefined && fetchConfig.method !== 'GET' && fetchConfig.method !== 'HEAD') {
    if (body instanceof FormData || body instanceof Blob) {
      // Remove default application/json so browser sets proper boundary for multipart
      delete reqHeaders['Content-Type'];
      fetchConfig.body = body;
    } else {
      fetchConfig.body = typeof body === 'string' ? body : JSON.stringify(body);
    }
  }

  let response;
  try {
    response = await fetch(targetUrl, fetchConfig);
  } catch (networkErr) {
    clearTimeout(timeoutId);

    if (networkErr.name === 'AbortError') {
      throw new ApiError(
        `Request to ${endpoint} timed out after ${Math.round(timeout / 1000)}s. The backend may be experiencing a cold start.`,
        408,
        'REQUEST_TIMEOUT'
      );
    }

    throw new ApiError(
      `Network error: Unable to connect to LittleCare server (${networkErr.message}). Check internet connectivity or CORS settings.`,
      0,
      'NETWORK_ERROR'
    );
  } finally {
    clearTimeout(timeoutId);
  }

  // Parse response payload
  let payload = null;
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
  } else {
    // Non-JSON response text
    const text = await response.text().catch(() => '');
    payload = text ? { raw: text } : null;
  }

  // Handle HTTP error statuses
  if (!response.ok) {
    const errorBody = (payload && payload.error) || {};
    const message = errorBody.message || response.statusText || `HTTP ${response.status} Error`;
    const code = errorBody.code || `HTTP_${response.status}`;
    const details = errorBody.details || {};

    const apiError = new ApiError(message, response.status, code, details);

    // Trigger unauthorized callback on 401
    if (response.status === 401 && unauthorizedHandler && !skipAuth) {
      try {
        unauthorizedHandler(apiError);
      } catch (handlerErr) {
        console.error('Error in onUnauthorized handler:', handlerErr);
      }
    }

    throw apiError;
  }

  // HTTP 204 No Content
  if (response.status === 204 || !payload) {
    return { data: null };
  }

  return payload;
}

/**
 * Shorthand API methods.
 */
export const api = Object.freeze({
  /**
   * HTTP GET request.
   * @param {string} endpoint
   * @param {object} [options]
   */
  get: (endpoint, options = {}) => request(endpoint, { ...options, method: 'GET' }),

  /**
   * HTTP POST request.
   * @param {string} endpoint
   * @param {any} body
   * @param {object} [options]
   */
  post: (endpoint, body, options = {}) => request(endpoint, { ...options, method: 'POST', body }),

  /**
   * HTTP PUT request.
   * @param {string} endpoint
   * @param {any} body
   * @param {object} [options]
   */
  put: (endpoint, body, options = {}) => request(endpoint, { ...options, method: 'PUT', body }),

  /**
   * HTTP PATCH request.
   * @param {string} endpoint
   * @param {any} body
   * @param {object} [options]
   */
  patch: (endpoint, body, options = {}) => request(endpoint, { ...options, method: 'PATCH', body }),

  /**
   * HTTP DELETE request.
   * Note: LittleCare delete routes return HTTP 200 with JSON payload.
   * @param {string} endpoint
   * @param {object} [options]
   */
  delete: (endpoint, options = {}) => request(endpoint, { ...options, method: 'DELETE' }),

  /**
   * Check backend health and liveness probe.
   * @returns {Promise<boolean>} True if server responded 200 healthy.
   */
  checkHealth: async () => {
    try {
      const res = await request(ENDPOINTS.PUBLIC.HEALTH, { skipAuth: true, timeout: 15000 });
      return res?.data?.status === 'healthy';
    } catch {
      return false;
    }
  }
});
