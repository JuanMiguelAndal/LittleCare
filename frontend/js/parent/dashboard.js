/**
 * LittleCare Parent Portal — Dashboard Module
 * 
 * Fetches parent dashboard summary metrics, active child data,
 * growth highlights, and actionable 14-day vaccine due alerts.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString } from '../utils.js';

/**
 * Retrieves parent dashboard metrics for an active child or primary default child.
 * 
 * @param {string} [childId=null] - Optional child UUID. If omitted, backend defaults to primary baby.
 * @returns {Promise<object>} Dashboard metrics object
 */
export async function getDashboard(childId = null) {
  const query = buildQueryString({ child_id: childId });
  const endpoint = `${ENDPOINTS.PARENT.DASHBOARD}${query}`;
  const response = await api.get(endpoint);
  return response.data;
}

/**
 * Filters vaccines from dashboard response that require urgent attention.
 * 
 * @param {Array<object>} vaccinesDue - Array from dashboard.vaccines_due
 * @returns {object} { overdue: Array, dueSoon: Array, hasAlerts: boolean }
 */
export function categorizeVaccineAlerts(vaccinesDue = []) {
  if (!Array.isArray(vaccinesDue)) {
    return { overdue: [], dueSoon: [], hasAlerts: false };
  }

  const overdue = vaccinesDue.filter((v) => v.status === 'overdue');
  const dueSoon = vaccinesDue.filter((v) => v.status === 'due_soon');

  return {
    overdue,
    dueSoon,
    hasAlerts: overdue.length > 0 || dueSoon.length > 0
  };
}
