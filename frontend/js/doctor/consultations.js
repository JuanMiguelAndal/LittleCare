/**
 * LittleCare Doctor Portal — Consultations Lifecycle Module
 * 
 * Manages clinical consultation state transitions (starting, completing sessions)
 * and clinical action helpers (recording checkups, growth, and vaccines during consultation).
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';

/**
 * Transitions an appointment from 'confirmed' to 'in_progress'.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @returns {Promise<object>} Updated appointment object with status: "in_progress"
 */
export async function startConsultation(appointmentId) {
  if (!appointmentId) throw new Error('appointmentId is required.');
  const response = await api.post(ENDPOINTS.APPOINTMENTS.START(appointmentId));
  return response.data;
}

/**
 * Completes a consultation session.
 * 
 * @param {string} appointmentId - Appointment UUID
 * @returns {Promise<object>} Updated appointment object with status: "completed"
 */
export async function completeConsultation(appointmentId) {
  if (!appointmentId) throw new Error('appointmentId is required.');
  const response = await api.post(ENDPOINTS.APPOINTMENTS.COMPLETE(appointmentId));
  return response.data;
}

/**
 * Convenience helper: Records a clinical growth measurement taken during consultation.
 * 
 * @param {string} childId - Child UUID
 * @param {string} appointmentId - Appointment UUID
 * @param {object} metrics - { measuredOn, weightKg, lengthCm, headCircCm, notes }
 * @returns {Promise<object>} Created growth record
 */
export async function recordConsultationGrowth(childId, appointmentId, metrics) {
  if (!childId || !appointmentId) {
    throw new Error('childId and appointmentId are required.');
  }
  if (!metrics || typeof metrics !== 'object') {
    throw new Error('Valid growth metrics are required.');
  }

  const payload = {
    measured_on: metrics.measuredOn || new Date().toISOString().split('T')[0],
    weight_kg: metrics.weightKg !== null && metrics.weightKg !== undefined ? Number(metrics.weightKg) : null,
    length_cm: metrics.lengthCm !== null && metrics.lengthCm !== undefined ? Number(metrics.lengthCm) : null,
    head_circ_cm: metrics.headCircCm !== null && metrics.headCircCm !== undefined ? Number(metrics.headCircCm) : null,
    notes: metrics.notes || null,
    appointment_id: appointmentId
  };

  const response = await api.post(ENDPOINTS.RECORDS.GROWTH(childId), payload);
  return response.data;
}

/**
 * Convenience helper: Records a doctor-verified vaccine dose administered during consultation.
 * Sets verified_by_doctor = true on backend.
 * 
 * @param {string} childId - Child UUID
 * @param {string} appointmentId - Appointment UUID
 * @param {object} vaccineData - { vaccineId, doseNumber, administeredOn, lotNumber }
 * @returns {Promise<object>} Created immunization record
 */
export async function recordConsultationVaccine(childId, appointmentId, vaccineData) {
  if (!childId || !appointmentId) {
    throw new Error('childId and appointmentId are required.');
  }

  if (!vaccineData || typeof vaccineData !== 'object') {
    throw new Error('Valid vaccine data is required.');
  }

  if (!vaccineData.vaccineId || !vaccineData.doseNumber) {
    throw new Error('vaccineId and doseNumber are required.');
  }

  const payload = {
    vaccine_id: Number(vaccineData.vaccineId),
    dose_number: Number(vaccineData.doseNumber),
    administered_on: vaccineData.administeredOn || new Date().toISOString().split('T')[0],
    lot_number: vaccineData.lotNumber || null,
    appointment_id: appointmentId
  };

  const response = await api.post(ENDPOINTS.IMMUNIZATIONS.CHILD_IMMUNIZATIONS(childId), payload);
  return response.data;
}
