/**
 * LittleCare Administrator Portal — Audit Logs Module
 * 
 * Provides access to immutable system activity and record access audit events.
 * Surfaces recent security logs and formats action descriptions.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';

/**
 * Retrieves recent platform audit activity from the administrator dashboard.
 * Backend surfaces recent immutable audit logs under dashboard.recent_activity.
 * 
 * @returns {Promise<Array<object>>} Recent audit events list
 */
export async function getRecentAuditLogs() {
  const response = await api.get(ENDPOINTS.ADMIN.DASHBOARD);
  const dashboardData = response.data || {};
  return dashboardData.recent_activity || [];
}

/**
 * Formats machine action tags into human-readable descriptions.
 * 
 * @param {string} action - Action identifier (e.g. 'child.read', 'appointment.approve')
 * @returns {string} Human-friendly description
 */
export function formatAuditAction(action) {
  const actionMap = {
    'child.read': 'Viewed Child Clinical Record',
    'child.create': 'Registered New Child Profile',
    'child.archive': 'Archived Child Profile',
    'appointment.approve': 'Approved Consultation Booking',
    'appointment.cancel': 'Cancelled Consultation Booking',
    'consultation_notes.finalize': 'Finalized Clinical Consultation Notes',
    'growth.create': 'Logged Growth Measurement',
    'growth.read': 'Viewed Growth Measurements',
    'immunization.create': 'Logged Administered Vaccine Dose',
    'immunizations.read': 'Viewed Immunization Ledger',
    'doctor.verify': 'Approved Doctor Medical Credentials',
    'doctor.reject': 'Rejected Doctor Verification Application',
    'user.suspend': 'Suspended User Account',
    'user.unsuspend': 'Reactivated User Account'
  };

  return actionMap[action] || action.replace(/[._]/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}
