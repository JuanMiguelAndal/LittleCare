import uuid
from datetime import datetime, date, timedelta, timezone
from flask import Blueprint, request, g
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_role
from app.middleware.audit import log_audit_event
from app.routes.children import calculate_age_label
import logging

logger = logging.getLogger(__name__)

admin_bp = Blueprint("admin", __name__)

# -----------------------------------------------------------------------------
# 1. Admin Platform Dashboard (ADM-01, FR-AD-01, Specification §8.15)
# -----------------------------------------------------------------------------

@admin_bp.route("/admin/dashboard", methods=["GET"])
@require_role("admin")
def get_admin_dashboard():
    """
    Platform dashboard using live Supabase data only.
    ADM-01, FR-AD-01.
    """

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Database connection is unavailable",
            status_code=503
        )

    try:
        now = datetime.now(timezone.utc)

        # Start of the current week (Monday, UTC).
        week_start = now.replace(
            hour=0, minute=0, second=0, microsecond=0
        ) - timedelta(days=now.weekday())

        # Start of the current month.
        month_start = now.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        # Start of next month.
        if month_start.month == 12:
            next_month = month_start.replace(
                year=month_start.year + 1, month=1
            )
        else:
            next_month = month_start.replace(
                month=month_start.month + 1
            )

        # 1. Total registered users.
        total_users = (
            supabase_admin.table("profiles")
            .select("id", count="exact")
            .execute().count or 0
        )

        # 2. New users registered this week.
        new_users = (
            supabase_admin.table("profiles")
            .select("id", count="exact")
            .gte("created_at", week_start.isoformat())
            .execute().count or 0
        )

        # 3. Doctors whose verification status is approved.
        verified_doctors = (
            supabase_admin.table("doctor_profiles")
            .select("user_id", count="exact")
            .eq("verification", "approved")
            .execute().count or 0
        )

        # 4. Applications currently awaiting review.
        pending_verifications = (
            supabase_admin.table("doctor_verification_applications")
            .select("id", count="exact")
            .eq("status", "pending")
            .execute().count or 0
        )

        # 5. Completed appointments this month.
        consultations_this_month = (
            supabase_admin.table("appointments")
            .select("id", count="exact")
            .eq("status", "completed")
            .gte("completed_at", month_start.isoformat())
            .lt("completed_at", next_month.isoformat())
            .execute().count or 0
        )

        # 6. Latest pending verification applications.
        v_res = (
            supabase_admin.table("doctor_verification_applications")
            .select(
                "id, submitted_at, "
                "doctor_profiles!inner("
                "prc_license_no, specialties(name), "
                "profiles!inner(first_name, last_name, email)"
                ")"
            )
            .eq("status", "pending")
            .order("submitted_at", desc=True)
            .limit(4)
            .execute()
        )

        pending_items = []

        for item in v_res.data or []:
            dp = item.get("doctor_profiles") or {}
            prof = dp.get("profiles") or {}
            spec = dp.get("specialties") or {}

            pending_items.append({
                "id": item["id"],
                "name": (
                    f"Dr. {prof.get('first_name', '')} "
                    f"{prof.get('last_name', '')}"
                ).strip(),
                "email": prof.get("email"),
                "specialty": spec.get("name"),
                "prc_license_no": dp.get("prc_license_no"),
                "submitted_at": item.get("submitted_at")
            })

        # 7. Completed consultation trend for the last 7 months.
        month_starts = [month_start]
        cursor = month_start

        for _ in range(6):
            previous_month = cursor - timedelta(days=1)
            cursor = previous_month.replace(day=1)
            month_starts.append(cursor)

        month_starts.reverse()

        consultations_trend = []

        for start in month_starts:
            if start.month == 12:
                end = start.replace(
                    year=start.year + 1, month=1
                )
            else:
                end = start.replace(month=start.month + 1)

            count = (
                supabase_admin.table("appointments")
                .select("id", count="exact")
                .eq("status", "completed")
                .gte("completed_at", start.isoformat())
                .lt("completed_at", end.isoformat())
                .execute().count or 0
            )

            consultations_trend.append({
                "month": start.strftime("%b"),
                "count": count
            })

        # 8. Recent activity from actual audit logs.
        activity_res = (
            supabase_admin.table("audit_logs")
            .select(
                "id, action, entity_type, actor_role, created_at"
            )
            .order("created_at", desc=True)
            .limit(5)
            .execute()
        )

        recent_activity = []

        for item in activity_res.data or []:
            action = item.get("action") or "platform.activity"
            created_at = item.get("created_at")

            time_ago = created_at

            if created_at:
                activity_time = datetime.fromisoformat(
                    created_at.replace("Z", "+00:00")
                )
                seconds = max(
                    0, int((now - activity_time).total_seconds())
                )

                if seconds < 60:
                    time_ago = "just now"
                elif seconds < 3600:
                    time_ago = f"{seconds // 60}m ago"
                elif seconds < 86400:
                    time_ago = f"{seconds // 3600}h ago"
                else:
                    time_ago = f"{seconds // 86400}d ago"

            recent_activity.append({
                "id": item.get("id"),
                "type": action,
                "title": action.replace(".", " ").replace("_", " ").title(),
                "subtitle": (
                    f"{item.get('actor_role') or 'system'} · "
                    f"{item.get('entity_type') or 'platform'}"
                ),
                "time_ago": time_ago
            })

        return success_response(data={
            "stats": {
                "total_users": total_users,
                "new_users_this_week": new_users,
                "verified_doctors": verified_doctors,
                "pending_verifications": pending_verifications,
                "consultations_this_month": consultations_this_month
            },
            "pending_verifications": pending_items,
            "consultations_trend": consultations_trend,
            "recent_activity": recent_activity
        })

    except Exception as e:
        logger.error("Error compiling admin dashboard: %s", e)

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to load admin dashboard",
            status_code=500
        )


