/**
 * LittleCare Parent Portal — Vaccinations & Immunizations Module
 * 
 * Manages official Philippine pediatric immunization schedules,
 * child immunization ledgers, and vaccine dose administration logs.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';

/**
 * Retrieves the official Philippine national pediatric vaccination schedule.
 * @returns {Promise<Array<object>>} List of recommended vaccine milestones
 */
export async function getVaccineSchedule() {
  const response = await api.get(ENDPOINTS.IMMUNIZATIONS.SCHEDULE);
  return response.data || [];
}

/**
 * Retrieves a child's complete immunization ledger with computed status badges.
 * Status values: 'given', 'due', 'overdue', 'upcoming'.
 * 
 * @param {string} childId - Child UUID
 * @returns {Promise<Array<object>>} Chronological list of required doses
 */
export async function getChildImmunizations(childId) {
  if (!childId) throw new Error('childId is required.');
  const response = await api.get(ENDPOINTS.IMMUNIZATIONS.CHILD_IMMUNIZATIONS(childId));
  return response.data || [];
}

/**
 * Logs an administered vaccine dose for a child.
 * 
 * @param {string} childId - Child UUID
 * @param {object} doseData
 * @param {number} doseData.vaccineId - Vaccine ID from schedule
 * @param {number} doseData.doseNumber - Dose sequence number (1, 2, 3...)
 * @param {string} doseData.administeredOn - YYYY-MM-DD
 * @param {string} [doseData.administeredBy] - Clinic, hospital, or provider name
 * @param {string} [doseData.lotNumber] - Vaccine batch / lot code
 * @param {string} [doseData.appointmentId] - Optional linked appointment UUID
 * @returns {Promise<object>} Created immunization record
 */
export async function logVaccineDose(childId, {
  vaccineId,
  doseNumber = 1,
  administeredOn,
  facility = null,
  administeredBy = null,
  lotNumber = null,
  batchLabel = null,
  notes = null
}) {
  if (!childId || !vaccineId || !administeredOn) {
    throw new Error('childId, vaccineId, and administeredOn are required.');
  }

  const vaccine = Number(vaccineId);
  const dose = Number(doseNumber);

  if (!Number.isInteger(vaccine) || vaccine <= 0) {
    throw new Error('A valid vaccine ID is required.');
  }

  if (!Number.isInteger(dose) || dose <= 0) {
    throw new Error('Dose number must be a positive integer.');
  }

    // Validate administered date
  if (!/^\d{4}-\d{2}-\d{2}$/.test(administeredOn)) {
    throw new Error('Administered date must use YYYY-MM-DD format.');
  }

  const [year, month, day] = administeredOn.split('-').map(Number);
  const administeredDate = new Date(year, month - 1, day);

  const today = new Date();
  const todayString = [
    today.getFullYear(),
    String(today.getMonth() + 1).padStart(2, '0'),
    String(today.getDate()).padStart(2, '0')
  ].join('-');

  if (
    administeredDate.getFullYear() !== year ||
    administeredDate.getMonth() !== month - 1 ||
    administeredDate.getDate() !== day ||
    administeredOn > todayString
  ) {
    throw new Error('Administered date must be valid and cannot be in the future.');
  }

  const payload = {
    vaccine_id: vaccine,
    dose_number: dose,
    administered_on: administeredOn,
    facility: facility ? facility.trim() : null,
    administered_by: administeredBy ? administeredBy.trim() : null,
    lot_number: lotNumber ? lotNumber.trim() : null,
    batch_label: batchLabel ? batchLabel.trim() : null,
    notes: notes ? notes.trim() : null
  };

  const response = await api.post(
    ENDPOINTS.IMMUNIZATIONS.CHILD_IMMUNIZATIONS(childId),
    payload
  );

  return response.data;
}

/**
 * Updates an existing immunization record.
 * 
 * @param {string} recordId - Immunization record UUID
 * @param {object} updates - Fields to update (e.g. lot_number, administered_by)
 * @returns {Promise<object>} Updated record
 */
export async function updateVaccineRecord(recordId, updates) {
  if (!recordId) throw new Error('recordId is required.');
  const response = await api.patch(ENDPOINTS.IMMUNIZATIONS.ITEM(recordId), updates);
  return response.data;
}

/**
 * Deletes an immunization record.
 * 
 * @param {string} recordId - Immunization record UUID
 * @returns {Promise<object>} { id, message }
 */
export async function deleteVaccineRecord(recordId) {
  if (!recordId) throw new Error('recordId is required.');
  const response = await api.delete(ENDPOINTS.IMMUNIZATIONS.ITEM(recordId));
  return response.data;
}
