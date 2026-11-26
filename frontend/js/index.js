/**
 * LittleCare Frontend JavaScript Master Barrel
 * 
 * Re-exports all core configuration, API client, utilities, authentication,
 * session management, parent portal, doctor portal, and administrator modules.
 * 
 * Can be imported via ES Modules:
 *   import { LittleCare } from './js/index.js';
 *   // or
 *   import { api, auth, session, parent, doctor, admin, utils } from './js/index.js';
 */

// 1. Re-export all named exports from core modules
export * from './config.js';
export * from './api.js';
export * from './utils.js';
export * from './session.js';
export * from './auth.js';

// 2. Import namespaces for structured export
import { config, ENDPOINTS, setApiBaseUrl, setSupabaseConfig } from './config.js';
import { api, ApiError, setTokenProvider, onUnauthorized, request } from './api.js';
import * as utils from './utils.js';
import * as session from './session.js';
import * as auth from './auth.js';

// Parent Modules
import * as parentDashboard from './parent/dashboard.js';
import * as parentChildren from './parent/children.js';
import * as parentRecords from './parent/records.js';
import * as parentGrowth from './parent/growth.js';
import * as parentImmunizations from './parent/immunizations.js';
import * as parentAppointments from './parent/appointments.js';
import * as parentAi from './parent/ai.js';
import * as parentNotifications from './parent/notifications.js';

// Doctor Modules
import * as doctorDashboard from './doctor/dashboard.js';
import * as doctorSchedule from './doctor/schedule.js';
import * as doctorPatients from './doctor/patients.js';
import * as doctorAppointments from './doctor/appointments.js';
import * as doctorConsultations from './doctor/consultations.js';
import * as doctorNotes from './doctor/notes.js';
import * as doctorProfile from './doctor/profile.js';

// Admin Modules
import * as adminDashboard from './admin/dashboard.js';
import * as adminVerifications from './admin/verifications.js';
import * as adminUsers from './admin/users.js';
import * as adminConsultations from './admin/consultations.js';
import * as adminAuditLogs from './admin/auditLogs.js';
import * as adminNotifications from './admin/notifications.js';

// Explicitly export namespaces
export { auth, session, utils };

// Grouped Parent Portal Namespace
export const parent = Object.freeze({
  ...parentDashboard,
  ...parentChildren,
  ...parentRecords,
  ...parentGrowth,
  ...parentImmunizations,
  ...parentAppointments,
  ...parentAi,
  ...parentNotifications
});

// Grouped Doctor Portal Namespace
export const doctor = Object.freeze({
  ...doctorDashboard,
  ...doctorSchedule,
  ...doctorPatients,
  ...doctorAppointments,
  ...doctorConsultations,
  ...doctorNotes,
  ...doctorProfile
});

// Grouped Administrator Portal Namespace
export const admin = Object.freeze({
  ...adminDashboard,
  ...adminVerifications,
  ...adminUsers,
  ...adminConsultations,
  ...adminAuditLogs,
  ...adminNotifications
});

// Unified LittleCare Master Object
export const LittleCare = Object.freeze({
  config,
  ENDPOINTS,
  setApiBaseUrl,
  setSupabaseConfig,
  api,
  ApiError,
  request,
  utils,
  session,
  auth,
  parent,
  doctor,
  admin
});

// Expose on window in browser environments for convenient non-module scripts
if (typeof window !== 'undefined') {
  window.LittleCare = LittleCare;
}

export default LittleCare;
