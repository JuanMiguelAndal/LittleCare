/**
 * LittleCare Administrator Portal — Consultation Oversight Module
 * 
 * Manages platform-wide consultation volume and completion rate tracking.
 * 
 * Strict Privacy Safeguard (FR-AD-08):
 * In adherence to pediatric privacy principles, administrators are barred from
 * viewing child medical records, diagnoses, and doctor clinical notes.
 * This module exposes operational metadata only (date, status, mode, parent, doctor).
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString, extractPagination } from '../utils.js';

/**
 * Lists platform-wide consultations for operational oversight.
 * Returns non-clinical operational metadata only.
 * 
 * @param {object} [filters={}]
 * @param {string} [filters.q] - Keyword search (parent or doctor name)
 * @param {'pending'|'confirmed'|'in_progress'|'completed'|'cancelled'|'all'} [filters.status]
 * @param {number} [filters.page=1]
 * @param {number} [filters.pageSize=20]
 * @returns {Promise<object>} { items, page, total, totalPages, stats: { total_consultations, completed_rate } }
 */
export async function listAdminConsultations({
  q = null,
  status = null,
  page = 1,
  pageSize = 20
} = {}) {
  const query = buildQueryString({
    q: q ? q.trim() : null,
    status: status && status !== 'all' ? status : null,
    page,
    page_size: pageSize
  });

  const response = await api.get(`${ENDPOINTS.ADMIN.CONSULTATIONS}${query}`);
  const pagination = extractPagination(response);

  return {
    ...pagination,
    stats: {
      totalConsultations: response.meta?.total ?? pagination.total,
      completionRate: response.meta?.stats?.completed_pct ?? null
    }
  };
}
