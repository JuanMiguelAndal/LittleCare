/**
 * LittleCare Parent Portal — Growth Tracking & WHO Percentiles Module
 * 
 * Manages pediatric anthropometric measurements (weight, length, head circumference),
 * server-side BMI calculation verification, and WHO LMS percentile curves.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString } from '../utils.js';

/**
 * Retrieves historical growth measurements for a child.
 * 
 * @param {string} childId - Child UUID
 * @param {object} [options={}]
 * @param {string} [options.from] - YYYY-MM-DD start date filter
 * @param {string} [options.to] - YYYY-MM-DD end date filter
 * @returns {Promise<Array<object>>} Chronological measurements list
 */
export async function listGrowthMeasurements(childId, { from = null, to = null } = {}) {
  if (!childId) throw new Error('childId is required.');

  const query = buildQueryString({ from, to });
  const endpoint = `${ENDPOINTS.RECORDS.GROWTH(childId)}${query}`;
  const response = await api.get(endpoint);
  return response.data || [];
}

/**
 * Logs a new growth measurement for a child.
 * 
 * Validation boundaries (FR-GR-01):
 * - weight_kg: 0.3 to 40.0 kg
 * - length_cm: 25.0 to 150.0 cm
 * - head_circ_cm: 20.0 to 65.0 cm
 * - measured_on: Cannot be in future
 * 
 * Note: Server automatically calculates and stores BMI.
 * 
 * @param {string} childId - Child UUID
 * @param {object} measurementData
 * @param {string} measurementData.measuredOn - YYYY-MM-DD measurement date
 * @param {number} [measurementData.weightKg] - Weight in kilograms
 * @param {number} [measurementData.lengthCm] - Length/height in centimeters
 * @param {number} [measurementData.headCircCm] - Head circumference in centimeters
 * @param {string} [measurementData.notes] - Observational notes
 * @param {string} [measurementData.appointmentId] - Optional linked appointment UUID
 * @returns {Promise<object>} Created measurement record with computed bmi
 */
export async function logGrowthMeasurement(childId, {
  measuredOn,
  weightKg = null,
  lengthCm = null,
  headCircCm = null,
  notes = null,
  appointmentId = null
}) {
if (!childId || !measuredOn) {
  throw new Error('childId and measuredOn are required.');
}

// Validate date format and future date
if (!/^\d{4}-\d{2}-\d{2}$/.test(measuredOn)) {
  throw new Error('Measurement date must use YYYY-MM-DD format.');
}

const measurementDate = new Date(`${measuredOn}T00:00:00`);
if (
  isNaN(measurementDate.getTime()) ||
  measurementDate.toISOString().slice(0, 10) !== measuredOn ||
  measuredOn > new Date().toLocaleDateString('en-CA')
) {
  throw new Error('Measurement date must be valid and cannot be in the future.');
}

// Convert and validate measurement values
const weight = weightKg !== null ? Number(weightKg) : null;
const length = lengthCm !== null ? Number(lengthCm) : null;
const headCirc = headCircCm !== null ? Number(headCircCm) : null;

// At least one metric is required
if (weight === null && length === null && headCirc === null) {
  throw new Error('At least one measurement metric is required.');
}

if (weight !== null && (!Number.isFinite(weight) || weight < 0.3 || weight > 40)) {
  throw new Error('Weight must be between 0.3 kg and 40.0 kg.');
}

if (length !== null && (!Number.isFinite(length) || length < 25 || length > 150)) {
  throw new Error('Length must be between 25.0 cm and 150.0 cm.');
}

if (headCirc !== null && (!Number.isFinite(headCirc) || headCirc < 20 || headCirc > 65)) {
  throw new Error('Head circumference must be between 20.0 cm and 65.0 cm.');
}

  const payload = {
    measured_on: measuredOn,
    weight_kg: weight,
    length_cm: length,
    head_circ_cm: headCirc,
    notes: notes ? notes.trim() : null,
    appointment_id: appointmentId || null
  };

  const response = await api.post(ENDPOINTS.RECORDS.GROWTH(childId), payload);
  return response.data;
}

/**
 * Updates an existing growth measurement record.
 * Allowed only by the user who created it (parent creator or doctor author).
 * 
 * @param {string} measurementId - Measurement entry UUID
 * @param {object} updates - Fields to update
 * @returns {Promise<object>} Updated measurement entry
 */
export async function updateGrowthMeasurement(measurementId, updates) {
  if (!measurementId) throw new Error('measurementId is required.');
  const response = await api.patch(ENDPOINTS.RECORDS.GROWTH_ITEM(measurementId), updates);
  return response.data;
}

/**
 * Deletes a growth measurement record.
 * Allowed only by the user who recorded it.
 * 
 * @param {string} measurementId - Measurement entry UUID
 * @returns {Promise<object>} { id, message }
 */
export async function deleteGrowthMeasurement(measurementId) {
  if (!measurementId) throw new Error('measurementId is required.');
  const response = await api.delete(ENDPOINTS.RECORDS.GROWTH_ITEM(measurementId));
  return response.data;
}

/**
 * Retrieves WHO LMS growth reference curves and computes child's percentile estimates.
 * 
 * @param {string} childId - Child UUID
 * @param {'weight_for_age'|'length_for_age'} [indicator='weight_for_age']
 * @returns {Promise<object>} { indicator, sex, curves, measurements }
 */
export async function getGrowthPercentiles(childId, indicator = 'weight_for_age') {
  if (!childId) throw new Error('childId is required.');

  const query = buildQueryString({ indicator });
  const endpoint = `${ENDPOINTS.RECORDS.GROWTH_PERCENTILES(childId)}${query}`;
  const response = await api.get(endpoint);
  return response.data;
}
