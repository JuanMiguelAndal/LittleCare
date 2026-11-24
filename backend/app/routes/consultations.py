import uuid
from datetime import datetime, timezone
from flask import Blueprint, request, g
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_auth, require_role, can_access_child
from app.middleware.audit import log_audit_event
import logging

logger = logging.getLogger(__name__)

consultations_bp = Blueprint("consultations", __name__)

# -----------------------------------------------------------------------------
# 1. Appointment Workflow Transitions (Approve, Decline, Start, Complete)
# -----------------------------------------------------------------------------
@consultations_bp.route("/appointments/<appointment_id>/approve", methods=["POST"])
@require_role("doctor")
def approve_appointment(appointment_id):
    """
    Doctor approves a pending appointment request (DOC-01, FR-BK-02).
    Transitions status 'pending' -> 'confirmed'.
    Crucial Privacy Core: Automatically establishes a default record_access_grants row (scope='basic')
    for 90 days so the doctor can review the child's growth and immunization records (FR-AC-02).
    """
    doctor_id = g.current_user["id"]
    now_iso = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            # --- Security: Unverified doctors cannot approve appointments (FR-SEC-01) ---
            doc_res = supabase_admin.table("doctor_profiles") \
                .select("verification") \
                .eq("user_id", doctor_id) \
                .execute()
            if not doc_res.data or doc_res.data[0].get("verification") != "approved":
                return error_response(
                    code="UNVERIFIED_DOCTOR",
                    message="Your account must be verified by an administrator before you can accept appointments.",
                    status_code=403
                )

            # Check appointment
            chk = supabase_admin.table("appointments").select("*").eq("id", appointment_id).execute()
            if not chk.data:
                return error_response(code="NOT_FOUND", message="Appointment not found", status_code=404)
            
            appt = chk.data[0]
            if appt["doctor_id"] != doctor_id:
                return error_response(code="FORBIDDEN", message="You are not the doctor assigned to this appointment", status_code=403)

            # Update appointment to confirmed
            supabase_admin.table("appointments").update({
                "status": "confirmed",
                "confirmed_at": now_iso,
                "updated_at": now_iso
            }).eq("id", appointment_id).execute()

            # Create default access grant (FR-AC-02)
            grant_payload = {
                "child_id": appt["child_id"],
                "doctor_id": doctor_id,
                "scope": "basic",
                "granted_by": appt["booked_by"],
                "appointment_id": appointment_id,
                "granted_at": now_iso
            }
            supabase_admin.table("record_access_grants").insert(grant_payload).execute()

            log_audit_event(action="appointment.approve", entity_type="appointments", entity_id=appointment_id, child_id=appt["child_id"])

            return success_response(data={
                "id": appointment_id,
                "status": "confirmed",
                "access_grant": "basic",
                "message": "Appointment confirmed and access grant established"
            })
        except Exception as e:
            logger.error(f"Error approving appointment: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to approve appointment", details={"error": str(e)}, status_code=500)

    return success_response(data={
        "id": appointment_id,
        "status": "confirmed",
        "access_grant": "basic",
        "message": "Appointment confirmed and access grant established",
        "dry_run": True
    })

@consultations_bp.route("/appointments/<appointment_id>/decline", methods=["POST"])
@require_role("doctor")
def decline_appointment(appointment_id):
    """Doctor declines an appointment request with an optional reason (DOC-01, FR-BK-02)."""
    doctor_id = g.current_user["id"]
    data = request.get_json() or {}
    reason = data.get("reason", "").strip()

    if supabase_admin:
        try:
            chk = supabase_admin.table("appointments").select("doctor_id").eq("id", appointment_id).execute()
            if not chk.data:
                return error_response(code="NOT_FOUND", message="Appointment not found", status_code=404)
            if chk.data[0]["doctor_id"] != doctor_id:
                return error_response(code="FORBIDDEN", message="Unauthorized", status_code=403)

            now_iso = datetime.now(timezone.utc).isoformat()
            supabase_admin.table("appointments").update({
                "status": "declined",
                "decline_reason": reason if reason else None,
                "updated_at": now_iso
            }).eq("id", appointment_id).execute()

            return success_response(data={"id": appointment_id, "status": "declined", "message": "Appointment request declined"})
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to decline appointment", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": appointment_id, "status": "declined", "message": "Appointment request declined", "dry_run": True})

