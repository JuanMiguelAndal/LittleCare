/**
 * LittleCare Frontend Configuration Module
 * 
 * Central configuration for API endpoints, environments, headers, and timeouts.
 * Supports runtime environment detection and zero-build Vanilla JS integration.
 */

// Production and Local API Base URLs
const PRODUCTION_API_URL = 'https://littlecare-7mnn.onrender.com/api/v1';
const LOCAL_API_URL = 'http://127.0.0.1:5000/api/v1';

/**
 * Determine the default API base URL:
 * 1. Checks window.LITTLECARE_API_URL if injected by host HTML.
 * 2. Checks window.location.hostname (if local dev host, defaults to local API or Render).
 * 3. Defaults to Render production API.
 */
function resolveApiBaseUrl() {
  if (typeof window !== 'undefined' && window.LITTLECARE_API_URL) {
    return window.LITTLECARE_API_URL.replace(/\/+$/, '');
  }
  
  if (typeof window !== 'undefined' && window.location) {
    const host = window.location.hostname;
    // When running locally on 127.0.0.1 or localhost, default to production Render
    // unless explicitly overridden by window.LITTLECARE_USE_LOCAL_BACKEND = true
    if ((host === 'localhost' || host === '127.0.0.1') && window.LITTLECARE_USE_LOCAL_BACKEND) {
      return LOCAL_API_URL;
    }
  }

  return PRODUCTION_API_URL;
}

// Runtime configurable settings
export const config = {
  // Current active API base URL
  apiBaseUrl: resolveApiBaseUrl(),

  // Render cold start threshold is ~22 seconds; default to 35 seconds
  requestTimeoutMs: 35000,

  // Supabase Configuration
  supabase: {
    url: 'https://rnhfhoeyxennlwfhsbdu.supabase.co',
    anonKey: 'sb_publishable_8Z8WsSBVk9zYLydtv_cjug_I5ft3zRI'
  },

  // Default Request Headers
  headers: {
    'Content-Type': 'application/json',
    'Accept': 'application/json'
  },

  // Emergency contact placeholder caution (do not present as official crisis hotline)
  emergencyHotlinePlaceholder: '+63 2 8123 4567',
  nationalEmergencyNumber: '911'
};

/**
 * Configure the API base URL at runtime.
 * @param {string} url - New API base URL, e.g. 'http://127.0.0.1:5000/api/v1'
 */
export function setApiBaseUrl(url) {
  if (url && typeof url === 'string') {
    config.apiBaseUrl = url.replace(/\/+$/, '');
  }
}

/**
 * Configure Supabase credentials at runtime.
 * @param {string} url - Supabase project URL
 * @param {string} anonKey - Supabase publishable anon key
 */
export function setSupabaseConfig(url, anonKey) {
  if (url) config.supabase.url = url.replace(/\/+$/, '');
  if (anonKey) config.supabase.anonKey = anonKey;
}

/**
 * LittleCare API Endpoint Registry
 * Maps symbolic resource names to relative URL paths.
 */
