import uuid
from datetime import datetime, date, timezone
from flask import Blueprint, request, g
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_auth, require_role, can_access_child
from app.middleware.audit import log_audit_event
import logging

logger = logging.getLogger(__name__)

children_bp = Blueprint("children", __name__)

def calculate_age_label(birth_date_val):
    """
    Computes human-readable age label from birth_date dynamically (FR-CH-04).
    If age < 24 months: 'X months' (e.g., '8 months').
    If age >= 24 months: 'X years Y months' or 'X years'.
    Uses standard library datetime only.
    """
    if not birth_date_val:
        return ""

    if isinstance(birth_date_val, str):
        try:
            birth_date_val = datetime.strptime(birth_date_val, "%Y-%m-%d").date()
        except ValueError:
            return ""

    today = date.today()
    if birth_date_val > today:
        return "Newborn"

    years = today.year - birth_date_val.year
    months = today.month - birth_date_val.month
    days = today.day - birth_date_val.day

    if days < 0:
        months -= 1
    if months < 0:
        years -= 1
        months += 12

    total_months = years * 12 + months

    if total_months < 1:
        diff_days = (today - birth_date_val).days
        return f"{diff_days} days" if diff_days > 1 else "1 day"
    elif total_months < 24:
        return f"{total_months} months" if total_months > 1 else "1 month"
    else:
        if months > 0:
            return f"{years} years {months} mos"
        return f"{years} years"

@children_bp.route("/children", methods=["GET"])
@require_role("parent")
def list_children():
    """
    Lists all non-archived children associated with the authenticated parent (FR-CH-02, PAR-07).
    Powers the Switch Baby selector and Child roster.
    """
    parent_id = g.current_user["id"]

    if supabase_admin:
        try:
            # Query child_guardians joined with children
            res = supabase_admin.table("child_guardians") \
                .select("child_id, relationship, is_primary, children!inner(*)") \
                .eq("parent_id", parent_id) \
                .is_("children.archived_at", "null") \
                .execute()

            children_list = []
            for item in res.data:
                child = item.get("children") or {}
                child_data = {
                    "id": child.get("id"),
                    "first_name": child.get("first_name"),
                    "last_name": child.get("last_name"),
                    "birth_date": child.get("birth_date"),
                    "sex": child.get("sex"),
                    "photo_path": child.get("photo_path"),
                    "birth_weight_kg": float(child.get("birth_weight_kg")) if child.get("birth_weight_kg") else None,
                    "birth_length_cm": float(child.get("birth_length_cm")) if child.get("birth_length_cm") else None,
                    "blood_type": child.get("blood_type"),
                    "age_label": calculate_age_label(child.get("birth_date")),
                    "relationship": item.get("relationship"),
                    "is_primary": item.get("is_primary")
                }
                children_list.append(child_data)

            return success_response(data=children_list)
        except Exception as e:
            logger.error(f"Error querying children for parent {parent_id}: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to retrieve children", details={"error": str(e)}, status_code=500)

    # In-memory mock response for tests/dry-run
    return success_response(data=[])