# -----------------------------------------------------------------------------
# 2. Doctor Credential Verification Queue (ADM-04, FR-AD-04)
# -----------------------------------------------------------------------------

@admin_bp.route("/admin/verifications", methods=["GET"])
@require_role("admin")
def list_verifications():
    """
    Doctor credential verification queue.
    ADM-04, FR-AD-04.
    Query parameters: status, q, page, page_size.
    """

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Database connection is unavailable",
            status_code=503
        )

    try:
        status_filter = request.args.get("status", "pending")
        search_q = request.args.get("q", "").strip().lower()

        if status_filter not in ("pending", "approved", "rejected", ""):
            return error_response(
                code="VALIDATION_ERROR",
                message="Invalid verification status",
                status_code=400
            )

        try:
            page = max(1, int(request.args.get("page", 1)))
            page_size = min(
                100,
                max(1, int(request.args.get("page_size", 20)))
            )
        except ValueError:
            return error_response(
                code="VALIDATION_ERROR",
                message="Page and page_size must be valid integers",
                status_code=400
            )

        now = datetime.now(timezone.utc)
        month_start = now.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        # 1. Retrieve verification applications.
        offset = (page - 1) * page_size

        query = (
            supabase_admin.table("doctor_verification_applications")
            .select(
                "id, status, submitted_at, reviewed_at, "
                "rejection_reason, "
                "doctor_profiles!inner("
                "user_id, prc_license_no, years_experience, "
                "primary_affiliation, specialties(name), "
                "profiles!inner(first_name, last_name, email)"
                "), "
                "doctor_verification_documents(id)",
                count="exact"
            )
        )

        if status_filter:
            query = query.eq("status", status_filter)

        res = (
            query
            .range(offset, offset + page_size - 1)
            .order("submitted_at", desc=True)
            .execute()
        )

        items = []

        for row in res.data or []:
            dp = row.get("doctor_profiles") or {}
            prof = dp.get("profiles") or {}
            spec = dp.get("specialties") or {}
            docs = row.get("doctor_verification_documents") or []

            name = (
                f"Dr. {prof.get('first_name', '')} "
                f"{prof.get('last_name', '')}"
            ).strip()

            prc_number = dp.get("prc_license_no") or ""

            if search_q:
                searchable = (
                    f"{name} {prof.get('email') or ''} "
                    f"{prc_number}"
                ).lower()

                if search_q not in searchable:
                    continue

            items.append({
                "id": row["id"],
                "doctor_id": dp.get("user_id"),
                "name": name,
                "email": prof.get("email"),
                "specialty": spec.get("name"),
                "prc_license_no": dp.get("prc_license_no"),
                "affiliation": dp.get("primary_affiliation"),
                "years_experience": dp.get("years_experience"),
                "submitted_at": row.get("submitted_at"),
                "reviewed_at": row.get("reviewed_at"),
                "rejection_reason": row.get("rejection_reason"),
                "status": row["status"],
                "documents_count": len(docs)
            })

        # 2. Calculate real verification statistics.
        pending_count = (
            supabase_admin.table("doctor_verification_applications")
            .select("id", count="exact")
            .eq("status", "pending")
            .execute().count or 0
        )

        approved_count = (
            supabase_admin.table("doctor_verification_applications")
            .select("id", count="exact")
            .eq("status", "approved")
            .gte("reviewed_at", month_start.isoformat())
            .execute().count or 0
        )

        rejected_count = (
            supabase_admin.table("doctor_verification_applications")
            .select("id", count="exact")
            .eq("status", "rejected")
            .gte("reviewed_at", month_start.isoformat())
            .execute().count or 0
        )

        # 3. Calculate average review time for applications
        # reviewed during the current month.
        reviewed_res = (
            supabase_admin.table("doctor_verification_applications")
            .select("submitted_at, reviewed_at")
            .gte("reviewed_at", month_start.isoformat())
            .execute()
        )

        review_durations = []

        for application in reviewed_res.data or []:
            submitted_at = application.get("submitted_at")
            reviewed_at = application.get("reviewed_at")

            if not submitted_at or not reviewed_at:
                continue

            submitted = datetime.fromisoformat(
                submitted_at.replace("Z", "+00:00")
            )
            reviewed = datetime.fromisoformat(
                reviewed_at.replace("Z", "+00:00")
            )

            duration = (reviewed - submitted).total_seconds() / 86400

            if duration >= 0:
                review_durations.append(duration)

        average_review_days = (
            round(
                sum(review_durations) / len(review_durations),
                1
            )
            if review_durations else None
        )

        stats = {
            "pending": pending_count,
            "approved_this_month": approved_count,
            "rejected_this_month": rejected_count,
            "avg_review_time_days": average_review_days
        }

        return success_response(
            data=items,
            meta={
                "page": page,
                "page_size": page_size,
                "total": res.count or 0,
                "stats": stats
            }
        )

    except Exception as e:
        logger.error("Error listing verifications: %s", e)

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to retrieve verification applications",
            status_code=500
        )


