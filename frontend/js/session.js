/**
 * LittleCare Session Management Module
 * 
 * Manages active user authentication state, token caching, role detection,
 * auth state subscriptions, and client-side route guards.
 * Integrates directly with api.js as the default token provider.
 */

import { setTokenProvider, onUnauthorized } from './api.js';

// Internal session state
let activeSession = null;
let activeUser = null;
let activeRole = null;
let authStateListeners = [];

// Storage keys
const STORAGE_KEY_USER = 'littlecare_user';
const STORAGE_KEY_ROLE = 'littlecare_role';

/**
 * Restore cached session from localStorage on startup if present.
 */
function initFromLocalStorage() {
  if (typeof window === 'undefined' || !window.localStorage) return;

  try {
    const cachedUser = localStorage.getItem(STORAGE_KEY_USER);
    const cachedRole = localStorage.getItem(STORAGE_KEY_ROLE);

    if (cachedUser) {
      activeUser = JSON.parse(cachedUser);
      activeRole = cachedRole || extractRoleFromUser(activeUser);
    }
  } catch (err) {
    console.warn('LittleCare Session: Failed to read local storage:', err);
  }
}

// Initialize on module load
initFromLocalStorage();

/**
 * Extracts the user role from user object metadata.
 * LittleCare backend sets app_metadata.role during registration.
 * 
 * @param {object} user - Supabase user object or backend profile
 * @returns {'parent'|'doctor'|'admin'|'user'}
 */

export function extractRoleFromUser(user) {
  if (!user) return null;

  return (
    user.role ||
    user.app_metadata?.role ||
    user.user_metadata?.role ||
    null
  );
}


/**
 * Returns the current active access token for Bearer authorization.
 * Used by api.js request engine.
 * 
 * @returns {string|null} Active JWT token string or null
 */
export function getAccessToken() {
  return activeSession?.access_token || null;
}

// Automatically wire getAccessToken as the token provider for api.js
setTokenProvider(getAccessToken);

// Handle 401 UNAUTHENTICATED notifications from api.js
onUnauthorized((error) => {
  console.warn(
    'LittleCare Session: Received 401 UNAUTHENTICATED. Clearing session.',
    error.message
  );

  activeSession = null;
  activeUser = null;
  activeRole = null;

  if (typeof window !== 'undefined' && window.localStorage) {
    try {
      localStorage.removeItem(STORAGE_KEY_USER);
      localStorage.removeItem(STORAGE_KEY_ROLE);
    } catch {}
  }

  notifyListeners('EXPIRED', {
    session: null,
    user: null,
    role: null
  });
});

/**
 * Updates the active session and notifies registered subscribers.
 * 
 * @param {object} session - Supabase session object or custom session { access_token, user }
 * @param {object} [userProfile=null] - Optional backend profile from /auth/me
 */

export function setSession(session, userProfile = null) {
  if (!session || !session.user) {
    clearSession();
    return;
  }

  activeSession = session;

  activeUser = userProfile
    ? { ...session.user, ...userProfile }
    : session.user;

  activeRole = extractRoleFromUser(activeUser);

  if (typeof window !== 'undefined' && window.localStorage) {
    try {
      localStorage.setItem(STORAGE_KEY_USER, JSON.stringify(activeUser));
      localStorage.setItem(STORAGE_KEY_ROLE, activeRole || '');
    } catch (storageErr) {
      console.warn('Failed to persist session to localStorage:', storageErr);
    }
  }

  notifyListeners('SIGNED_IN', {
    session: activeSession,
    user: activeUser,
    role: activeRole
  });
}


/**
 * Clears current session, tokens, and storage.
 */

export function clearSession() {
  activeSession = null;
  activeUser = null;
  activeRole = null;

  if (typeof window !== 'undefined' && window.localStorage) {
    try {
      localStorage.removeItem(STORAGE_KEY_USER);
      localStorage.removeItem(STORAGE_KEY_ROLE);
    } catch {}
  }

  notifyListeners('SIGNED_OUT', {
    session: null,
    user: null,
    role: null
  });
}


/**
 * Returns the current authenticated user object.
 * @returns {object|null}
 */
export function getCurrentUser() {
  return activeUser;
}

/**
 * Returns the active user role ('parent', 'doctor', 'admin', or null).
 * @returns {'parent'|'doctor'|'admin'|null}
 */
export function getCurrentRole() {
  return activeRole;
}

/**
 * Check if a user is currently authenticated.
 * @returns {boolean}
 */
export function isAuthenticated() {
  return Boolean(activeSession && activeSession.access_token);
}

/**
 * Role check helpers.
 */
export function isParent() {
  return activeRole === 'parent';
}

export function isDoctor() {
  return activeRole === 'doctor';
}

export function isAdmin() {
  return activeRole === 'admin';
}

/**
 * Checks whether the current user has access to a specific role tier.
 * @param {'parent'|'doctor'|'admin'} requiredRole
 * @returns {boolean}
 */
export function canAccess(requiredRole) {
  if (!isAuthenticated()) return false;
  if (!requiredRole) return true;
  return activeRole === requiredRole;
}

/**
 * Client-Side Route & Permission Guard.
 * Evaluates whether current user can view a page.
 * 
 * @param {object} options
 * @param {'parent'|'doctor'|'admin'} [options.role] - Required role
 * @param {string} [options.redirectUrl='/login'] - Redirect URL if unauthorized
 * @returns {boolean} True if authorized, false if redirected
 */
export function requireAuth({ role = null, redirectUrl = '/login' } = {}) {
  if (!isAuthenticated()) {
    if (typeof window !== 'undefined' && redirectUrl) {
      window.location.href = redirectUrl;
    }
    return false;
  }

  if (role && !canAccess(role)) {
    console.warn(`Access denied: Requires role "${role}", but current role is "${activeRole}".`);
    if (typeof window !== 'undefined') {
      window.location.href = '/unauthorized';
    }
    return false;
  }

  return true;
}

/**
 * Subscribes to authentication state changes.
 * 
 * @param {Function} callback - Called with (event, { session, user, role })
 * @returns {Function} Unsubscribe function
 */
export function onAuthChange(callback) {
  if (typeof callback === 'function') {
    authStateListeners.push(callback);
  }

  return () => {
    authStateListeners = authStateListeners.filter((cb) => cb !== callback);
  };
}

/**
 * Internal helper to notify all registered listeners.
 */
function notifyListeners(event, data) {
  for (const listener of authStateListeners) {
    try {
      listener(event, data);
    } catch (err) {
      console.error('Error in auth state listener:', err);
    }
  }
}
