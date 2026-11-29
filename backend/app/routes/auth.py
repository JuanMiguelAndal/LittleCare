import re
import uuid
from datetime import datetime, timezone
from flask import Blueprint, request, g
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_auth, require_role
import logging

logger = logging.getLogger(__name__)

auth_bp = Blueprint("auth", __name__)


def create_google_parent_profile(user):
    """
    Creates a Parent profile for a newly authenticated Google user.
    Existing profiles are never overwritten.
    """
    if not supabase_admin:
        raise RuntimeError("Supabase admin client is unavailable")

    user_id = str(user["id"])
    email = (user.get("email") or "").strip().lower()
    metadata = user.get("user_metadata") or {}

    if not email:
        raise ValueError("Google account email is missing")

    # Google commonly provides these metadata fields.
    first_name = (
        metadata.get("given_name")
        or metadata.get("first_name")
        or metadata.get("name", "").split(" ")[0]
        or "Parent"
    ).strip()

    last_name = (
        metadata.get("family_name")
        or metadata.get("last_name")
        or "User"
    ).strip()

    avatar_path = (
        metadata.get("avatar_url")
        or metadata.get("picture")
    )

    # Check again before inserting to avoid overwriting existing profiles.
    existing = (
        supabase_admin.table("profiles")
        .select("id")
        .eq("id", user_id)
        .limit(1)
        .execute()
    )

    if existing.data:
        return existing.data[0]

    profile = {
        "id": user_id,
        "role": "parent",
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "avatar_path": avatar_path,
        "status": "active"
    }

    result = (
        supabase_admin.table("profiles")
        .insert(profile)
        .execute()
    )

    if not result.data:
        raise RuntimeError("Parent profile creation failed")

    return result.data[0]


def normalize_ph_mobile(mobile):
    """Normalizes Philippine mobile number to E.164 (+639XXXXXXXXX)."""
    if not mobile:
        return None
    cleaned = re.sub(r'[\s\-\(\)]', '', mobile)
    if cleaned.startswith('09') and len(cleaned) == 11:
        return '+63' + cleaned[1:]
    if cleaned.startswith('+639') and len(cleaned) == 13:
        return cleaned
    if cleaned.startswith('9') and len(cleaned) == 10:
        return '+63' + cleaned
    return cleaned

@auth_bp.route("/auth/register/parent", methods=["POST"])
def register_parent():
    """
    Registers a new parent account (FR-AUTH-02, AUTH-02).
    Assigns role='parent' inside app_metadata to prevent client privilege escalation.
    """
    data = request.get_json() or {}
    
    first_name = data.get("first_name", "").strip()
    last_name = data.get("last_name", "").strip()
    email = data.get("email", "").strip().lower()
    mobile = data.get("mobile", "").strip()
    password = data.get("password", "")
    accepted_privacy = data.get("accepted_privacy")
    privacy_version = data.get("privacy_version", "1.0")

    # Validations
    if not first_name or not last_name:
        return error_response(code="VALIDATION_ERROR", message="First and last name are required", status_code=400)
    
    if not email or "@" not in email:
        return error_response(code="VALIDATION_ERROR", message="Valid email address is required", status_code=400)

    if not password or len(password) < 6:
        return error_response(code="VALIDATION_ERROR", message="Password must be at least 6 characters", status_code=400)

    if not accepted_privacy:
        return error_response(code="VALIDATION_ERROR", message="Consent to the Privacy Policy is required", status_code=400)

    norm_mobile = normalize_ph_mobile(mobile)

    # If Supabase Admin client is available, create auth user & DB records
    if supabase_admin:
        try:
            # 1. Create auth user with role locked into app_metadata
            auth_res = supabase_admin.auth.admin.create_user({
                "email": email,
                "password": password,
                "email_confirm": True,
                "app_metadata": {"role": "parent"},
                "user_metadata": {
                    "first_name": first_name,
                    "last_name": last_name
                }
            })
            new_user = auth_res.user
            user_id = new_user.id

            # 2. Insert into profiles
            profile_payload = {
                "id": user_id,
                "role": "parent",
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "mobile": norm_mobile,
                "status": "active"
            }
            supabase_admin.table("profiles").insert(profile_payload).execute()

            # 3. Insert consent record (FR-AUTH-09)
            forwarded_for = request.headers.get("X-Forwarded-For", "")
            client_ip = forwarded_for.split(",")[0].strip() if forwarded_for else request.remote_addr
            supabase_admin.table("consent_records").insert({
                "user_id": user_id,
                "document": "privacy_policy",
                "version": privacy_version,
                "ip": client_ip
            }).execute()

            return success_response(data={
                "id": user_id,
                "email": email,
                "role": "parent",
                "first_name": first_name,
                "last_name": last_name,
                "message": "Parent account created successfully"
            }, status_code=201)

        except Exception as e:
            logger.error(f"Error registering parent: {e}")
            err_msg = str(e)
            if "already registered" in err_msg.lower() or "unique" in err_msg.lower():
                return error_response(code="CONFLICT", message="An account with this email already exists", status_code=409)
            return error_response(code="INTERNAL_ERROR", message="Failed to create parent account", details={"error": err_msg}, status_code=500)
    else:
        # Dry-run response when Supabase is not configured yet (mock/test mode)
        mock_id = str(uuid.uuid4())
        return success_response(data={
            "id": mock_id,
            "email": email,
            "role": "parent",
            "first_name": first_name,
            "last_name": last_name,
            "dry_run": True,
            "message": "Parent account verified (mock/test mode)"
        }, status_code=201)