@admin_bp.route(
    "/admin/verifications/<application_id>/documents",
    methods=["GET"]
)
@require_role("admin")
def get_verification_documents(application_id):
    """
    Generates temporary download URLs for documents attached
    to a doctor's verification application.
    Admin access only.
    """
    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Document storage is unavailable",
            status_code=503
        )

    try:
        # Confirm the application exists and get its doctor ID.
        app_res = (
            supabase_admin.table("doctor_verification_applications")
            .select("id, doctor_id")
            .eq("id", application_id)
            .execute()
        )

        if not app_res.data:
            return error_response(
                code="NOT_FOUND",
                message="Verification application not found",
                status_code=404
            )

        doctor_id = app_res.data[0]["doctor_id"]

        # Retrieve registered documents.
        docs_res = (
            supabase_admin.table("doctor_verification_documents")
            .select("id, doc_type, storage_path, uploaded_at")
            .eq("application_id", application_id)
            .execute()
        )

        documents = []

        for doc in docs_res.data or []:
            storage_path = doc.get("storage_path", "")
            expected_prefix = f"{doctor_id}/verification/"

            # Ensure the file belongs to this doctor's folder.
            if (
                not storage_path.startswith(expected_prefix)
                or ".." in storage_path.split("/")
            ):
                logger.warning(
                    "Invalid verification document path: %s",
                    doc.get("id")
                )
                continue

            # Generate a temporary download URL (5 minutes).
            result = (
                supabase_admin.storage
                .from_("doctor-verification-documents")
                .create_signed_url(storage_path, 300)
            )

            # Support SDK response objects and dictionary responses.
            if isinstance(result, dict):
                signed_url = (
                    result.get("signedURL")
                    or result.get("signed_url")
                )
            else:
                signed_url = (
                    getattr(result, "signedURL", None)
                    or getattr(result, "signed_url", None)
                )

            if not signed_url:
                raise Exception(
                    "Supabase did not return a signed download URL"
                )

            documents.append({
                "id": doc["id"],
                "doc_type": doc["doc_type"],
                "storage_path": storage_path,
                "uploaded_at": doc.get("uploaded_at"),
                "download_url": signed_url,
                "expires_in": 300
            })

        return success_response(data={
            "application_id": application_id,
            "documents": documents,
            "documents_count": len(documents)
        })

    except Exception as e:
        logger.error(
            "Error retrieving verification documents: %s", e
        )
        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to retrieve verification documents",
            status_code=500
        )



