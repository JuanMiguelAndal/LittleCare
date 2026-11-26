/**
 * LittleCare Doctor Portal — Consultation Notes Module
 * 
 * Manages clinical consultation notes drafting, confidential private notes,
 * and permanent snapshot finalization for medico-legal compliance.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';

/**
 * Retrieves consultation notes for an appointment.
 * For the assigned doctor, the response includes confidential private_notes.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @returns {Promise<object>} Consultation notes object
 */
export async function getDoctorConsultationNotes(appointmentId) {
  if (!appointmentId) throw new Error('appointmentId is required.');
  const response = await api.get(ENDPOINTS.APPOINTMENTS.NOTES(appointmentId));
  return response.data;
}

/**
 * Saves draft clinical consultation notes.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @param {object} notesData
 * @param {string} notesData.diagnosis - Clinical diagnosis / assessment (required)
 * @param {string} [notesData.treatmentPlan] - Recommendations and follow-up plan
 * @param {Array<object>} [notesData.prescriptions] - Prescribed medications
 * @param {string} [notesData.privateNotes] - Confidential doctor-only notes (hidden from parents)
 * @returns {Promise<object>} Saved consultation notes object
 */
export async function saveDraftNotes(appointmentId, {
  diagnosis,
  recommendations = null,
  followUpDate = null,
  privateNotes = null
} = {}) {
  if (!appointmentId) throw new Error('appointmentId is required.');

  if (!diagnosis || !diagnosis.trim()) {
    throw new Error('Diagnosis is required to save consultation notes.');
  }

  const payload = {
    diagnosis: diagnosis.trim(),
    recommendations: recommendations ? recommendations.trim() : null,
    follow_up_date: followUpDate || null,
    private_notes: privateNotes ? privateNotes.trim() : null
  };

  const response = await api.put(
    ENDPOINTS.APPOINTMENTS.NOTES(appointmentId),
    payload
  );

  return response.data;
}

/**
 * Finalizes and permanently locks consultation notes.
 * Once finalized, notes cannot be edited, establishing an immutable clinical snapshot.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @returns {Promise<object>} Finalized consultation notes object with is_finalized: true
 */
export async function finalizeNotes(appointmentId) {
  if (!appointmentId) throw new Error('appointmentId is required.');
  const response = await api.post(ENDPOINTS.APPOINTMENTS.FINALIZE_NOTES(appointmentId));
  return response.data;
}
