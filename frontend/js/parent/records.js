/**
 * LittleCare Parent Portal — Medical Records & Checkups Module
 * 
 * Manages clinical timeline overview feeds, checkup records,
 * and chronic medical history/allergy entries.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';

/**
 * Retrieves the combined records overview feed (growth summary + recent timeline).
 * 
 * @param {string} childId - Child UUID
 * @returns {Promise<object>} Combined feed object { growth_summary, recent_records }
 */
export async function getRecordsOverview(childId) {
  if (!childId) throw new Error('childId is required.');
  const response = await api.get(ENDPOINTS.RECORDS.OVERVIEW(childId));
  return response.data;
}

/**
 * Lists clinical checkup records for a child.
 * 
 * @param {string} childId - Child UUID
 * @returns {Promise<Array<object>>} Array of checkup records
 */
export async function listCheckups(childId) {
  if (!childId) throw new Error('childId is required.');
  const response = await api.get(ENDPOINTS.RECORDS.CHECKUPS(childId));
  return response.data || [];
}

/**
 * Logs a new clinical or home wellness checkup.
 * 
 * @param {string} childId - Child UUID
 * @param {object} checkupData
 * @param {string} checkupData.checkupType - E.g. "Routine 6-Month Wellness Checkup"
 * @param {string} checkupData.checkupDate - YYYY-MM-DD
 * @param {string} checkupData.summary - Clinical summary or chief notes
 * @param {string} [checkupData.providerName] - Clinic or doctor name
 * @param {string} [checkupData.findings] - Specific physical examination findings
 * @param {string} [checkupData.appointmentId] - Optional linked appointment UUID
 * @returns {Promise<object>} Created checkup object
 */
export async function createCheckup(childId, {
  checkupType,
  checkupDate,
  summary,
  providerName = null,
  findings = null,
  appointmentId = null
}) {
  if (!childId) throw new Error('childId is required.');
  if (
  !checkupType?.trim() ||
  !checkupDate ||
  !summary?.trim()
) {
  throw new Error('checkupType, checkupDate, and summary are required.');
}

    const payload = {
    checkup_type: checkupType.trim(),
    checkup_date: checkupDate,
    summary: summary.trim(),
    provider_name: providerName ? providerName.trim() : '',
    findings: findings ? findings.trim() : '',
    appointment_id: appointmentId || null
  };

  const response = await api.post(ENDPOINTS.RECORDS.CHECKUPS(childId), payload);
  return response.data;
}

/**
 * Lists active chronic conditions, allergies, and past medical history entries.
 * 
 * @param {string} childId - Child UUID
 * @returns {Promise<Array<object>>} Array of medical history records
 */
export async function listMedicalHistory(childId) {
  if (!childId) throw new Error('childId is required.');
  const response = await api.get(ENDPOINTS.RECORDS.MEDICAL_HISTORY(childId));
  return response.data || [];
}

/**
 * Adds an allergy, chronic condition, or surgical history item.
 * 
 * @param {string} childId - Child UUID
 * @param {object} itemData
 * @param {string} itemData.title - Name of condition/allergy (e.g. "Peanut Allergy")
 * @param {string} [itemData.category='allergy'] - 'allergy', 'condition', 'medication', 'surgery'
 * @param {string} [itemData.notes] - Additional details or treatment instructions
 * @param {string} [itemData.diagnosedDate] - YYYY-MM-DD
 * @returns {Promise<object>} Created medical history entry
 */
export async function addMedicalHistoryItem(childId, {
  title,
  category = 'allergy',
  notes = null,
  diagnosedDate = null
}) {
  if (!childId || !title?.trim()) {
  throw new Error('childId and a valid title are required.');
}

  const payload = {
    title: title.trim(),
    entry_type: category ? category.toLowerCase() : 'allergy',
    description: notes ? notes.trim() : '',
    onset_date: diagnosedDate || null,
    resolved_date: null
  };

  const response = await api.post(ENDPOINTS.RECORDS.MEDICAL_HISTORY(childId), payload);
  return response.data;
}

/**
 * Updates a medical history entry.
 * 
 * @param {string} itemId - Medical history item UUID
 * @param {object} updates - Fields to update
 * @returns {Promise<object>} Updated medical history item
 */
export async function updateMedicalHistoryItem(itemId, updates) {
  if (!itemId) throw new Error('itemId is required.');
  const response = await api.patch(ENDPOINTS.RECORDS.MEDICAL_HISTORY_ITEM(itemId), updates);
  return response.data;
}

/**
 * Deletes a medical history entry.
 * 
 * @param {string} itemId - Medical history item UUID
 * @returns {Promise<object>} { id, message }
 */
export async function deleteMedicalHistoryItem(itemId) {
  if (!itemId) throw new Error('itemId is required.');
  const response = await api.delete(ENDPOINTS.RECORDS.MEDICAL_HISTORY_ITEM(itemId));
  return response.data;
}