@admin_bp.route("/admin/verifications/<application_id>/approve", methods=["POST"])
@require_role("admin")
def approve_doctor_verification(application_id):
    """
    Approves a doctor only after an admin confirms reviewing
    the actual PRC credential documents.
    ADM-04, FR-AD-04.
    """

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Database connection is unavailable",
            status_code=503
        )

    data = request.get_json(silent=True) or {}

    if data.get("confirm_credentials_reviewed") is not True:
        return error_response(
            code="VALIDATION_ERROR",
            message=(
                "Admin confirmation is required. Review the actual "
                "PRC documents before approving."
            ),
            status_code=400
        )

    admin_id = g.current_user["id"]
    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        # 1. Retrieve the application.
        app_res = (
            supabase_admin.table("doctor_verification_applications")
            .select("id, doctor_id, status")
            .eq("id", application_id)
            .execute()
        )

        if not app_res.data:
            return error_response(
                code="NOT_FOUND",
                message="Application not found",
                status_code=404
            )

        application = app_res.data[0]
        doctor_id = application["doctor_id"]

        if application["status"] != "pending":
            return error_response(
                code="VALIDATION_ERROR",
                message="Only pending applications can be approved",
                status_code=409
            )

        # 2. Require PRC-related document metadata.
        docs_res = (
            supabase_admin.table("doctor_verification_documents")
            .select("id, doc_type, storage_path")
            .eq("application_id", application_id)
            .execute()
        )

        prc_documents = [
            doc for doc in (docs_res.data or [])
            if doc.get("doc_type") in {
                "prc_id",
                "prc_certificate"
            }
        ]

        if not prc_documents:
            return error_response(
                code="VALIDATION_ERROR",
                message=(
                    "No PRC ID or PRC certificate is registered. "
                    "Upload and review the required document first."
                ),
                status_code=400
            )

        # 3. Update the doctor profile.
        profile_res = (
            supabase_admin.table("doctor_profiles")
            .update({
                "verification": "approved",
                "verified_at": now_iso
            })
            .eq("user_id", doctor_id)
            .execute()
        )

        if not profile_res.data:
            raise RuntimeError(
                "Doctor profile was not updated"
            )

        # 4. Update the application.
        app_update = (
            supabase_admin.table("doctor_verification_applications")
            .update({
                "status": "approved",
                "reviewed_by": admin_id,
                "reviewed_at": now_iso
            })
            .eq("id", application_id)
            .eq("status", "pending")
            .execute()
        )

        if not app_update.data:
            raise RuntimeError(
                "Application status was not updated"
            )

        # 5. Record the admin action.
        log_audit_event(
            action="verification.approve",
            entity_type="doctor_profiles",
            entity_id=doctor_id,
            metadata={
                "application_id": application_id,
                "prc_documents_reviewed": True
            }
        )

        return success_response(data={
            "id": application_id,
            "status": "approved",
            "doctor_id": doctor_id,
            "message": "Doctor verification approved after admin review"
        })

    except Exception as e:
        logger.error(
            "Error approving doctor verification: %s",
            e
        )

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to approve verification",
            status_code=500
        )


