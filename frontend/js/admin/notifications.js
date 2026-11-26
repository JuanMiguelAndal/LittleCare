
/**
 * LittleCare Administrator Portal — Notifications Module
 *
 * Manages administrator in-app notifications and system alerts.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';
import { buildQueryString, extractPagination } from '../utils.js';

/**
 * Retrieves notifications for the administrator.
 *
 * @param {object} [options={}]
 * @param {boolean} [options.unread=false] - Filter unread only
 * @param {number} [options.page=1]
 * @param {number} [options.pageSize=20]
 * @returns {Promise<object>} { items, page, total, unreadCount }
 */
export async function getAdminNotifications({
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
 * Marks an administrator notification as read.
 *
 * @param {string} notificationId - Notification UUID
 * @returns {Promise<object>} { id, read_at, message }
 */
export async function markAdminNotificationRead(notificationId) {
  if (!notificationId) throw new Error('notificationId is required.');

  const response = await api.post(
    ENDPOINTS.NOTIFICATIONS.MARK_READ(notificationId)
  );

  return response.data;
}

/**
 * Marks all administrator notifications as read.
 *
 * @returns {Promise<object>} { read_at, message }
 */
export async function markAllAdminNotificationsRead() {
  const response = await api.post(ENDPOINTS.NOTIFICATIONS.MARK_ALL_READ);
  return response.data;
}
