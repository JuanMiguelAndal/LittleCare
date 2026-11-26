/**
 * LittleCare Parent Portal — Notifications Module
 * 
 * Manages in-app notifications, unread counts, and mark-as-read actions.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString, extractPagination } from '../utils.js';

/**
 * Retrieves in-app notifications for the authenticated user.
 * 
 * @param {object} [options={}]
 * @param {boolean} [options.unread=false] - Filter unread notifications only
 * @param {number} [options.page=1]
 * @param {number} [options.pageSize=20]
 * @returns {Promise<object>} { items, page, total, unreadCount }
 */
export async function listNotifications({
  unread = false,
  page = 1,
  pageSize = 20
} = {}) {
  const query = buildQueryString({
    unread: unread ? 'true' : null,
    page,
    page_size: pageSize
  });

  const response = await api.get(`${ENDPOINTS.NOTIFICATIONS.BASE}${query}`);
  const pagination = extractPagination(response);

  return {
    ...pagination,
    unreadCount: (response.meta && typeof response.meta.unread_count === 'number')
      ? response.meta.unread_count
      : 0
  };
}

/**
 * Marks a single notification as read.
 * 
 * @param {string} notificationId - Notification UUID
 * @returns {Promise<object>} { id, is_read: true }
 */
export async function markNotificationRead(notificationId) {
  if (!notificationId) throw new Error('notificationId is required.');
  const response = await api.post(ENDPOINTS.NOTIFICATIONS.MARK_READ(notificationId));
  return response.data;
}

/**
 * Marks all notifications as read for the authenticated user.
 * 
 * @returns {Promise<object>} { success: true }
 */
export async function markAllNotificationsRead() {
  const response = await api.post(ENDPOINTS.NOTIFICATIONS.MARK_ALL_READ);
  return response.data;
}