@admin_bp.route("/admin/verifications/<application_id>/reject", methods=["POST"])
@require_role("admin")
def reject_doctor_verification(application_id):
    """
    Rejects a pending doctor verification application.
    A specific rejection reason is mandatory.
    """

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Database connection is unavailable",
            status_code=503
        )

    data = request.get_json(silent=True) or {}
    reason = data.get("reason")

    if not isinstance(reason, str) or not reason.strip():
        return error_response(
            code="VALIDATION_ERROR",
            message="A specific rejection reason is mandatory",
            status_code=400
        )

    reason = reason.strip()

    if len(reason) > 1000:
        return error_response(
            code="VALIDATION_ERROR",
            message="Rejection reason must not exceed 1000 characters",
            status_code=400
        )

    admin_id = g.current_user["id"]
    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        # 1. Find the application.
        app_res = (
            supabase_admin.table("doctor_verification_applications")
            .select("id, doctor_id, status")
            .eq("id", application_id)
            .execute()
        )

        if not app_res.data:
            return error_response(
                code="NOT_FOUND",
                message="Application not found",
                status_code=404
            )

        application = app_res.data[0]
        doctor_id = application["doctor_id"]

        if application["status"] != "pending":
            return error_response(
                code="VALIDATION_ERROR",
                message="Only pending applications can be rejected",
                status_code=409
            )

        # 2. Update the application.
        app_update = (
            supabase_admin.table("doctor_verification_applications")
            .update({
                "status": "rejected",
                "rejection_reason": reason,
                "reviewed_by": admin_id,
                "reviewed_at": now_iso
            })
            .eq("id", application_id)
            .eq("status", "pending")
            .execute()
        )

        if not app_update.data:
            raise RuntimeError(
                "Application status was not updated"
            )

        # 3. Update the doctor's verification status.
        profile_update = (
            supabase_admin.table("doctor_profiles")
            .update({
                "verification": "rejected"
            })
            .eq("user_id", doctor_id)
            .execute()
        )

        if not profile_update.data:
            raise RuntimeError(
                "Doctor profile was not updated"
            )

        # 4. Record the admin action.
        log_audit_event(
            action="verification.reject",
            entity_type="doctor_profiles",
            entity_id=doctor_id,
            metadata={
                "application_id": application_id,
                "reason": reason
            }
        )

        return success_response(data={
            "id": application_id,
            "status": "rejected",
            "doctor_id": doctor_id,
            "reason": reason,
            "message": "Doctor application rejected"
        })

    except Exception as e:
        logger.error(
            "Error rejecting doctor verification: %s",
            e
        )

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to reject verification",
            status_code=500
        )

# -----------------------------------------------------------------------------
# 3. User & Doctor Management (ADM-02, ADM-03, FR-AD-02, FR-AD-03)
# -----------------------------------------------------------------------------

