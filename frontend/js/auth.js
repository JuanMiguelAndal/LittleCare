/**
 * LittleCare Authentication Module
 * 
 * Handles user registration (parent & doctor), Supabase authentication bridge,
 * password resets, user profile retrieval/updating, and doctor verification document uploads.
 */

import { api } from './api.js';
import { config, ENDPOINTS } from './config.js';
import { setSession, clearSession, extractRoleFromUser } from './session.js';

// Internal Supabase client instance
let supabaseClient = null;

/**
 * Configure or inject the Supabase JavaScript client instance.
 * @param {object} client - Initialized @supabase/supabase-js client
 */

export function setSupabaseClient(client) {
  supabaseClient = client;

  if (
    client &&
    client.auth &&
    typeof client.auth.onAuthStateChange === 'function'
  ) {
    client.auth.onAuthStateChange((event, session) => {

      // Restore an existing session when the page loads
      if (event === 'INITIAL_SESSION') {
        if (session) {
          setSession(session);
        } else {
          clearSession();
        }
      }

      // Keep the backend API token synchronized
      else if (
        event === 'SIGNED_IN' ||
        event === 'TOKEN_REFRESHED' ||
        event === 'USER_UPDATED' ||
        event === 'PASSWORD_RECOVERY'
      ) {
        if (session) {
          setSession(session);
        }
      }

      // Clear local session when the user logs out
      else if (event === 'SIGNED_OUT') {
        clearSession();
      }
    });
  }
}


/**
 * Resolves the active Supabase client.
 * Falls back to window.supabaseClient or window.supabase if present.
 * @returns {object|null}
 */
export function getSupabaseClient() {
  if (supabaseClient) return supabaseClient;

  if (typeof window !== 'undefined') {
    if (window.supabaseClient) {
      setSupabaseClient(window.supabaseClient);
      return window.supabaseClient;
    }

    // If @supabase/supabase-js was loaded via script tag on window.supabase
    if (window.supabase && typeof window.supabase.createClient === 'function' && config.supabase.url && config.supabase.anonKey) {
      const client = window.supabase.createClient(config.supabase.url, config.supabase.anonKey);
      setSupabaseClient(client);
      return client;
    }
  }

  return null;
}

/**
 * Registers a new parent account in LittleCare.
 * 
 * @param {object} params
 * @param {string} params.email - Parent email address
 * @param {string} params.password - Account password (min 8 characters)
 * @param {string} params.fullName - Full name of parent/guardian
 * @param {string} [params.phone] - Philippine mobile number (09XXXXXXXXX)
 * @param {boolean} [params.acceptedTerms=true] - Terms of Service consent
 * @param {boolean} [params.acceptedPrivacy=true] - Privacy Policy consent
 * @param {boolean} [params.autoLogin=true] - Automatically sign in upon registration
 * @returns {Promise<object>} Created user details or session if autoLogin=true
 */

export async function registerParent({
  email,
  password,
  fullName,
  phone = null,
  acceptedPrivacy = false,
  autoLogin = true
}) {
  if (!email || !password || !fullName) {
    throw new Error('Email, password, and full name are required.');
  }

  if (!acceptedPrivacy) {
    throw new Error('You must accept the Privacy Policy to register.');
  }

  const nameParts = fullName.trim().split(/\s+/);
  const firstName = nameParts.shift();
  const lastName = nameParts.join(' ');

  if (!lastName) {
    throw new Error('Please provide both first and last name.');
  }

  const res = await api.post(
    ENDPOINTS.AUTH.REGISTER_PARENT,
    {
      first_name: firstName,
      last_name: lastName,
      email: email.trim(),
      password,
      mobile: phone ? phone.trim() : '',
      accepted_privacy: true
    },
    { skipAuth: true }
  );

  const registrationData = res.data;

  if (autoLogin) {
    try {
      const loginResult = await login({ email, password });

      return {
        ...registrationData,
        session: loginResult.session
      };
    } catch (loginErr) {
      console.warn(
        'Parent registered successfully, but automatic login failed:',
        loginErr
      );
    }
  }

  return registrationData;
}


