/**
 * LittleCare Administrator Portal — Doctor Verification Module
 * 
 * Manages medical credential verification queues, document review,
 * and application approval or rejection.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString, extractPagination } from '../utils.js';

/**
 * Lists doctor verification applications.
 * 
 * @param {object} [filters={}]
 * @param {'pending'|'approved'|'rejected'|'all'} [filters.status='pending']
 * @param {number} [filters.page=1]
 * @param {number} [filters.pageSize=20]
 * @returns {Promise<object>} { items, page, total, totalPages }
 */
export async function listVerifications({
  status = 'pending',
  page = 1,
  pageSize = 20
} = {}) {
  const query = buildQueryString({
    status: status && status !== 'all' ? status : null,
    page,
    page_size: pageSize
});

  const response = await api.get(`${ENDPOINTS.ADMIN.VERIFICATIONS}${query}`);
  return extractPagination(response);
}

/**
 * Retrieves details and uploaded document URLs for a specific verification application.
 * 
 * @param {string} applicationId - Application UUID
 * @returns {Promise<object>} Application record with doctor profile and document list
 */
export async function getVerificationDetails(applicationId) {
  if (!applicationId) throw new Error('applicationId is required.');
  const response = await api.get(ENDPOINTS.ADMIN.VERIFICATION_DETAIL(applicationId));
  return response.data;
}

/**
 * Approves a doctor's credentials and activates their clinical practicing status.
 * Sets doctor_profiles.verification_status = 'approved'.
 * 
 * @param {string} applicationId - Application UUID
 * @param {boolean} [confirmReviewed=true] - Mandatory affirmation that PRC credentials were authenticated
 * @returns {Promise<object>} Updated application record
 */
export async function approveDoctor(applicationId, confirmReviewed) {
  if (!applicationId) throw new Error('applicationId is required.');
  if (!confirmReviewed) {
    throw new Error('You must confirm credentials were reviewed to approve this application.');
  }

  const response = await api.post(ENDPOINTS.ADMIN.APPROVE_DOCTOR(applicationId), {
    confirm_credentials_reviewed: Boolean(confirmReviewed)
  });
  return response.data;
}

/**
 * Rejects a doctor verification application with an explanatory reason.
 * Sets doctor_profiles.verification_status = 'rejected'.
 * 
 * @param {string} applicationId - Application UUID
 * @param {string} rejectionReason - Mandatory explanation for rejection
 * @returns {Promise<object>} Updated application record
 */
export async function rejectDoctor(applicationId, rejectionReason) {
  if (!applicationId || !rejectionReason || !rejectionReason.trim()) {
    throw new Error('applicationId and rejectionReason are required.');
  }

  const response = await api.post(ENDPOINTS.ADMIN.REJECT_DOCTOR(applicationId), {
    reason: rejectionReason.trim()
  });
  return response.data;
}