@admin_bp.route("/admin/users", methods=["GET"])
@require_role("admin")
def list_parent_users():
    """
    Manage parent accounts with child counts.
    ADM-02, FR-AD-02.
    """

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Database connection is unavailable",
            status_code=503
        )

    try:
        status_filter = request.args.get("status")
        search_q = request.args.get("q", "").strip().lower()

        try:
            page = max(1, int(request.args.get("page", 1)))
            page_size = min(
                100,
                max(1, int(request.args.get("page_size", 20)))
            )
        except ValueError:
            return error_response(
                code="VALIDATION_ERROR",
                message="Page and page_size must be valid integers",
                status_code=400
            )

        now = datetime.now(timezone.utc)
        today_start = now.replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        month_start = now.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        # 1. Retrieve parent accounts.
        offset = (page - 1) * page_size

        query = (
            supabase_admin.table("profiles")
            .select(
                "id, first_name, last_name, email, status, "
                "created_at, last_active_at",
                count="exact"
            )
            .eq("role", "parent")
        )

        if status_filter:
            query = query.eq("status", status_filter)

        res = (
            query
            .range(offset, offset + page_size - 1)
            .order("created_at", desc=True)
            .execute()
        )

        users = []

        for row in res.data or []:
            name = (
                f"{row.get('first_name', '')} "
                f"{row.get('last_name', '')}"
            ).strip()

            email = row.get("email") or ""

            if search_q and (
                search_q not in name.lower()
                and search_q not in email.lower()
            ):
                continue

            # Count linked children. Zero is a valid result.
            child_count = (
                supabase_admin.table("child_guardians")
                .select("child_id", count="exact")
                .eq("parent_id", row["id"])
                .execute().count or 0
            )

            users.append({
                "id": row["id"],
                "name": name,
                "email": email,
                "children_count": child_count,
                "registered_at": row.get("created_at"),
                "last_active_at": row.get("last_active_at"),
                "status": row.get("status")
            })

        # 2. Calculate real parent account statistics.
        total_users = (
            supabase_admin.table("profiles")
            .select("id", count="exact")
            .eq("role", "parent")
            .execute().count or 0
        )

        active_today = (
            supabase_admin.table("profiles")
            .select("id", count="exact")
            .eq("role", "parent")
            .gte("last_active_at", today_start.isoformat())
            .execute().count or 0
        )

        new_this_month = (
            supabase_admin.table("profiles")
            .select("id", count="exact")
            .eq("role", "parent")
            .gte("created_at", month_start.isoformat())
            .execute().count or 0
        )

        suspended = (
            supabase_admin.table("profiles")
            .select("id", count="exact")
            .eq("role", "parent")
            .eq("status", "suspended")
            .execute().count or 0
        )

        stats = {
            "total_users": total_users,
            "active_today": active_today,
            "new_this_month": new_this_month,
            "suspended": suspended
        }

        return success_response(
            data=users,
            meta={
                "page": page,
                "page_size": page_size,
                "total": res.count or 0,
                "stats": stats
            }
        )

    except Exception as e:
        logger.error("Error listing admin users: %s", e)

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to retrieve parent accounts",
            status_code=500
        )


@admin_bp.route("/admin/users/<user_id>/suspend", methods=["POST"])
@require_role("admin")
def suspend_user_account(user_id):
    """Suspends a user account with a mandatory reason."""

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Database connection is unavailable",
            status_code=503
        )

    data = request.get_json(silent=True) or {}
    reason = data.get("reason")

    if not isinstance(reason, str) or not reason.strip():
        return error_response(
            code="VALIDATION_ERROR",
            message="A suspension reason is mandatory",
            status_code=400
        )

    reason = reason.strip()

    if len(reason) > 1000:
        return error_response(
            code="VALIDATION_ERROR",
            message="Reason must not exceed 1000 characters",
            status_code=400
        )

    admin_id = g.current_user["id"]

    if user_id == admin_id:
        return error_response(
            code="VALIDATION_ERROR",
            message="You cannot suspend your own admin account",
            status_code=400
        )

    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        # 1. Check that the target account exists.
        user_res = (
            supabase_admin.table("profiles")
            .select("id, role, status")
            .eq("id", user_id)
            .execute()
        )

        if not user_res.data:
            return error_response(
                code="NOT_FOUND",
                message="User account not found",
                status_code=404
            )

        user = user_res.data[0]

        # 2. Prevent suspending another admin account.
        if user.get("role") == "admin":
            return error_response(
                code="VALIDATION_ERROR",
                message="Admin accounts cannot be suspended through this endpoint",
                status_code=403
            )

        if user.get("status") == "suspended":
            return error_response(
                code="VALIDATION_ERROR",
                message="User account is already suspended",
                status_code=409
            )

        # 3. Suspend the account.
        update_res = (
            supabase_admin.table("profiles")
            .update({
                "status": "suspended",
                "suspended_at": now_iso,
                "suspended_by": admin_id,
                "suspension_reason": reason
            })
            .eq("id", user_id)
            .execute()
        )

        if not update_res.data:
            raise RuntimeError("User account was not updated")

        # 4. Record the action.
        log_audit_event(
            action="user.suspend",
            entity_type="profiles",
            entity_id=user_id,
            metadata={"reason": reason}
        )

        return success_response(data={
            "id": user_id,
            "status": "suspended",
            "reason": reason,
            "message": "User account suspended"
        })

    except Exception as e:
        logger.error("Error suspending user account: %s", e)

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to suspend user",
            status_code=500
        )