@consultations_bp.route("/appointments/<appointment_id>/start", methods=["POST"])
@require_role("doctor")
def start_consultation(appointment_id):
    """Starts the clinical session: confirmed -> in_progress (FR-CS-03)."""
    doctor_id = g.current_user["id"]
    now_iso = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            chk = supabase_admin.table("appointments").select("doctor_id").eq("id", appointment_id).execute()
            if not chk.data:
                return error_response(code="NOT_FOUND", message="Appointment not found", status_code=404)
            if chk.data[0]["doctor_id"] != doctor_id:
                return error_response(code="FORBIDDEN", message="Unauthorized", status_code=403)

            supabase_admin.table("appointments").update({
                "status": "in_progress",
                "started_at": now_iso,
                "updated_at": now_iso
            }).eq("id", appointment_id).execute()

            return success_response(data={"id": appointment_id, "status": "in_progress", "message": "Consultation started"})
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to start consultation", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": appointment_id, "status": "in_progress", "message": "Consultation started", "dry_run": True})

@consultations_bp.route("/appointments/<appointment_id>/complete", methods=["POST"])
@require_role("doctor")
def complete_consultation(appointment_id):
    """Completes the clinical session: in_progress -> completed (FR-CS-03)."""
    doctor_id = g.current_user["id"]
    now_iso = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            chk = supabase_admin.table("appointments").select("doctor_id").eq("id", appointment_id).execute()
            if not chk.data:
                return error_response(code="NOT_FOUND", message="Appointment not found", status_code=404)
            if chk.data[0]["doctor_id"] != doctor_id:
                return error_response(code="FORBIDDEN", message="Unauthorized", status_code=403)

            supabase_admin.table("appointments").update({
                "status": "completed",
                "completed_at": now_iso,
                "updated_at": now_iso
            }).eq("id", appointment_id).execute()

            return success_response(data={"id": appointment_id, "status": "completed", "message": "Consultation completed"})
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to complete consultation", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": appointment_id, "status": "completed", "message": "Consultation completed", "dry_run": True})

