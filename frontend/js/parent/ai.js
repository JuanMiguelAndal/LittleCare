/**
 * LittleCare Parent Portal — AI Pediatric Assistant & Triage Module
 * 
 * Manages pediatric AI conversations, query messaging, medical disclaimers,
 * and critical red-flag emergency detection directing caregivers to 911.
 */

import { api } from '../api.js';
import { ENDPOINTS, config } from '../config.js';

/**
 * Lists past AI assistant conversations for the authenticated parent.
 * @returns {Promise<Array<object>>} Array of conversation threads
 */
export async function listConversations() {
  const response = await api.get(ENDPOINTS.AI.CONVERSATIONS);
  return response.data || [];
}

/**
 * Starts a new AI assistant conversation thread.
 * 
 * @param {string} title - Topic or title (e.g. "Post-vaccine fever questions")
 * @param {string} [childId=null] - Optional child UUID to contextualize age/history
 * @returns {Promise<object>} Created conversation record
 */
export async function startConversation(title, childId = null) {
  if (!title || !title.trim()) {
  throw new Error('Conversation title is required.');
}

  const payload = {
    title: title.trim(),
    child_id: childId || null
  };

  const response = await api.post(ENDPOINTS.AI.CONVERSATIONS, payload);
  return response.data;
}

/**
 * Retrieves the message history for a conversation.
 * 
 * @param {string} conversationId - Conversation UUID
 * @returns {Promise<Array<object>>} Chronological message list
 */
export async function getMessages(conversationId) {
  if (!conversationId) throw new Error('conversationId is required.');
  const response = await api.get(ENDPOINTS.AI.MESSAGES(conversationId));
  return response.data || [];
}

/**
 * Sends a pediatric inquiry to the AI assistant and analyzes clinical safety flags.
 * 
 * Safety Handling (FR-AI-04):
 * If safety_flags.emergency_detected === true:
 * - Flags response with isEmergency = true
 * - Appends urgent instruction to contact 911 or visit the nearest ER immediately
 * - Cautions that backend placeholder '+63 2 8123 4567' is not an active emergency line
 * 
 * @param {string} conversationId - Conversation UUID
 * @param {string} content - User query or symptom description
 * @returns {Promise<object>} Assistant message object { id, role, content, safety_flags, suggest_booking, isEmergency, emergencyNotice }
 */
export async function sendMessage(conversationId, content) {
  if (!conversationId || !content || !content.trim()) {
    throw new Error('conversationId and message content are required.');
  }

  const response = await api.post(ENDPOINTS.AI.MESSAGES(conversationId), {
    content: content.trim()
  });

  const message = response.data;
  const isEmergency = Boolean(message.safety_flags?.emergency_detected);

  let emergencyNotice = null;
  if (isEmergency) {
    emergencyNotice = `URGENT MEDICAL NOTICE: Symptoms described indicate a potential pediatric emergency. Please dial ${config.nationalEmergencyNumber} (National Emergency) or bring the child to the nearest hospital emergency room immediately. Do not delay hospital care.`;
  }

  return {
    ...message,
    isEmergency,
    emergencyNotice,
    suggestBooking: Boolean(message.suggest_booking)
  };
}

/**
 * Deletes an AI conversation thread.
 * 
 * @param {string} conversationId - Conversation UUID
 * @returns {Promise<object>} { id, message }
 */
export async function deleteConversation(conversationId) {
  if (!conversationId) throw new Error('conversationId is required.');
  const response = await api.delete(ENDPOINTS.AI.CONVERSATION_DETAIL(conversationId));
  return response.data;
}