/**
 * Registers a new doctor account in LittleCare.
 * 
 * @param {object} params
 * @param {string} params.email - Doctor email address
 * @param {string} params.password - Account password
 * @param {string} params.fullName - Full name (e.g. 'Dr. Juan Dela Cruz')
 * @param {string} params.prcLicenseNumber - 7-digit PRC medical license number
 * @param {number} params.specialtyId - Pediatric specialty ID from /public/specialties
 * @param {string} [params.clinicAddress] - Primary clinic address
 * @param {string} [params.clinicPhone] - Clinic contact number
 * @param {number} [params.consultationFee=0.0] - Consultation fee in PHP
 * @param {boolean} [params.acceptedTerms=true]
 * @param {boolean} [params.acceptedPrivacy=true]
 * @returns {Promise<object>} Created doctor application object
 */

export async function registerDoctor({
  email,
  password,
  fullName,
  prcLicenseNumber,
  specialtyId,
  clinicPhone = null,
  primaryAffiliation = '',
  yearsExperience = 0,
  consultationModes = ['in_clinic', 'video'],
  bio = '',
  certified = false
}) {
  if (!email || !password || !fullName || !prcLicenseNumber || !specialtyId) {
    throw new Error('Email, password, full name, PRC license, and specialty are required.');
  }

  if (!certified) {
    throw new Error('You must certify that you are a licensed physician in good standing.');
  }

  const nameParts = fullName.trim().split(/\s+/);
  const firstName = nameParts.shift();
  const lastName = nameParts.join(' ');

  if (!lastName) {
    throw new Error('Please provide both first and last name.');
  }

  const res = await api.post(
    ENDPOINTS.AUTH.REGISTER_DOCTOR,
    {
      first_name: firstName,
      last_name: lastName,
      email: email.trim(),
      password,
      prc_license_no: String(prcLicenseNumber).trim(),
      specialty_id: Number(specialtyId),
      clinic_phone: clinicPhone ? clinicPhone.trim() : '',
      primary_affiliation: primaryAffiliation,
      years_experience: Number(yearsExperience) || 0,
      consultation_modes: consultationModes,
      bio,
      certified: true
    },
    { skipAuth: true }
  );

  return res.data;
}


/**
 * Authenticates user through Supabase Auth and updates local session.
 * 
 * @param {object} credentials
 * @param {string} credentials.email - Account email
 * @param {string} credentials.password - Account password
 * @returns {Promise<object>} { session, user, role, profile }
 */

export async function login({ email, password }) {
  const client = getSupabaseClient();

  if (!client || !client.auth) {
    throw new Error(
      'Supabase client is not initialized. Call setSupabaseClient() first.'
    );
  }

  const { data, error } = await client.auth.signInWithPassword({
    email: email.trim(),
    password
  });

  if (error) {
    throw new Error(
      error.message || 'Login failed. Please check your credentials.'
    );
  }

  const session = data.session;

  if (!session) {
    throw new Error('Login succeeded but no session was returned.');
  }

  setSession(session);

  let profile;

  try {
    const profileRes = await api.get(ENDPOINTS.AUTH.ME);
    profile = profileRes.data;
  } catch (profileErr) {
    await client.auth.signOut();
    clearSession();

    throw new Error(
      'Login succeeded, but your profile could not be retrieved. Please try again.'
    );
  }

  if (!profile || !profile.role) {
    await client.auth.signOut();
    clearSession();

    throw new Error('Your account profile or role is incomplete.');
  }

  setSession(session, profile);

  return {
    session,
    user: session.user,
    role: profile.role,
    profile
  };
}


/**
 * Logs out the active user from Supabase and clears all local session data.
 */
export async function logout() {
  const client = getSupabaseClient();
  if (client && client.auth) {
    try {
      await client.auth.signOut();
    } catch (err) {
      console.warn('Supabase signOut error:', err);
    }
  }

  clearSession();
}

/**
 * Requests a password reset email via Supabase Auth.
 * (Backend does not implement a reset route; Supabase client handles this directly).
 * 
 * @param {string} email - Registered account email
 * @param {string} [redirectTo] - URL where user is directed after clicking email link
 */
export async function requestPasswordReset(email, redirectTo = null) {
  const client = getSupabaseClient();
  if (!client || !client.auth) {
    throw new Error('Supabase client is not configured.');
  }

  const options = redirectTo ? { redirectTo } : {};
  const { error } = await client.auth.resetPasswordForEmail(email.trim(), options);

  if (error) {
    throw new Error(error.message || 'Failed to send password reset email.');
  }

  return { success: true, message: 'Password reset email sent.' };
}

/**
 * Updates the current user's password using an active recovery session.
 * 
 * @param {string} newPassword - New password
 */
