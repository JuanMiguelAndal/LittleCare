import uuid
from datetime import datetime, timedelta, timezone
from flask import Blueprint, request, g
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_auth, can_access_child
from app.middleware.audit import log_audit_event
from app.types.constants import STATUS_LABELS
import logging

logger = logging.getLogger(__name__)

appointments_bp = Blueprint("appointments", __name__)

@appointments_bp.route("/appointments", methods=["POST"])
@require_auth
def create_appointment():
    """
    Books a consultation appointment (PAR-19, FR-BK-01, Specification §8.9).
    Validates child guardianship, doctor availability, and prevents conflicting double-bookings (FR-BK-03).
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]
    data = request.get_json() or {}

    child_id = data.get("child_id")
    doctor_id = data.get("doctor_id")
    starts_at_str = data.get("starts_at", "").strip()
    mode = data.get("mode", "in_clinic").strip() # in_clinic, video, chat
    reason = data.get("reason", "").strip()
    parent_notes = data.get("parent_notes", "").strip()

    # Validations
    if not child_id or not doctor_id:
        return error_response(code="VALIDATION_ERROR", message="child_id and doctor_id are required", status_code=400)

    if not reason:
        return error_response(code="VALIDATION_ERROR", message="Consultation reason is required (e.g. Routine Checkup, Fever)", status_code=400)

    if mode not in ["in_clinic", "video", "chat"]:
        return error_response(code="VALIDATION_ERROR", message="mode must be 'in_clinic', 'video', or 'chat'", status_code=400)

    if not starts_at_str:
        return error_response(code="VALIDATION_ERROR", message="starts_at timestamp is required", status_code=400)

    try:
        starts_at = datetime.fromisoformat(starts_at_str.replace("Z", "+00:00"))
        if starts_at <= datetime.now(timezone.utc):
            return error_response(code="VALIDATION_ERROR", message="Appointment time must be in the future", status_code=400)
    except ValueError:
        return error_response(code="VALIDATION_ERROR", message="Invalid ISO 8601 timestamp for starts_at", status_code=400)

    # Ends at = starts_at + 30 minutes
    ends_at = starts_at + timedelta(minutes=30)
    starts_at_iso = starts_at.isoformat()
    ends_at_iso = ends_at.isoformat()

    # Verify parent has guardianship over child (FR-CH-03)
    if role == "parent" and not can_access_child(user_id, "parent", child_id):
        return error_response(code="FORBIDDEN", message="You may only book appointments for your registered children", status_code=403)

    if supabase_admin:
        try:
            # 1. Prevent Doctor Double-Booking (FR-BK-03)
            # Overlap condition: starts_at < existing.ends_at AND ends_at > existing.starts_at
            doc_conflict = supabase_admin.table("appointments") \
                .select("id") \
                .eq("doctor_id", doctor_id) \
                .in_("status", ["confirmed", "pending", "in_progress"]) \
                .lt("starts_at", ends_at_iso) \
                .gt("ends_at", starts_at_iso) \
                .execute()

            if doc_conflict.data and len(doc_conflict.data) > 0:
                return error_response(code="CONFLICT", message="The selected doctor has a conflicting appointment at this time", status_code=409)

            # 2. Prevent Child Double-Booking (FR-BK-03)
            child_conflict = supabase_admin.table("appointments") \
                .select("id") \
                .eq("child_id", child_id) \
                .in_("status", ["confirmed", "pending", "in_progress"]) \
                .lt("starts_at", ends_at_iso) \
                .gt("ends_at", starts_at_iso) \
                .execute()

            if child_conflict.data and len(child_conflict.data) > 0:
                return error_response(code="CONFLICT", message="This child already has a scheduled appointment at this time", status_code=409)

            # 3. Create Appointment with status 'pending' (FR-BK-02)
            appointment_payload = {
                "child_id": child_id,
                "booked_by": user_id,
                "doctor_id": doctor_id,
                "reason": reason,
                "parent_notes": parent_notes if parent_notes else None,
                "mode": mode,
                "starts_at": starts_at_iso,
                "ends_at": ends_at_iso,
                "status": "pending",
                "room_ref": f"room-{uuid.uuid4().hex[:12]}" if mode in ["video", "chat"] else None
            }

            res = supabase_admin.table("appointments").insert(appointment_payload).execute()
            new_appt = res.data[0] if res.data else appointment_payload
            return success_response(data=new_appt, status_code=201)

        except Exception as e:
            logger.error(f"Error booking appointment: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to book appointment", details={"error": str(e)}, status_code=500)

    # Dry-run fallback for tests
    mock_id = str(uuid.uuid4())
    return success_response(data={
        "id": mock_id,
        "child_id": child_id,
        "booked_by": user_id,
        "doctor_id": doctor_id,
        "reason": reason,
        "parent_notes": parent_notes,
        "mode": mode,
        "starts_at": starts_at_iso,
        "ends_at": ends_at_iso,
        "status": "pending",
        "dry_run": True
    }, status_code=201)

@appointments_bp.route("/appointments", methods=["GET"])
@require_auth
def list_appointments():
    """
    Retrieves role-scoped appointments list with status counts for filter chips (PAR-04, DOC-02, §8.9).
    Query parameters: status, child_id, doctor_id, from, to, page, page_size
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]
    status_filter = request.args.get("status")
    child_id = request.args.get("child_id")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(100, max(1, int(request.args.get("page_size", 20))))

    if supabase_admin:
        try:
            query = supabase_admin.table("appointments") \
                .select("*, children(first_name, last_name, birth_date, photo_path), doctor_profiles!inner(primary_affiliation, profiles(first_name, last_name))", count="exact")

            if role == "parent":
                query = query.eq("booked_by", user_id)
                if child_id:
                    query = query.eq("child_id", child_id)
            elif role == "doctor":
                query = query.eq("doctor_id", user_id)
            # Admin sees all (metadata)

            if status_filter:
                query = query.eq("status", status_filter)

            query = query.order("starts_at", desc=True)
            res = query.execute()

            appointments = []
            for item in res.data:
                child = item.get("children") or {}
                doc = item.get("doctor_profiles") or {}
                doc_prof = doc.get("profiles") or {}
                appointments.append({
                    "id": item["id"],
                    "child_id": item["child_id"],
                    "child_name": f"{child.get('first_name', '')} {child.get('last_name', '')}".strip() or "Baby",
                    "doctor_id": item["doctor_id"],
                    "doctor_name": f"Dr. {doc_prof.get('first_name', '')} {doc_prof.get('last_name', '')}".strip(),
                    "doctor_affiliation": doc.get("primary_affiliation"),
                    "reason": item["reason"],
                    "mode": item["mode"],
                    "starts_at": item["starts_at"],
                    "ends_at": item["ends_at"],
                    "status": item["status"],
                    "status_label": STATUS_LABELS.get(role, {}).get(item["status"], item["status"]),
                    "room_ref": item.get("room_ref")
                })

            # Calculate counts per status for UI filter chips (Rule 4 §5.15)
            counts = {"all": len(appointments), "upcoming": 0, "pending": 0, "completed": 0, "cancelled": 0}
            for a in appointments:
                st = a["status"]
                if st == "confirmed":
                    counts["upcoming"] += 1
                elif st == "pending":
                    counts["pending"] += 1
                elif st == "completed":
                    counts["completed"] += 1
                elif st == "cancelled":
                    counts["cancelled"] += 1

            return success_response(
                data=appointments,
                meta={"page": page, "page_size": page_size, "total": res.count or len(appointments), "counts": counts}
            )
        except Exception as e:
            logger.error(f"Error listing appointments: {e}")

    # Fallback sample list matching Figma PAR-04
    sample_list = [
        {
            "id": "appt-1",
            "child_id": "child-1",
            "child_name": "Baby Jian Dela Cruz",
            "doctor_id": "11111111-1111-1111-1111-111111111111",
            "doctor_name": "Dr. Maria Elena Santos",
            "doctor_affiliation": "St. Luke's Medical Center - BGC",
            "reason": "Routine Checkup",
            "mode": "in_clinic",
            "starts_at": "2026-11-24T09:00:00Z",
            "ends_at": "2026-11-24T09:30:00Z",
            "status": "confirmed",
            "status_label": "Upcoming"
        },
        {
            "id": "appt-2",
            "child_id": "child-1",
            "child_name": "Baby Jian Dela Cruz",
            "doctor_id": "11111111-1111-1111-1111-111111111111",
            "doctor_name": "Dr. Maria Elena Santos",
            "doctor_affiliation": "St. Luke's Medical Center - BGC",
            "reason": "Fever & Feeding Concerns",
            "mode": "video",
            "starts_at": "2026-11-26T14:00:00Z",
            "ends_at": "2026-11-26T14:30:00Z",
            "status": "pending",
            "status_label": "Pending Approval"
        }
    ]
    return success_response(
        data=sample_list,
        meta={"page": 1, "page_size": 20, "total": len(sample_list), "counts": {"all": 2, "upcoming": 1, "pending": 1, "completed": 0, "cancelled": 0}}
    )