@auth_bp.route("/auth/register/doctor", methods=["POST"])
def register_doctor():
    """
    Registers a new doctor application (FR-AUTH-03, AUTH-03).
    Role locked to 'doctor' in app_metadata, verification set to 'pending'.
    """
    data = request.get_json() or {}

    first_name = data.get("first_name", "").strip()
    last_name = data.get("last_name", "").strip()
    email = data.get("email", "").strip().lower()
    clinic_phone = data.get("clinic_phone", "").strip()
    specialty_id = data.get("specialty_id")
    prc_license_no = data.get("prc_license_no", "").strip()
    primary_affiliation = data.get("primary_affiliation", "").strip()
    years_experience = data.get("years_experience", 0)
    consultation_modes = data.get("consultation_modes", ["in_clinic", "video"])
    bio = data.get("bio", "").strip()
    password = data.get("password", "")
    certified = data.get("certified")

    # Validations
    if not first_name or not last_name:
        return error_response(code="VALIDATION_ERROR", message="First and last name are required", status_code=400)
    if not email or "@" not in email:
        return error_response(code="VALIDATION_ERROR", message="Valid email address is required", status_code=400)
    if not prc_license_no:
        return error_response(code="VALIDATION_ERROR", message="PRC Medical License Number is required", status_code=400)
    if not specialty_id:
        return error_response(code="VALIDATION_ERROR", message="Specialty ID is required", status_code=400)
    if not password or len(password) < 6:
        return error_response(code="VALIDATION_ERROR", message="Password must be at least 6 characters", status_code=400)
    if not certified:
        return error_response(code="VALIDATION_ERROR", message="You must certify that you are a licensed physician in good standing", status_code=400)

    norm_phone = normalize_ph_mobile(clinic_phone)

    if supabase_admin:
        try:
            # Check whether PRC license number is already registered
            existing_prc = (
                supabase_admin.table("doctor_profiles")
                .select("user_id")
                .eq("prc_license_no", prc_license_no)
                .limit(1)
                .execute()
            )

            if existing_prc.data:
                return error_response(
                    code="CONFLICT",
                    message="This PRC license number is already registered",
                    status_code=409
                )

            # 1. Create Supabase Auth User with role=doctor
            auth_res = supabase_admin.auth.admin.create_user({
                "email": email,
                "password": password,
                "email_confirm": True,
                "app_metadata": {"role": "doctor"},
                "user_metadata": {
                    "first_name": first_name,
                    "last_name": last_name
                }
            })
            new_user = auth_res.user
            user_id = new_user.id

            # 2. Insert into profiles
            supabase_admin.table("profiles").insert({
                "id": user_id,
                "role": "doctor",
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "mobile": norm_phone,
                "status": "active"
            }).execute()

            # 3. Insert into doctor_profiles
            supabase_admin.table("doctor_profiles").insert({
                "user_id": user_id,
                "specialty_id": int(specialty_id),
                "prc_license_no": prc_license_no,
                "clinic_phone": norm_phone,
                "primary_affiliation": primary_affiliation,
                "years_experience": int(years_experience) if str(years_experience).isdigit() else 0,
                "consultation_modes": consultation_modes,
                "bio": bio,
                "verification": "pending",
                "availability_status": "active"
            }).execute()

            # 4. Create verification application
            app_res = supabase_admin.table("doctor_verification_applications").insert({
                "doctor_id": user_id,
                "status": "pending"
            }).execute()
            application_id = app_res.data[0]["id"] if app_res.data else None

            # 5. Insert consent record
            forwarded_for = request.headers.get("X-Forwarded-For", "")
            client_ip = forwarded_for.split(",")[0].strip() if forwarded_for else request.remote_addr
            supabase_admin.table("consent_records").insert({
                "user_id": user_id,
                "document": "doctor_certification",
                "version": "1.0",
                "ip": client_ip
            }).execute()

            return success_response(data={
                "id": user_id,
                "role": "doctor",
                "verification_status": "pending",
                "application_id": application_id,
                "message": "Doctor application submitted for verification"
            }, status_code=201)

        except Exception as e:
            logger.error(f"Error registering doctor: {e}")
            err_msg = str(e)
            if "already registered" in err_msg.lower() or "unique" in err_msg.lower():
                return error_response(code="CONFLICT", message="An account with this email or PRC license already exists", status_code=409)
            return error_response(code="INTERNAL_ERROR", message="Failed to register doctor application", details={"error": err_msg}, status_code=500)
    else:
        mock_id = str(uuid.uuid4())
        mock_app_id = str(uuid.uuid4())
        return success_response(data={
            "id": mock_id,
            "role": "doctor",
            "verification_status": "pending",
            "application_id": mock_app_id,
            "dry_run": True,
            "message": "Doctor application submitted for verification (mock/test mode)"
        }, status_code=201)


