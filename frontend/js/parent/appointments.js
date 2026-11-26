/**
 * LittleCare Parent Portal — Appointments & Booking Module
 * 
 * Manages doctor directory searching, slot availability lookups,
 * appointment booking, cancellation, rescheduling, and post-session notes review.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString, extractPagination } from '../utils.js';

/**
 * Searches the public directory of verified pediatricians.
 * 
 * @param {object} [filters={}]
 * @param {string} [filters.q] - Doctor name or clinic keywords
 * @param {number} [filters.specialtyId] - Pediatric specialty ID filter
 * @param {number} [filters.page=1]
 * @param {number} [filters.pageSize=20]
 * @returns {Promise<object>} { items, page, total, totalPages }
 */
export async function searchDoctors({
  q = null,
  specialtyId = null,
  page = 1,
  pageSize = 20
} = {}) {
  const query = buildQueryString({
    q: q ? q.trim() : null,
    specialty_id: specialtyId || null,
    page,
    page_size: pageSize
  });

  const response = await api.get(`${ENDPOINTS.PUBLIC.DOCTORS}${query}`, { skipAuth: true });
  return extractPagination(response);
}

/**
 * Retrieves the official list of pediatric medical specialties.
 * @returns {Promise<Array<object>>} List of specialties { id, name, description }
 */
export async function listSpecialties() {
  const response = await api.get(ENDPOINTS.PUBLIC.SPECIALTIES, { skipAuth: true });
  return response.data || [];
}

/**
 * Retrieves a doctor's detailed professional profile and clinic affiliations.
 * 
 * @param {string} doctorId - Doctor UUID
 * @returns {Promise<object>} Doctor profile
 */
export async function getDoctorDetail(doctorId) {
  if (!doctorId) throw new Error('doctorId is required.');
  const response = await api.get(ENDPOINTS.DOCTORS.DETAIL(doctorId));
  return response.data;
}

/**
 * Retrieves a doctor's available consultation slots within a date range.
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

/**
 * Books an appointment with a verified pediatrician.
 *
 * @param {object} bookingData
 * @param {string} bookingData.doctorId
 * @param {string} bookingData.childId
 * @param {string} bookingData.startsAt - ISO 8601 datetime with timezone
 * @param {'in_clinic'|'video'} bookingData.mode
 * @param {string} bookingData.reason
 * @param {string} [bookingData.parentNotes]
 * @returns {Promise<object>} Created appointment record
 */
export async function bookAppointment({
  doctorId,
  childId,
  startsAt,
  mode,
  reason,
  parentNotes = null
}) {
  if (!doctorId || !childId || !startsAt || !mode || !reason || !reason.trim()) {
    throw new Error('Doctor, child, appointment time, consultation mode, and reason are required.');
  }

  if (!['in_clinic', 'video'].includes(mode)) {
    throw new Error('Consultation mode must be in_clinic or video.');
  }

  const payload = {
    doctor_id: doctorId,
    child_id: childId,
    starts_at: startsAt,
    mode,
    reason: reason.trim(),
    parent_notes: parentNotes ? parentNotes.trim() : null
  };

  const response = await api.post(ENDPOINTS.APPOINTMENTS.BASE, payload);
  return response.data;
}

/**
 * Lists the authenticated parent's booked appointments with status counts.
 * 
 * @param {object} [filters={}]
 * @param {'pending'|'confirmed'|'in_progress'|'completed'|'cancelled'} [filters.status]
 * @param {number} [filters.page=1]
 * @param {number} [filters.pageSize=20]
 * @returns {Promise<object>} { items, page, total, counts: { all, upcoming, pending, completed, cancelled } }
 */
export async function listAppointments({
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
export async function getAppointmentDetail(appointmentId) {
  if (!appointmentId) throw new Error('appointmentId is required.');
  const response = await api.get(ENDPOINTS.APPOINTMENTS.DETAIL(appointmentId));
  return response.data;
}

/**
 * Cancels an upcoming or pending appointment.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @param {string} reason - Cancellation reason
 * @returns {Promise<object>} Updated appointment object with status: "cancelled"
 */
export async function cancelAppointment(appointmentId, reason) {
  if (!appointmentId || !reason || !reason.trim()) {
    throw new Error('appointmentId and cancellation reason are required.');
  }

  const response = await api.post(ENDPOINTS.APPOINTMENTS.CANCEL(appointmentId), {
    reason: reason.trim()
  });
  return response.data;
}

/**
 * Reschedules an appointment to a new date and time.
 *
 * @param {string} appointmentId - Appointment UUID
 * @param {string} startsAt - New ISO 8601 datetime with timezone
 * @returns {Promise<object>} Updated appointment record
 */
export async function rescheduleAppointment(appointmentId, startsAt) {
  if (!appointmentId || !startsAt) {
    throw new Error('appointmentId and startsAt are required.');
  }

  const response = await api.post(
    ENDPOINTS.APPOINTMENTS.RESCHEDULE(appointmentId),
    { starts_at: startsAt }
  );

  return response.data;
}

/**
 * Retrieves doctor consultation notes, diagnoses, and prescriptions after a session.
 * Note: Backend automatically strips doctor-only private notes from parent view.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @returns {Promise<object>} Consultation notes object
 */
export async function getConsultationNotes(appointmentId) {
  if (!appointmentId) throw new Error('appointmentId is required.');
  const response = await api.get(ENDPOINTS.APPOINTMENTS.NOTES(appointmentId));
  return response.data;
}