@children_bp.route("/children", methods=["POST"])
@require_role("parent")
def create_child():
    """
    Creates a new child profile and establishes primary guardianship (FR-CH-01, PAR-05).
    """
    parent_id = g.current_user["id"]
    data = request.get_json() or {}

    first_name = data.get("first_name", "").strip()
    last_name = data.get("last_name", "").strip()
    birth_date_str = data.get("birth_date", "").strip()
    sex = data.get("sex", "").strip().lower()
    relationship = data.get("relationship", "parent").strip()
    photo_path = data.get("photo_path")
    birth_weight_kg = data.get("birth_weight_kg")
    birth_length_cm = data.get("birth_length_cm")
    gestational_age_weeks = data.get("gestational_age_weeks")
    blood_type = data.get("blood_type")

    # Validations
    if not first_name:
        return error_response(code="VALIDATION_ERROR", message="Child's first name is required", status_code=400)
    
    if not birth_date_str:
        return error_response(code="VALIDATION_ERROR", message="Birth date is required", status_code=400)
    
    try:
        bdate = datetime.strptime(birth_date_str, "%Y-%m-%d").date()
        if bdate > date.today():
            return error_response(code="VALIDATION_ERROR", message="Birth date cannot be in the future", status_code=400)
    except ValueError:
        return error_response(code="VALIDATION_ERROR", message="Birth date must be in YYYY-MM-DD format", status_code=400)

    if sex not in ["male", "female"]:
        return error_response(code="VALIDATION_ERROR", message="Sex must be 'male' or 'female'", status_code=400)

    if birth_weight_kg is not None:
        try:
            bw = float(birth_weight_kg)
            if not (0.3 <= bw <= 40):
                return error_response(code="VALIDATION_ERROR", message="Birth weight must be between 0.3 kg and 40 kg", status_code=400)
        except ValueError:
            return error_response(code="VALIDATION_ERROR", message="Invalid birth weight number", status_code=400)

    if birth_length_cm is not None:
        try:
            bl = float(birth_length_cm)
            if not (25 <= bl <= 150):
                return error_response(code="VALIDATION_ERROR", message="Birth length must be between 25 cm and 150 cm", status_code=400)
        except ValueError:
            return error_response(code="VALIDATION_ERROR", message="Invalid birth length number", status_code=400)

    if supabase_admin:
        try:
            child_payload = {
                "first_name": first_name,
                "last_name": last_name if last_name else None,
                "birth_date": birth_date_str,
                "sex": sex,
                "photo_path": photo_path,
                "birth_weight_kg": birth_weight_kg,
                "birth_length_cm": birth_length_cm,
                "gestational_age_weeks": gestational_age_weeks,
                "blood_type": blood_type
            }
            child_res = supabase_admin.table("children").insert(child_payload).execute()
            if not child_res.data:
                return error_response(code="INTERNAL_ERROR", message="Failed to insert child record", status_code=500)

            new_child = child_res.data[0]
            child_id = new_child["id"]

            # Establish primary guardian in child_guardians
            guardian_payload = {
                "child_id": child_id,
                "parent_id": parent_id,
                "relationship": relationship,
                "is_primary": True
            }
            supabase_admin.table("child_guardians").insert(guardian_payload).execute()

            new_child["age_label"] = calculate_age_label(bdate)
            new_child["is_primary"] = True
            new_child["relationship"] = relationship

            return success_response(data=new_child, status_code=201)
        except Exception as e:
            logger.error(f"Error creating child: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to create child profile", details={"error": str(e)}, status_code=500)

    # Dry run fallback for tests
    mock_id = str(uuid.uuid4())
    return success_response(data={
        "id": mock_id,
        "first_name": first_name,
        "last_name": last_name,
        "birth_date": birth_date_str,
        "sex": sex,
        "age_label": calculate_age_label(bdate),
        "is_primary": True,
        "relationship": relationship,
        "dry_run": True
    }, status_code=201)

@children_bp.route("/children/<child_id>", methods=["GET"])
@require_auth
def get_child_profile(child_id):
    """
    Retrieves child profile by ID.
    Enforces authorization check: caller must be a verified guardian or a doctor with an active access grant.
    (FR-CH-03, FR-AC-01, Specification §8.3).
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id, needed_scope="basic"):
        # Section 8.0: Return 404 instead of 403 when revealing existence would leak a child profile
        return error_response(code="NOT_FOUND", message="Child profile not found or unauthorized", status_code=404)

    if supabase_admin:
        try:
            res = supabase_admin.table("children").select("*").eq("id", child_id).is_("archived_at", "null").execute()
            if not res.data:
                return error_response(code="NOT_FOUND", message="Child profile not found", status_code=404)

            child = res.data[0]
            child["age_label"] = calculate_age_label(child.get("birth_date"))

            # Log non-guardian access (FR-AC-05, RA 10173 audit requirement)
            if role in ["doctor", "admin"]:
                log_audit_event(action="child.read", entity_type="children", entity_id=child_id, child_id=child_id)

            return success_response(data=child)
        except Exception as e:
            logger.error(f"Error getting child {child_id}: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to retrieve child profile", details={"error": str(e)}, status_code=500)

    return success_response(data={
        "id": child_id,
        "first_name": "Baby Jian",
        "birth_date": "2026-03-02",
        "sex": "male",
        "age_label": "8 months",
        "dry_run": True
    })

@children_bp.route("/children/<child_id>", methods=["PATCH"])
@require_role("parent")
def update_child_profile(child_id):
    """
    Updates child profile. Only authorized guardians can update (FR-CH-03).
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id):
        return error_response(code="NOT_FOUND", message="Child profile not found or unauthorized", status_code=404)

    data = request.get_json() or {}
    allowed_fields = [
        "first_name", "last_name", "photo_path", "birth_weight_kg",
        "birth_length_cm", "blood_type", "gestational_age_weeks"
    ]
    updates = {k: v for k, v in data.items() if k in allowed_fields}

    if not updates:
        return error_response(code="VALIDATION_ERROR", message="No valid editable fields provided", status_code=400)

    updates["updated_at"] = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            res = supabase_admin.table("children").update(updates).eq("id", child_id).execute()
            if not res.data:
                return error_response(code="NOT_FOUND", message="Child profile not found", status_code=404)

            updated_child = res.data[0]
            updated_child["age_label"] = calculate_age_label(updated_child.get("birth_date"))
            return success_response(data=updated_child)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to update child profile", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": child_id, **updates, "dry_run": True})