@auth_bp.route("/me", methods=["GET"])
@require_auth
def get_current_user_profile():
    """
    Returns the authenticated user's profile.
    Automatically creates a Parent profile for eligible first-time Google users.
    """
    user = g.current_user
    user_id = user["id"]

    profile_info = user.get("profile") or {}
    claims = user.get("claims") or {}
    app_meta = claims.get("app_metadata") or {}

    # Check whether this account authenticated through Google.
    provider = app_meta.get("provider")
    providers = app_meta.get("providers") or []
    is_google = provider == "google" or "google" in providers

    # Create a profile only for a new Google Parent account.
    if not profile_info and is_google and user.get("role") == "parent":
        try:
            profile_info = create_google_parent_profile({
                "id": user_id,
                "email": user.get("email"),
                "user_metadata": claims.get("user_metadata") or {}
            })
        except Exception as e:
            logger.exception("Google Parent profile creation failed")
            return error_response(
                code="PROFILE_CREATION_FAILED",
                message="Unable to create your account profile. Please try again.",
                status_code=500
            )

    now_utc = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            supabase_admin.table("profiles").update(
                {"last_active_at": now_utc}
            ).eq("id", user_id).execute()
        except Exception as e:
            logger.warning(
                f"Failed to update last_active_at for {user_id}: {e}"
            )

    data = {
        "id": user_id,
        "email": user.get("email"),
        "role": user.get("role"),
        "first_name": profile_info.get("first_name"),
        "last_name": profile_info.get("last_name"),
        "mobile": profile_info.get("mobile"),
        "avatar_path": profile_info.get("avatar_path"),
        "status": profile_info.get("status", "active"),
        "doctor_verification": user.get("doctor_verification")
    }

    return success_response(data=data)


@auth_bp.route("/me", methods=["PATCH"])
@require_auth
def update_current_user_profile():
    """
    Allows user to update editable profile fields (first_name, last_name, mobile, avatar_path).
    """
    user_id = g.current_user["id"]
    data = request.get_json() or {}

    allowed_fields = ["first_name", "last_name", "mobile", "avatar_path"]
    updates = {k: v for k, v in data.items() if k in allowed_fields}

    if "mobile" in updates:
        updates["mobile"] = normalize_ph_mobile(updates["mobile"])

    if not updates:
        return error_response(code="VALIDATION_ERROR", message="No valid editable fields provided", status_code=400)

    updates["updated_at"] = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            res = supabase_admin.table("profiles").update(updates).eq("id", user_id).execute()
            updated_profile = res.data[0] if res.data else updates
            return success_response(data=updated_profile)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to update profile", details={"error": str(e)}, status_code=500)
    else:
        return success_response(data={"id": user_id, **updates, "dry_run": True})


