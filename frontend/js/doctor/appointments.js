/**
 * LittleCare Doctor Portal — Appointment Management Module
 * 
 * Manages doctor appointment review, approval, and rejection.
 * Approving an appointment automatically provisions clinical record_access_grants.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString, extractPagination } from '../utils.js';

/**
 * Lists appointments assigned to the logged-in doctor.
 * 
 * @param {object} [filters={}]
 * @param {'pending'|'confirmed'|'declined'|'in_progress'|'completed'|'cancelled'} [filters.status]
 * @param {number} [filters.page=1]
 * @param {number} [filters.pageSize=20]
 * @returns {Promise<object>} { items, page, total, counts }
 */
export async function listDoctorAppointments({
  status = null,
  page = 1,
  pageSize = 20
} = {}) {
  const query = buildQueryString({
    status: status || null,
    page,
    page_size: pageSize
  });

  const response = await api.get(`${ENDPOINTS.APPOINTMENTS.BASE}${query}`);
  return extractPagination(response);
}

/**
 * Retrieves details for a specific appointment.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @returns {Promise<object>} Appointment object
 */
export async function getDoctorAppointmentDetail(appointmentId) {
  if (!appointmentId) throw new Error('appointmentId is required.');
  const response = await api.get(ENDPOINTS.APPOINTMENTS.DETAIL(appointmentId));
  return response.data;
}

/**
 * Approves a pending appointment booking.
 * 
 * Side Effect: Backend automatically provisions an active record_access_grants
 * entry (scope = 'basic'), enabling the doctor to view the child's medical history.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @returns {Promise<object>} Updated appointment object with status: "confirmed"
 */
export async function approveAppointment(appointmentId) {
  if (!appointmentId) throw new Error('appointmentId is required.');
  const response = await api.post(ENDPOINTS.APPOINTMENTS.APPROVE(appointmentId));
  return response.data;
}

/**
 * Declines a pending appointment booking with an explanatory reason.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @param {string} reason - Reason for declining booking
 * @returns {Promise<object>} Updated appointment object with status: "cancelled"
 */
export async function declineAppointment(appointmentId, reason) {
  if (!appointmentId || !reason) {
    throw new Error('appointmentId and reason are required.');
  }

  const response = await api.post(ENDPOINTS.APPOINTMENTS.DECLINE(appointmentId), {
    reason: reason.trim()
  });
  return response.data;
}