export async function updatePassword(newPassword) {
  const client = getSupabaseClient();
  if (!client || !client.auth) {
    throw new Error('Supabase client is not configured.');
  }

  const { data, error } = await client.auth.updateUser({ password: newPassword });
  if (error) {
    throw new Error(error.message || 'Failed to update password.');
  }

  return data;
}

/**
 * Retrieves the current authenticated user's profile from LittleCare backend.
 * @returns {Promise<object>} Profile object { id, email, full_name, role, phone, avatar_url }
 */
export async function getProfile() {
  const res = await api.get(ENDPOINTS.AUTH.ME);
  return res.data;
}

/**
 * Updates the current user's profile.
 * 
 * @param {object} updates - Profile fields to update (full_name, phone, avatar_url)
 * @returns {Promise<object>} Updated profile object
 */
export async function updateProfile(updates = {}) {
  const payload = {};

  // Accept either camelCase or snake_case names.
  if ('firstName' in updates || 'first_name' in updates) {
    payload.first_name = updates.firstName ?? updates.first_name;
  }

  if ('lastName' in updates || 'last_name' in updates) {
    payload.last_name = updates.lastName ?? updates.last_name;
  }

  if ('mobile' in updates || 'phone' in updates) {
    payload.mobile = updates.mobile ?? updates.phone;
  }

  // Only send a storage path, not an ordinary image URL.
  if ('avatarPath' in updates || 'avatar_path' in updates) {
    payload.avatar_path = updates.avatarPath ?? updates.avatar_path;
  }

  // Support forms that submit a full name.
  if (
    ('fullName' in updates || 'full_name' in updates) &&
    !('first_name' in payload) &&
    !('last_name' in payload)
  ) {
    const fullName = String(
      updates.fullName ?? updates.full_name ?? ''
    ).trim();

    const parts = fullName.split(/\s+/);

    if (parts.length > 0 && parts[0]) {
      payload.first_name = parts.shift();
      payload.last_name = parts.join(' ');
    }
  }

  if (Object.keys(payload).length === 0) {
    throw new Error('No valid profile fields provided.');
  }

  const res = await api.patch(ENDPOINTS.AUTH.ME, payload);
  return res.data;
}
/**
 * Doctor Verification Document Upload Workflow (3 Steps).
 * 1. Requests a signed upload URL from LittleCare API.
 * 2. Uploads the raw file directly to Supabase Storage via PUT.
 * 3. Registers the uploaded document metadata with the backend.
 * 
 * @param {object} params
 * @param {string} params.applicationId - Doctor verification application UUID
 * @param {'prc_id'|'ptr'|'board_cert'} params.docType - Document category
 * @param {File|Blob} params.file - PDF or image file to upload
 * @returns {Promise<object>} Registered document record
 */

export async function uploadDoctorVerificationDocument({
  applicationId,
  docType,
  file
}) {
  if (!applicationId || !docType || !file) {
    throw new Error('applicationId, docType, and file are required.');
  }

  const validDocTypes = [
    'prc_id',
    'prc_certificate',
    'medical_degree',
    'other'
  ];

  if (!validDocTypes.includes(docType)) {
    throw new Error(`Invalid document type: ${docType}`);
  }

  const allowedMimeTypes = [
    'application/pdf',
    'image/jpeg',
    'image/png'
  ];

  const mimeType = file.type || 'application/pdf';

  if (!allowedMimeTypes.includes(mimeType)) {
    throw new Error('Only PDF, JPEG, and PNG files are allowed.');
  }

  // Step 1: Request signed upload URL
  const urlRes = await api.post(
    ENDPOINTS.AUTH.DOCTOR_DOCS_UPLOAD_URL,
    {
      application_id: applicationId,
      doc_type: docType,
      mime_type: mimeType
    }
  );

  const { upload_url, storage_path } = urlRes.data;

  if (!upload_url || !storage_path) {
    throw new Error('Backend did not return a valid upload URL.');
  }

  // Step 2: Upload file to Supabase Storage
  const uploadRes = await fetch(upload_url, {
    method: 'PUT',
    headers: {
      'Content-Type': mimeType
    },
    body: file
  });

  if (!uploadRes.ok) {
    throw new Error(
      `Document upload failed: HTTP ${uploadRes.status}`
    );
  }

  // Step 3: Register uploaded document with backend
  const regRes = await api.post(
    ENDPOINTS.AUTH.DOCTOR_DOCS,
    {
      application_id: applicationId,
      doc_type: docType,
      storage_path
    }
  );

  return regRes.data;
}

