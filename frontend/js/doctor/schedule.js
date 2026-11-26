/**
 * LittleCare Doctor Portal — Schedule & Availability Module
 * 
 * Manages doctor weekly schedule grid, time slot layouts,
 * and available consultation slot queries.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString } from '../utils.js';

/**
 * Retrieves the doctor's weekly consultation schedule grid.
 * 
 * @param {string} [weekStart=null] - YYYY-MM-DD string for Monday of the target week.
 *                                   If omitted, backend defaults to current week.
 * @returns {Promise<object>} Weekly schedule grid object with day-by-day appointments
 */
export async function getDoctorSchedule(weekStart = null) {
  const query = buildQueryString({ week_start: weekStart });
  const response = await api.get(`${ENDPOINTS.DOCTOR_PORTAL.SCHEDULE}${query}`);
  return response.data;
}

/**
 * Retrieves available consultation slots for a doctor within a date range.
 *
 * @param {string} doctorId - Doctor UUID
 * @param {string} from - Start date (YYYY-MM-DD)
 * @param {string} to - End date (YYYY-MM-DD)
 * @returns {Promise<object>} { doctor_id, from, to, slots }
 */
export async function getDoctorAvailability(doctorId, from, to) {
  if (!doctorId || !from || !to) {
    throw new Error('doctorId, from, and to are required.');
  }

  const query = buildQueryString({ from, to });

  const response = await api.get(
    `${ENDPOINTS.DOCTORS.AVAILABILITY(doctorId)}${query}`
  );

  return response.data;
}