@admin_bp.route("/admin/users/<user_id>/reactivate", methods=["POST"])
@require_role("admin")
def reactivate_user_account(user_id):
    """Reactivates a suspended parent or doctor account."""

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Database connection is unavailable",
            status_code=503
        )

    admin_id = g.current_user["id"]

    try:
        # 1. Check that the account exists.
        user_res = (
            supabase_admin.table("profiles")
            .select("id, role, status")
            .eq("id", user_id)
            .execute()
        )

        if not user_res.data:
            return error_response(
                code="NOT_FOUND",
                message="User account not found",
                status_code=404
            )

        user = user_res.data[0]

        if user.get("role") == "admin":
            return error_response(
                code="VALIDATION_ERROR",
                message="Admin accounts cannot be reactivated through this endpoint",
                status_code=403
            )

        if user.get("status") != "suspended":
            return error_response(
                code="VALIDATION_ERROR",
                message="Only suspended accounts can be reactivated",
                status_code=409
            )

        # 2. Reactivate the account.
        update_res = (
            supabase_admin.table("profiles")
            .update({
                "status": "active",
                "suspended_at": None,
                "suspended_by": None,
                "suspension_reason": None
            })
            .eq("id", user_id)
            .eq("status", "suspended")
            .execute()
        )

        if not update_res.data:
            raise RuntimeError("User account was not updated")

        # 3. Record the action.
        log_audit_event(
            action="user.reactivate",
            entity_type="profiles",
            entity_id=user_id,
            metadata={"reactivated_by": admin_id}
        )

        return success_response(data={
            "id": user_id,
            "status": "active",
            "message": "User account reactivated"
        })

    except Exception as e:
        logger.error("Error reactivating user account: %s", e)

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to reactivate user",
            status_code=500
        )

# -----------------------------------------------------------------------------
# 4. Platform Consultations Monitoring (ADM-05, FR-AD-05)
# -----------------------------------------------------------------------------

