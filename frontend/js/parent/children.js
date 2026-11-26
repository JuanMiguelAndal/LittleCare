/**
 * LittleCare Parent Portal — Child Management Module
 * 
 * Handles child profile listing, creation, updates, archiving,
 * and direct profile photo upload to Supabase Storage via signed URLs.
 */

import { api } from '../api.js';
import { ENDPOINTS } from '../config.js';

/**
 * Retrieves all children registered under the current parent/guardian account.
 * @returns {Promise<Array<object>>} List of child profiles
 */
export async function listChildren() {
  const response = await api.get(ENDPOINTS.PARENT.CHILDREN);
  return response.data || [];
}

/**
 * Retrieves details for a specific child profile.
 * 
 * @param {string} childId - Child UUID
 * @returns {Promise<object>} Child profile object
 */
export async function getChild(childId) {
  if (!childId) throw new Error('childId is required.');
  const response = await api.get(ENDPOINTS.PARENT.CHILD_DETAIL(childId));
  return response.data;
}

/**
 * Registers a new child profile under the logged-in parent guardian.
 * 
 * @param {object} childData
 * @param {string} childData.firstName - Child's first name
 * @param {string} childData.lastName - Child's last name
 * @param {string} childData.birthDate - YYYY-MM-DD (cannot be in the future)
 * @param {'male'|'female'} childData.sex - Biological sex
 * @param {number} [childData.birthWeightKg] - Weight in kg (0.3 - 40.0)
 * @param {number} [childData.birthLengthCm] - Length in cm (25.0 - 150.0)
 * @param {string} [childData.bloodType] - E.g. 'O+', 'A+', 'B+', 'AB+'
 * @returns {Promise<object>} Created child profile
 */
export async function createChild({
  firstName,
  lastName,
  birthDate,
  sex,
  birthWeightKg = null,
  birthLengthCm = null,
  bloodType = null
}) {
  if (!firstName || !firstName.trim() || !birthDate || !sex) {
    throw new Error('First name, birth date, and sex are required.');
  }
  if (!['male', 'female'].includes(sex.toLowerCase())) {
    throw new Error('Sex must be male or female.');
}

  // Pre-validate birth date not in the future
  const birth = new Date(birthDate);
  if (isNaN(birth.getTime()) || birth > new Date()) {
    throw new Error('Birth date cannot be in the future.');
  }

  // Pre-validate weight and length plausibility if provided
  if (birthWeightKg !== null) {
    const weight = Number(birthWeightKg);
    if (!Number.isFinite(weight) || weight < 0.3 || weight > 40) {
      throw new Error('Birth weight must be between 0.3 kg and 40.0 kg.');
    }
  }

if (birthLengthCm !== null) {
  const length = Number(birthLengthCm);
  if (!Number.isFinite(length) || length < 25 || length > 150) {
    throw new Error('Birth length must be between 25.0 cm and 150.0 cm.');
  }
}

  const payload = {
    first_name: firstName.trim(),
    last_name: lastName ? lastName.trim() : null,
    birth_date: birthDate,
    sex: sex.toLowerCase(),
    birth_weight_kg: birthWeightKg ? Number(birthWeightKg) : null,
    birth_length_cm: birthLengthCm ? Number(birthLengthCm) : null,
    blood_type: bloodType ? bloodType.trim() : null
  };

  const response = await api.post(ENDPOINTS.PARENT.CHILDREN, payload);
  return response.data;
}

/**
 * Updates child profile attributes.
 * 
 * @param {string} childId - Child UUID
 * @param {object} updates - Fields to update (e.g. first_name, photo_path, blood_type)
 * @returns {Promise<object>} Updated child profile
 */
export async function updateChild(childId, updates) {
  if (!childId) throw new Error('childId is required.');
  const response = await api.patch(ENDPOINTS.PARENT.CHILD_DETAIL(childId), updates);
  return response.data;
}

/**
 * Soft-deletes / archives a child profile.
 * Only primary guardians can perform soft deletions.
 * Note: Backend returns HTTP 200 with JSON payload, not 204.
 * 
 * @param {string} childId - Child UUID
 * @returns {Promise<object>} { id, message }
 */
export async function deleteChild(childId) {
  if (!childId) throw new Error('childId is required.');
  const response = await api.delete(ENDPOINTS.PARENT.CHILD_DETAIL(childId));
  return response.data;
}

/**
 * Uploads a child profile photo to Supabase Storage via signed URL and links to profile.
 * 
 * Steps:
 * 1. Requests signed upload URL: POST /children/<id>/photo-upload-url
 * 2. Uploads binary photo directly to Supabase Storage via PUT
 * 3. Patches child profile with storage path: PATCH /children/<id>
 * 
 * @param {string} childId - Child UUID
 * @param {File|Blob} photoFile - Image file (JPEG, PNG, WebP)
 * @returns {Promise<object>} Updated child profile with photo_url
 */
export async function uploadChildPhoto(childId, photoFile) {
  if (!childId || !photoFile) {
    throw new Error('childId and photoFile are required.');
  }

  // Step 1: Request signed upload URL
  const urlRes = await api.post(ENDPOINTS.PARENT.CHILD_PHOTO_UPLOAD_URL(childId));
  const { upload_url, storage_path } = urlRes.data;

  // Step 2: Direct binary PUT upload to Supabase Storage
  const uploadRes = await fetch(upload_url, {
    method: 'PUT',
    headers: {
      'Content-Type': photoFile.type || 'image/jpeg'
    },
    body: photoFile
  });

  if (!uploadRes.ok) {
    throw new Error(`Failed to upload photo to storage: HTTP ${uploadRes.status} ${uploadRes.statusText}`);
  }

  // Step 3: Link storage path to child profile
  const updatedChild = await updateChild(childId, {
    photo_path: storage_path
  });

  return updatedChild;
}