@children_bp.route("/children/<child_id>", methods=["DELETE"])
@require_role("parent")
def archive_child_profile(child_id):
    """
    Soft-deletes (archives) child profile with 30-day recovery window (FR-CH-05, Specification §8.3).
    Allowed only by the PRIMARY guardian.
    """
    user_id = g.current_user["id"]

    if supabase_admin:
        try:
            # Check if user is primary guardian
            g_res = supabase_admin.table("child_guardians") \
                .select("is_primary") \
                .eq("child_id", child_id) \
                .eq("parent_id", user_id) \
                .execute()

            if not g_res.data or not g_res.data[0].get("is_primary"):
                return error_response(code="FORBIDDEN", message="Only the primary guardian can archive this child profile", status_code=403)

            now_iso = datetime.now(timezone.utc).isoformat()
            supabase_admin.table("children").update({"archived_at": now_iso}).eq("id", child_id).execute()
            
            log_audit_event(action="child.archive", entity_type="children", entity_id=child_id, child_id=child_id)
            return success_response(data={"message": "Child profile archived successfully", "id": child_id})
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to archive child profile", details={"error": str(e)}, status_code=500)

    return success_response(data={"message": "Child profile archived successfully", "id": child_id, "dry_run": True})


@children_bp.route("/children/<child_id>/photo-upload-url", methods=["POST"])
@require_role("parent")
def get_child_photo_upload_url(child_id):
    """
    Generates a signed upload URL for the child profile photo
    in the private 'profile-photos' storage bucket.
    """
    user_id = g.current_user["id"]
    if not can_access_child(user_id, "parent", child_id):
        return error_response(
            code="NOT_FOUND",
            message="Child profile not found or unauthorized",
            status_code=404
        )

    storage_path = f"babies/{child_id}/{uuid.uuid4()}.jpg"
    signed_url = None

    if supabase_admin:
        try:
            res = supabase_admin.storage.from_("profile-photos").create_signed_upload_url(storage_path)
            signed_url = res.get("signed_url") or res.get("url")
        except Exception as e:
            logger.warning(f"Error creating photo upload URL: {e}")

    return success_response(data={
        "upload_url": signed_url or f"/mock-upload/{storage_path}",
        "storage_path": storage_path
    })


@children_bp.route("/children/<child_id>/photo-url", methods=["GET"])
@require_auth
def get_child_photo_url(child_id):
    """
    Generates a temporary signed download URL for a child's profile photo.
    Accessible only to users authorized to view the child's basic profile.
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id, needed_scope="basic"):
        return error_response(
            code="NOT_FOUND",
            message="Child profile not found or unauthorized",
            status_code=404
        )

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Photo storage is unavailable",
            status_code=503
        )

    try:
        res = (
            supabase_admin.table("children")
            .select("photo_path")
            .eq("id", child_id)
            .is_("archived_at", "null")
            .execute()
        )

        if not res.data:
            return error_response(
                code="NOT_FOUND",
                message="Child profile not found",
                status_code=404
            )

        storage_path = res.data[0].get("photo_path")

        if not storage_path:
            return error_response(
                code="NOT_FOUND",
                message="Child profile has no photo",
                status_code=404
            )

        expected_prefix = f"babies/{child_id}/"

        if (
            not storage_path.startswith(expected_prefix)
            or ".." in storage_path.split("/")
        ):
            logger.warning("Invalid child photo path for child %s", child_id)
            return error_response(
                code="INVALID_STORAGE_PATH",
                message="Invalid child photo path",
                status_code=400
            )

        result = (
            supabase_admin.storage
            .from_("profile-photos")
            .create_signed_url(storage_path, 300)
        )

        signed_url = result.get("signed_url") or result.get("signedURL")

        if not signed_url:
            raise Exception("Supabase did not return a signed URL")

        return success_response(data={
            "photo_url": signed_url,
            "expires_in": 300
        })

    except Exception as e:
        logger.error("Error generating child photo URL: %s", e)
        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to generate child photo URL",
            status_code=500
        )