@admin_bp.route("/admin/consultations", methods=["GET"])
@require_role("admin")
def list_admin_consultations():
    """
    Monitors platform-wide appointments.
    Shows metadata only; never exposes clinical records.
    ADM-05, FR-AD-05, FR-AD-08.
    """

    if not supabase_admin:
        return error_response(
            code="SERVICE_UNAVAILABLE",
            message="Database connection is unavailable",
            status_code=503
        )

    try:
        status_filter = request.args.get("status")

        valid_statuses = {
            "pending", "confirmed", "in_progress",
            "completed", "declined", "cancelled", "no_show"
        }

        if status_filter and status_filter not in valid_statuses:
            return error_response(
                code="VALIDATION_ERROR",
                message="Invalid appointment status",
                status_code=400
            )

        try:
            page = max(1, int(request.args.get("page", 1)))
            page_size = min(
                100,
                max(1, int(request.args.get("page_size", 20)))
            )
        except ValueError:
            return error_response(
                code="VALIDATION_ERROR",
                message="Page and page_size must be valid integers",
                status_code=400
            )

        now = datetime.now(timezone.utc)

        month_start = now.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        if month_start.month == 12:
            next_month = month_start.replace(
                year=month_start.year + 1, month=1
            )
        else:
            next_month = month_start.replace(
                month=month_start.month + 1
            )

        # 1. Retrieve appointment metadata.
        offset = (page - 1) * page_size

        query = (
            supabase_admin.table("appointments")
            .select(
                "id, booked_by, child_id, doctor_id, "
                "starts_at, mode, status",
                count="exact"
            )
        )

        if status_filter:
            query = query.eq("status", status_filter)

        res = (
            query
            .range(offset, offset + page_size - 1)
            .order("starts_at", desc=True)
            .execute()
        )

        appointments = res.data or []

        # 2. Collect related IDs for metadata lookups.
        parent_ids = list({
            row["booked_by"] for row in appointments
            if row.get("booked_by")
        })

        doctor_ids = list({
            row["doctor_id"] for row in appointments
            if row.get("doctor_id")
        })

        child_ids = list({
            row["child_id"] for row in appointments
            if row.get("child_id")
        })

        profile_ids = list(set(parent_ids + doctor_ids))

        profiles_by_id = {}
        children_by_id = {}

        if profile_ids:
            profile_res = (
                supabase_admin.table("profiles")
                .select("id, first_name, last_name")
                .in_("id", profile_ids)
                .execute()
            )

            profiles_by_id = {
                row["id"]: row
                for row in profile_res.data or []
            }

        if child_ids:
            child_res = (
                supabase_admin.table("children")
                .select("id, first_name, birth_date")
                .in_("id", child_ids)
                .execute()
            )

            children_by_id = {
                row["id"]: row
                for row in child_res.data or []
            }

        # 3. Format appointment metadata only.
        items = []

        for row in appointments:
            parent = profiles_by_id.get(row.get("booked_by"), {})
            doctor = profiles_by_id.get(row.get("doctor_id"), {})
            child = children_by_id.get(row.get("child_id"), {})

            parent_name = (
                f"{parent.get('first_name', '')} "
                f"{parent.get('last_name', '')}"
            ).strip()

            doctor_name = (
                f"Dr. {doctor.get('first_name', '')} "
                f"{doctor.get('last_name', '')}"
            ).strip()

            baby_name = child.get("first_name") or "Unknown"
            birth_date = child.get("birth_date")

            age_label = "Age unavailable"

            if birth_date:
                birth = date.fromisoformat(str(birth_date)[:10])
                today = now.date()

                months = (
                    (today.year - birth.year) * 12
                    + today.month - birth.month
                )

                if today.day < birth.day:
                    months -= 1

                months = max(0, months)

                if months < 24:
                    age_label = f"{months} mos"
                else:
                    years = months // 12
                    remaining_months = months % 12
                    age_label = (
                        f"{years} yrs"
                        if remaining_months == 0
                        else f"{years} yrs {remaining_months} mos"
                    )

            items.append({
                "id": row["id"],
                "parent_name": parent_name or "Unknown",
                "baby_label": f"Baby {baby_name} · {age_label}",
                "doctor_name": doctor_name or "Unknown",
                "date_time": row.get("starts_at"),
                "mode": row.get("mode"),
                "status": row.get("status")
            })

        # 4. Calculate actual appointment statistics this month.
        def count_appointments(status):
            return (
                supabase_admin.table("appointments")
                .select("id", count="exact")
                .eq("status", status)
                .gte("starts_at", month_start.isoformat())
                .lt("starts_at", next_month.isoformat())
                .execute().count or 0
            )

        total_this_month = (
            supabase_admin.table("appointments")
            .select("id", count="exact")
            .gte("starts_at", month_start.isoformat())
            .lt("starts_at", next_month.isoformat())
            .execute().count or 0
        )

        completed = count_appointments("completed")
        scheduled = count_appointments("confirmed")
        cancelled = count_appointments("cancelled")

        completed_pct = (
            round(completed / total_this_month * 100, 1)
            if total_this_month else 0
        )

        cancelled_pct = (
            round(cancelled / total_this_month * 100, 1)
            if total_this_month else 0
        )

        stats = {
            "total_this_month": total_this_month,
            "completed": completed,
            "completed_pct": completed_pct,
            "scheduled": scheduled,
            "cancelled": cancelled,
            "cancelled_pct": cancelled_pct
        }

        return success_response(
            data=items,
            meta={
                "page": page,
                "page_size": page_size,
                "total": res.count or 0,
                "stats": stats
            }
        )

    except Exception as e:
        logger.error("Error listing admin consultations: %s", e)

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to retrieve consultations",
            status_code=500
        )