@auth_bp.route("/auth/doctor-documents/upload-url", methods=["POST"])
@require_auth
def get_doctor_document_upload_url():
    """
    Generates a signed upload URL for doctor verification documents.
    """
    data = request.get_json() or {}
    doctor_id = g.current_user["id"]
    application_id = data.get("application_id")
    doc_type = data.get("doc_type", "prc_id")
    mime_type = data.get("mime_type", "application/pdf")

    allowed_doc_types = {
        "prc_id",
        "prc_certificate",
        "medical_degree",
        "other"
    }

    allowed_mime_types = {
        "application/pdf",
        "image/jpeg",
        "image/png"
    }

    if not application_id:
        return error_response(
            code="VALIDATION_ERROR",
            message="application_id is required",
            status_code=400
        )

    if doc_type not in allowed_doc_types:
        return error_response(
            code="VALIDATION_ERROR",
            message="Invalid document type",
            status_code=400
        )

    if mime_type not in allowed_mime_types:
        return error_response(
            code="VALIDATION_ERROR",
            message="Unsupported file type",
            status_code=400
        )

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Document storage is unavailable",
            status_code=503
        )

    try:
        # Verify that this application belongs to the logged-in doctor.
        app_res = (
            supabase_admin.table("doctor_verification_applications")
            .select("id, doctor_id, status")
            .eq("id", application_id)
            .eq("doctor_id", doctor_id)
            .execute()
        )

        if not app_res.data:
            return error_response(
                code="NOT_FOUND",
                message="Verification application not found",
                status_code=404
            )

        if app_res.data[0]["status"] != "pending":
            return error_response(
                code="VALIDATION_ERROR",
                message="Documents can only be uploaded to pending applications",
                status_code=400
            )

        # Match the folder structure required by Storage policies.
        storage_path = (
            f"{doctor_id}/verification/"
            f"{uuid.uuid4()}_{doc_type}"
        )

        res = (
            supabase_admin.storage
            .from_("doctor-verification-documents")
            .create_signed_upload_url(storage_path)
        )

        signed_url = res["signed_url"]
        token = res["token"]

        if not signed_url:
            raise Exception("Supabase did not return a signed upload URL")

        return success_response(data={
            "upload_url": signed_url,
            "token": token,
            "storage_path": storage_path,
            "doc_type": doc_type,
            "mime_type": mime_type
        })

    except Exception as e:
        logger.error(f"Error generating doctor document upload URL: {e}")
        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to generate document upload URL",
            status_code=500
        )



@auth_bp.route("/auth/doctor-documents", methods=["POST"])
@require_auth
def register_doctor_document():
    """
    Registers an uploaded verification document against the doctor's application.
    """
    data = request.get_json() or {}
    doctor_id = g.current_user["id"]

    application_id = data.get("application_id")
    doc_type = data.get("doc_type")
    storage_path = data.get("storage_path")

    if not application_id or not doc_type or not storage_path:
        return error_response(
            code="VALIDATION_ERROR",
            message="application_id, doc_type, and storage_path are required",
            status_code=400
        )

    allowed_doc_types = {
        "prc_id",
        "prc_certificate",
        "medical_degree",
        "other"
    }

    if doc_type not in allowed_doc_types:
        return error_response(
            code="VALIDATION_ERROR",
            message="Invalid document type",
            status_code=400
        )

    folder = f"{doctor_id}/verification/"

    if not storage_path.startswith(folder):
        return error_response(
            code="FORBIDDEN",
            message="You cannot register another doctor's document",
            status_code=403
        )

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Document storage is unavailable",
            status_code=503
        )

    try:
        # Check that the application belongs to this doctor.
        app_res = (
            supabase_admin.table("doctor_verification_applications")
            .select("id, doctor_id, status")
            .eq("id", application_id)
            .eq("doctor_id", doctor_id)
            .execute()
        )

        if not app_res.data:
            return error_response(
                code="NOT_FOUND",
                message="Verification application not found",
                status_code=404
            )

        if app_res.data[0]["status"] != "pending":
            return error_response(
                code="VALIDATION_ERROR",
                message="Documents can only be registered to pending applications",
                status_code=400
            )

        # Check that the uploaded file exists in the private bucket.
        filename = storage_path[len(folder):]

        if not filename or "/" in filename:
            return error_response(
                code="VALIDATION_ERROR",
                message="Invalid storage path",
                status_code=400
            )

        files = (
            supabase_admin.storage
            .from_("doctor-verification-documents")
            .list(f"{doctor_id}/verification")
        )

        if not any(item.get("name") == filename for item in (files or [])):
            return error_response(
                code="VALIDATION_ERROR",
                message="Uploaded document was not found in storage",
                status_code=400
            )

        # Prevent duplicate registration.
        existing = (
            supabase_admin.table("doctor_verification_documents")
            .select("id")
            .eq("application_id", application_id)
            .eq("storage_path", storage_path)
            .execute()
        )

        if existing.data:
            return error_response(
                code="CONFLICT",
                message="Document is already registered",
                status_code=409
            )

        res = (
            supabase_admin.table("doctor_verification_documents")
            .insert({
                "application_id": application_id,
                "doc_type": doc_type,
                "storage_path": storage_path
            })
            .execute()
        )

        return success_response(
            data=res.data[0] if res.data else {},
            status_code=201
        )

    except Exception as e:
        logger.error(f"Error registering doctor document: {e}")
        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to register document",
            status_code=500
        )
