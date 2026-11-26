/**
 * LittleCare Doctor Portal — Patient Management Module
 * 
 * Manages the doctor's assigned patient roster and authorized clinical files.
 * Includes client-side age group filtering (ISSUE-02 workaround).
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString, extractPagination, filterPatientsByAgeGroup } from '../utils.js';

/**
 * Lists patients linked to the calling doctor via active record_access_grants.
 * 
 * Note on age_group filter:
 * Backend ignores the age_group parameter in GET /doctor/patients (ISSUE-02).
 * This module transparently applies client-side filtering using the child's birth_date.
 * Supported ageGroup values: '0-6m', '6-12m', '1-3y', '3y+', 'all'.
 * 
 * @param {object} [filters={}]
 * @param {string} [filters.q] - Search keyword (child name)
 * @param {'0-6m'|'6-12m'|'1-3y'|'3y+'|'all'} [filters.ageGroup] - Age category filter
 * @param {number} [filters.page=1]
 * @param {number} [filters.pageSize=20]
 * @returns {Promise<object>} { items, page, total, totalPages }
 */
export async function listDoctorPatients({
  q = null,
  ageGroup = null,
  page = 1,
  pageSize = 20
} = {}) {
  const query = buildQueryString({
    q: q ? q.trim() : null,
    page,
    page_size: pageSize
  });

  const response = await api.get(`${ENDPOINTS.DOCTOR_PORTAL.PATIENTS}${query}`);
  const pagination = extractPagination(response);

  // Apply client-side age filtering if requested
  if (ageGroup && ageGroup !== 'all') {
    const filteredItems = filterPatientsByAgeGroup(pagination.items, ageGroup);
    return {
      ...pagination,
      items: filteredItems,
      total: filteredItems.length
    };
  }

  return pagination;
}

/**
 * Retrieves a patient's complete clinical file.
 * Requires calling doctor to have an active unrevoked record_access_grant.
 * 
 * @param {string} childId - Child UUID
 * @returns {Promise<object>} Child clinical profile and grant_scope ('basic' or 'full')
 */
export async function getPatientRecord(childId) {
  if (!childId) throw new Error('childId is required.');
  const response = await api.get(ENDPOINTS.DOCTOR_PORTAL.PATIENT_RECORD(childId));
  return response.data;
}