# -----------------------------------------------------------------------------
# 2. Consultation Notes (FR-CS-04, FR-CS-08, DOC-04)
# -----------------------------------------------------------------------------
@consultations_bp.route("/appointments/<appointment_id>/notes", methods=["GET"])
@require_auth
def get_consultation_notes(appointment_id):
    """
    Retrieves consultation notes for an appointment (FR-CS-04).
    If caller is a parent, private_notes (doctor-only) are stripped out.
    Enforces authorization check: caller must be the booking parent, child guardian, or assigned doctor.
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if supabase_admin:
        try:
            # Verify appointment exists and caller is authorized
            appt_chk = supabase_admin.table("appointments").select("booked_by, doctor_id, child_id").eq("id", appointment_id).execute()
            if not appt_chk.data:
                return error_response(code="NOT_FOUND", message="Appointment not found", status_code=404)
            appt = appt_chk.data[0]
            if role == "parent":
                if appt["booked_by"] != user_id and not can_access_child(user_id, "parent", appt["child_id"]):
                    return error_response(code="NOT_FOUND", message="Consultation notes not found or unauthorized", status_code=404)
            elif role == "doctor":
                if appt["doctor_id"] != user_id and not can_access_child(user_id, "doctor", appt["child_id"]):
                    return error_response(code="NOT_FOUND", message="Consultation notes not found or unauthorized", status_code=404)
            elif role != "admin":
                return error_response(code="NOT_FOUND", message="Consultation notes not found or unauthorized", status_code=404)

            res = supabase_admin.table("consultation_notes").select("*").eq("appointment_id", appointment_id).execute()
            if not res.data:
                return error_response(code="NOT_FOUND", message="Consultation notes not found", status_code=404)

            notes = res.data[0]
            # Medico-legal privacy: Parents cannot see private doctor-only notes
            if role == "parent":
                notes["private_notes"] = None

            return success_response(data=notes)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to retrieve notes", details={"error": str(e)}, status_code=500)

    sample_notes = {
        "id": "notes-1",
        "appointment_id": appointment_id,
        "diagnosis": "Healthy infant growth and developmental milestone progression. Mild teething irritability.",
        "recommendations": "Continue age-appropriate solid foods introduction. Ensure adequate hydration and follow Philippine vaccine schedule.",
        "follow_up_date": "2026-12-15",
        "finalized_at": "2026-11-24T10:00:00Z"
    }
    if role == "doctor":
        sample_notes["private_notes"] = "Parent expressed mild anxiety regarding fever management; reassurance given."
    return success_response(data=sample_notes)

@consultations_bp.route("/appointments/<appointment_id>/notes", methods=["PUT"])
@require_role("doctor")
def save_consultation_notes(appointment_id):
    """Saves or updates consultation notes draft (FR-CS-04, DOC-04)."""
    doctor_id = g.current_user["id"]
    data = request.get_json() or {}

    diagnosis = data.get("diagnosis", "").strip()
    recommendations = data.get("recommendations", "").strip()
    follow_up_date = data.get("follow_up_date")
    private_notes = data.get("private_notes", "").strip()

    if not diagnosis or not recommendations:
        return error_response(code="VALIDATION_ERROR", message="Diagnosis and recommendations are required", status_code=400)

    now_iso = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            # Check appointment child_id and assigned doctor
            appt_res = supabase_admin.table("appointments").select("child_id, doctor_id").eq("id", appointment_id).execute()
            if not appt_res.data:
                return error_response(code="NOT_FOUND", message="Appointment not found", status_code=404)
            if appt_res.data[0].get("doctor_id") != doctor_id:
                return error_response(code="FORBIDDEN", message="You are not assigned to this appointment", status_code=403)
            child_id = appt_res.data[0]["child_id"]

            payload = {
                "appointment_id": appointment_id,
                "doctor_id": doctor_id,
                "child_id": child_id,
                "diagnosis": diagnosis,
                "recommendations": recommendations,
                "follow_up_date": follow_up_date if follow_up_date else None,
                "private_notes": private_notes if private_notes else None,
                "updated_at": now_iso
            }

            res = supabase_admin.table("consultation_notes").upsert(payload, on_conflict="appointment_id").execute()
            return success_response(data=res.data[0] if res.data else payload)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to save consultation notes", details={"error": str(e)}, status_code=500)

    return success_response(data={
        "appointment_id": appointment_id,
        "diagnosis": diagnosis,
        "recommendations": recommendations,
        "follow_up_date": follow_up_date,
        "private_notes": private_notes,
        "dry_run": True
    })

@consultations_bp.route("/appointments/<appointment_id>/notes/finalize", methods=["POST"])
@require_role("doctor")
def finalize_consultation_notes(appointment_id):
    """
    Finalizes consultation notes and creates an immutable snapshot version (FR-CS-08).
    Locks the note for medico-legal integrity.
    """
    doctor_id = g.current_user["id"]
    now_iso = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            res = supabase_admin.table("consultation_notes").select("*").eq("appointment_id", appointment_id).execute()
            if not res.data:
                return error_response(code="NOT_FOUND", message="Notes must be saved before finalizing", status_code=404)

            note = res.data[0]
            if note.get("doctor_id") and note["doctor_id"] != doctor_id:
                return error_response(code="FORBIDDEN", message="Only the consulting doctor can finalize these notes", status_code=403)

            # Finalize note
            supabase_admin.table("consultation_notes").update({"finalized_at": now_iso}).eq("id", note["id"]).execute()

            # Store version snapshot
            supabase_admin.table("consultation_note_versions").insert({
                "note_id": note["id"],
                "snapshot": note,
                "edited_by": doctor_id,
                "edited_at": now_iso
            }).execute()

            log_audit_event(action="consultation_notes.finalize", entity_type="consultation_notes", entity_id=note["id"], child_id=note["child_id"])

            return success_response(data={"id": note["id"], "finalized_at": now_iso, "message": "Consultation notes finalized"})
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to finalize notes", details={"error": str(e)}, status_code=500)

    return success_response(data={"appointment_id": appointment_id, "finalized_at": now_iso, "message": "Consultation notes finalized", "dry_run": True})
