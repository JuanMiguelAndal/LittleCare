/**
 * LittleCare Administrator Portal — Dashboard Module
 * 
 * Retrieves platform-wide system health, operational KPI statistics,
 * pending verification queues, monthly consultation trends, and recent audit activity.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';

/**
 * Retrieves the comprehensive administrator operational dashboard.
 * 
 * @returns {Promise<object>} Dashboard payload:
 * {
 *   stats: {
 *     total_users: number,
 *     new_users_this_week: number,
 *     verified_doctors: number,
 *     pending_verifications: number,
 *     consultations_this_month: number
 *   },
 *   pending_verifications: Array<object>,
 *   consultations_trend: Array<{ month: string, count: number }>,
 *   recent_activity: Array<{
  id: string,
  type: string,
  title: string,
  subtitle: string,
  time_ago: string
}>
 */
export async function getAdminDashboard() {
  const response = await api.get(ENDPOINTS.ADMIN.DASHBOARD);
  return response.data;
}
