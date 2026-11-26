/**
 * LittleCare Doctor Portal — Profile Module
 * 
 * Manages doctor public profile retrieval, credentials, clinic details, and updates.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';

/**
 * Retrieves a doctor's public directory profile, specialty, and clinic address.
 * 
 * @param {string} doctorId - Doctor UUID
 * @returns {Promise<object>} Doctor profile
 */
export async function getDoctorProfile(doctorId) {
  if (!doctorId) throw new Error('doctorId is required.');
  const response = await api.get(ENDPOINTS.DOCTORS.DETAIL(doctorId));
  return response.data;
}

/**
 * Updates the logged-in doctor's personal profile.
 *
 * @param {object} updates
 * @param {string} [updates.first_name]
 * @param {string} [updates.last_name]
 * @param {string} [updates.mobile]
 * @param {string} [updates.avatar_path]
 * @returns {Promise<object>} Updated profile object
 */
export async function updateDoctorProfile(updates) {
  const response = await api.patch(ENDPOINTS.AUTH.ME, updates);
  return response.data;
}