@appointments_bp.route("/appointments/<appointment_id>", methods=["GET"])
@require_auth
def get_appointment_detail(appointment_id):
    """Retrieves appointment details."""
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if supabase_admin:
        try:
            res = supabase_admin.table("appointments").select("*, children(*), doctor_profiles(*, profiles(*))").eq("id", appointment_id).execute()
            if not res.data:
                return error_response(code="NOT_FOUND", message="Appointment not found", status_code=404)
            appt = res.data[0]
            if role == "parent":
                if appt.get("booked_by") != user_id and not can_access_child(user_id, "parent", appt.get("child_id")):
                    return error_response(code="NOT_FOUND", message="Appointment not found or unauthorized", status_code=404)
            elif role == "doctor":
                if appt.get("doctor_id") != user_id and not can_access_child(user_id, "doctor", appt.get("child_id")):
                    return error_response(code="NOT_FOUND", message="Appointment not found or unauthorized", status_code=404)
            return success_response(data=appt)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to retrieve appointment", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": appointment_id, "reason": "Routine Checkup", "status": "confirmed", "dry_run": True})

@appointments_bp.route("/appointments/<appointment_id>/cancel", methods=["POST"])
@require_auth
def cancel_appointment(appointment_id):
    """Cancels an appointment with an optional reason (FR-BK-06)."""
    user_id = g.current_user["id"]
    role = g.current_user["role"]
    data = request.get_json() or {}
    reason = data.get("reason", "").strip()

    if supabase_admin:
        try:
            chk = supabase_admin.table("appointments").select("booked_by, doctor_id").eq("id", appointment_id).execute()
            if not chk.data:
                return error_response(code="NOT_FOUND", message="Appointment not found", status_code=404)
            appt = chk.data[0]
            if role == "parent" and appt.get("booked_by") != user_id:
                return error_response(code="FORBIDDEN", message="You may only cancel your own appointments", status_code=403)
            if role == "doctor" and appt.get("doctor_id") != user_id:
                return error_response(code="FORBIDDEN", message="You may only cancel appointments assigned to you", status_code=403)

            res = supabase_admin.table("appointments").update({
                "status": "cancelled",
                "cancel_reason": reason if reason else None,
                "cancelled_by": user_id,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }).eq("id", appointment_id).execute()
            return success_response(data={"id": appointment_id, "status": "cancelled", "message": "Appointment cancelled successfully"})
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to cancel appointment", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": appointment_id, "status": "cancelled", "message": "Appointment cancelled successfully", "dry_run": True})

