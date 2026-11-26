/**
 * LittleCare Doctor Portal — Dashboard Module
 * 
 * Fetches clinical metrics, today's appointment schedule summary,
 * pending booking approval count, and active patient volume.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';

/**
 * Retrieves the doctor portal dashboard summary.
 *
 * @returns {Promise<object>} Dashboard metrics:
 * {
 *   today: {
 *     total: number,
 *     completed: number
 *   },
 *   pending_requests: {
 *     count: number,
 *     items: Array<object>
 *   },
 *   total_patients: {
 *     count: number,
 *     new_this_month: number
 *   },
 *   completed_this_month: number,
 *   todays_schedule: Array<{
 *     id: string,
 *     time: string,
 *     baby_name: string,
 *     sex: string,
 *     age_label: string,
 *     type: string,
 *     mode: string,
 *     status: string
 *   }>
 * }
 */
export async function getDoctorDashboard() {
  const response = await api.get(ENDPOINTS.DOCTOR_PORTAL.DASHBOARD);
  return response.data;
}