export const ENDPOINTS = Object.freeze({
  // Public & System Endpoints
  PUBLIC: Object.freeze({
    HEALTH: '/health',
    DOCTORS: '/public/doctors',
    SPECIALTIES: '/public/specialties',
    CONTACT: '/public/contact',
    LEGAL: (docType) => `/public/legal/${encodeURIComponent(docType)}`
  }),

  // Authentication & Profile Endpoints
  AUTH: Object.freeze({
    REGISTER_PARENT: '/auth/register/parent',
    REGISTER_DOCTOR: '/auth/register/doctor',
    ME: '/me',
    DOCTOR_DOCS_UPLOAD_URL: '/auth/doctor-documents/upload-url',
    DOCTOR_DOCS: '/auth/doctor-documents'
  }),

  // Parent Portal & Children Endpoints
  PARENT: Object.freeze({
    DASHBOARD: '/parent/dashboard',
    CHILDREN: '/children',
    CHILD_DETAIL: (childId) => `/children/${encodeURIComponent(childId)}`,
    CHILD_PHOTO_UPLOAD_URL: (childId) => `/children/${encodeURIComponent(childId)}/photo-upload-url`
  }),

  // Clinical Records & Growth Endpoints
  RECORDS: Object.freeze({
    OVERVIEW: (childId) => `/children/${encodeURIComponent(childId)}/records/overview`,
    CHECKUPS: (childId) => `/children/${encodeURIComponent(childId)}/checkups`,
    MEDICAL_HISTORY: (childId) => `/children/${encodeURIComponent(childId)}/medical-history`,
    GROWTH: (childId) => `/children/${encodeURIComponent(childId)}/growth`,
    GROWTH_ITEM: (measurementId) => `/growth/${encodeURIComponent(measurementId)}`,
    GROWTH_PERCENTILES: (childId) => `/children/${encodeURIComponent(childId)}/growth/percentiles`
  }),

  // Vaccinations & Immunizations Endpoints
  IMMUNIZATIONS: Object.freeze({
    SCHEDULE: '/vaccines/schedule',
    CHILD_IMMUNIZATIONS: (childId) => `/children/${encodeURIComponent(childId)}/immunizations`,
    ITEM: (immunizationId) => `/immunizations/${encodeURIComponent(immunizationId)}`
  }),

  // Doctor Discovery & Directory
  DOCTORS: {
  LIST: '/doctors',
  DETAIL: (doctorId) => `/doctors/${encodeURIComponent(doctorId)}`,
  AVAILABILITY: (doctorId) => `/doctors/${encodeURIComponent(doctorId)}/availability`
},

  // Appointments Booking & Lifecycle
  APPOINTMENTS: Object.freeze({
    BASE: '/appointments',
    DETAIL: (appointmentId) => `/appointments/${encodeURIComponent(appointmentId)}`,
    CANCEL: (appointmentId) => `/appointments/${encodeURIComponent(appointmentId)}/cancel`,
    RESCHEDULE: (appointmentId) => `/appointments/${encodeURIComponent(appointmentId)}/reschedule`,
    APPROVE: (appointmentId) => `/appointments/${encodeURIComponent(appointmentId)}/approve`,
    DECLINE: (appointmentId) => `/appointments/${encodeURIComponent(appointmentId)}/decline`,
    START: (appointmentId) => `/appointments/${encodeURIComponent(appointmentId)}/start`,
    COMPLETE: (appointmentId) => `/appointments/${encodeURIComponent(appointmentId)}/complete`,
    NOTES: (appointmentId) => `/appointments/${encodeURIComponent(appointmentId)}/notes`,
    FINALIZE_NOTES: (appointmentId) => `/appointments/${encodeURIComponent(appointmentId)}/notes/finalize`
  }),

  // Doctor Clinical Portal
  DOCTOR_PORTAL: Object.freeze({
    DASHBOARD: '/doctor/dashboard',
    SCHEDULE: '/doctor/schedule',
    PATIENTS: '/doctor/patients',
    PATIENT_RECORD: (childId) => `/doctor/patients/${encodeURIComponent(childId)}`
  }),

  // Administrator Portal
  ADMIN: Object.freeze({
    DASHBOARD: '/admin/dashboard',
    VERIFICATIONS: '/admin/verifications',
    VERIFICATION_DETAIL: (appId) => `/admin/verifications/${encodeURIComponent(appId)}/documents`,
    APPROVE_DOCTOR: (appId) => `/admin/verifications/${encodeURIComponent(appId)}/approve`,
    REJECT_DOCTOR: (appId) => `/admin/verifications/${encodeURIComponent(appId)}/reject`,
    USERS: '/admin/users',
    SUSPEND_USER: (userId) => `/admin/users/${encodeURIComponent(userId)}/suspend`,
    UNSUSPEND_USER: (userId) => `/admin/users/${encodeURIComponent(userId)}/reactivate`,
    CONSULTATIONS: '/admin/consultations',
    AUDIT_LOGS: '/admin/audit-logs'
  }),

  // AI Pediatric Assistant
  AI: Object.freeze({
    CONVERSATIONS: '/ai/conversations',
    DELETE_CONVERSATION: (convId) => `/ai/conversations/${encodeURIComponent(convId)}`,
    MESSAGES: (convId) => `/ai/conversations/${encodeURIComponent(convId)}/messages`
  }),

  // Notifications
  NOTIFICATIONS: Object.freeze({
    BASE: '/notifications',
    MARK_READ: (notifId) => `/notifications/${encodeURIComponent(notifId)}/read`,
    MARK_ALL_READ: '/notifications/read-all'
  })
});