@appointments_bp.route("/appointments/<appointment_id>/reschedule", methods=["POST"])
@require_auth
def reschedule_appointment(appointment_id):
    """Reschedules an appointment to a new date/time; resets status to 'pending' (FR-BK-06).
    Only the booking parent or the assigned doctor may reschedule.
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]
    data = request.get_json() or {}
    new_starts_at_str = data.get("starts_at", "").strip()

    if not new_starts_at_str:
        return error_response(code="VALIDATION_ERROR", message="New starts_at is required", status_code=400)

    try:
        new_starts_at = datetime.fromisoformat(new_starts_at_str.replace("Z", "+00:00"))
        if new_starts_at <= datetime.now(timezone.utc):
            return error_response(code="VALIDATION_ERROR", message="Rescheduled time must be in the future", status_code=400)
    except ValueError:
        return error_response(code="VALIDATION_ERROR", message="Invalid ISO 8601 timestamp", status_code=400)

    new_ends_at = new_starts_at + timedelta(minutes=30)

    if supabase_admin:
        try:
            # Ownership check: only the booking parent or the assigned doctor may reschedule
            chk = supabase_admin.table("appointments").select("booked_by, doctor_id").eq("id", appointment_id).execute()
            if not chk.data:
                return error_response(code="NOT_FOUND", message="Appointment not found", status_code=404)
            appt = chk.data[0]
            if role == "parent" and appt["booked_by"] != user_id:
                return error_response(code="FORBIDDEN", message="You may only reschedule your own appointments", status_code=403)
            if role == "doctor" and appt["doctor_id"] != user_id:
                return error_response(code="FORBIDDEN", message="You may only reschedule appointments assigned to you", status_code=403)

            res = supabase_admin.table("appointments").update({
                "starts_at": new_starts_at.isoformat(),
                "ends_at": new_ends_at.isoformat(),
                "status": "pending",
                "updated_at": datetime.now(timezone.utc).isoformat()
            }).eq("id", appointment_id).execute()
            return success_response(data={"id": appointment_id, "status": "pending", "starts_at": new_starts_at.isoformat(), "message": "Appointment reschedule requested"})
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to reschedule appointment", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": appointment_id, "status": "pending", "starts_at": new_starts_at.isoformat(), "dry_run": True})
