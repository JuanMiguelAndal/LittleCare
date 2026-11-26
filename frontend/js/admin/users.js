/**
 * LittleCare Administrator Portal — User Management Module
 * 
 * Manages platform accounts, role auditing, account suspension, and reactivation.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString, extractPagination } from '../utils.js';

/**
 * Lists registered platform users with search, role, and status filtering.
 * 
 * @param {object} [filters={}]
 * @param {string} [filters.q] - Search by name or email
 * @param {'parent'|'doctor'|'admin'|'all'} [filters.role] - Role filter
 * @param {'active'|'suspended'|'all'} [filters.status] - Account status filter
 * @param {number} [filters.page=1]
 * @param {number} [filters.pageSize=20]
 * @returns {Promise<object>} { items, page, total, totalPages }
 */
export async function listUsers({
  q = null,
  role = null,
  status = null,
  page = 1,
  pageSize = 20
} = {}) {
  const query = buildQueryString({
    q: q ? q.trim() : null,
    role: role && role !== 'all' ? role : null,
    status: status && status !== 'all' ? status : null,
    page,
    page_size: pageSize
  });

  const response = await api.get(`${ENDPOINTS.ADMIN.USERS}${query}`);
  return extractPagination(response);
}

/**
 * Suspends a user account with an audit-logged reason.
 * Immediately revokes active user access.
 * 
 * @param {string} userId - User UUID
 * @param {string} reason - Mandatory suspension justification
 * @returns {Promise<object>} Updated user profile with is_suspended: true
 */
export async function suspendUser(userId, reason) {
  if (!userId || !reason || !reason.trim()) {
    throw new Error('userId and a valid suspension reason are required.');
  }

  const response = await api.post(ENDPOINTS.ADMIN.SUSPEND_USER(userId), {
    reason: reason.trim()
  });
  return response.data;
}

/**
 * Reactivates a previously suspended user account.
 * 
 * @param {string} userId - User UUID
 * @param {string} [reason='Account reactivated by administrator']
 * @returns {Promise<object>} Updated user profile with is_suspended: false
 */
export async function unsuspendUser(userId, reason = 'Account reactivated by administrator') {
  if (!userId) throw new Error('userId is required.');

  const response = await api.post(ENDPOINTS.ADMIN.UNSUSPEND_USER(userId), {
    reason: (reason || 'Reactivated by administrator').trim()
  });
  return response.data;
}
