import uuid
from datetime import datetime, date, timedelta, time, timezone
from flask import Blueprint, request, g
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_role, can_access_child
from app.middleware.audit import log_audit_event
from app.routes.children import calculate_age_label
import logging

logger = logging.getLogger(__name__)

doctor_portal_bp = Blueprint("doctor_portal", __name__)


@doctor_portal_bp.route("/doctor/dashboard", methods=["GET"])
@require_role("doctor")
def get_doctor_dashboard():
    """
    Live doctor dashboard using actual Supabase records.
    """
    doctor_id = g.current_user["id"]

    try:
        if not supabase_admin:
            raise Exception("Supabase admin client is unavailable")

        # Use UTC boundaries consistently with database timestamps.
        now = datetime.now(timezone.utc)
        today = now.date()

        today_start = datetime.combine(
            today, time.min, tzinfo=timezone.utc
        )
        today_end = today_start + timedelta(days=1)

        month_start = datetime(
            today.year, today.month, 1, tzinfo=timezone.utc
        )

        if today.month == 12:
            next_month = datetime(
                today.year + 1, 1, 1, tzinfo=timezone.utc
            )
        else:
            next_month = datetime(
                today.year, today.month + 1, 1, tzinfo=timezone.utc
            )

        # 1. Today's appointments.
        today_appts_res = (
            supabase_admin.table("appointments")
            .select(
                "id, child_id, starts_at, ends_at, status, mode, "
                "reason, children(first_name, last_name, sex, "
                "birth_date, photo_path)"
            )
            .eq("doctor_id", doctor_id)
            .gte("starts_at", today_start.isoformat())
            .lt("starts_at", today_end.isoformat())
            .order("starts_at")
            .execute()
        )

        today_items = today_appts_res.data or []

        completed_today = sum(
            1 for appointment in today_items
            if appointment["status"] == "completed"
        )

        todays_schedule = []

        for appointment in today_items:
            child = appointment.get("children") or {}

            starts_at = datetime.fromisoformat(
                appointment["starts_at"].replace("Z", "+00:00")
            )

            todays_schedule.append({
                "id": appointment["id"],
                "time": starts_at.strftime("%I:%M %p"),
                "baby_name": (
                    f"{child.get('first_name', '')} "
                    f"{child.get('last_name', '')}"
                ).strip() or "Baby",
                "sex": child.get("sex"),
                "age_label": calculate_age_label(
                    child.get("birth_date")
                ),
                "type": appointment["reason"],
                "mode": appointment["mode"],
                "status": appointment["status"]
            })

        # 2. Pending appointment requests.
        pending_res = (
            supabase_admin.table("appointments")
            .select(
                "id, starts_at, reason, mode, parent_notes, "
                "children(first_name, last_name, sex, birth_date)"
            )
            .eq("doctor_id", doctor_id)
            .eq("status", "pending")
            .order("starts_at")
            .execute()
        )

        pending_items = []

        for appointment in pending_res.data or []:
            child = appointment.get("children") or {}

            pending_items.append({
                "id": appointment["id"],
                "baby_name": (
                    f"{child.get('first_name', '')} "
                    f"{child.get('last_name', '')}"
                ).strip() or "Baby",
                "reason": appointment["reason"],
                "mode": appointment["mode"],
                "date_time": appointment["starts_at"],
                "notes": appointment.get("parent_notes")
            })

        # 3. Retrieve this doctor's access grants.
        grants_res = (
            supabase_admin.table("record_access_grants")
            .select("child_id, granted_at, expires_at, revoked_at")
            .eq("doctor_id", doctor_id)
            .execute()
        )

        grant_rows = grants_res.data or []

        active_grants = []

        for grant in grant_rows:
            if grant.get("revoked_at") is not None:
                continue

            expires_at = grant.get("expires_at")

            if expires_at:
                expiry = datetime.fromisoformat(
                    expires_at.replace("Z", "+00:00")
                )

                if expiry <= now:
                    continue

            active_grants.append(grant)

        # Count distinct children, not grant rows.
        active_child_ids = {
            grant["child_id"]
            for grant in active_grants
        }

        # Find each child's earliest active grant.
        first_grant_by_child = {}

        for grant in active_grants:
            child_id = grant["child_id"]
            granted_at = grant.get("granted_at")

            if not granted_at:
                continue

            granted_date = datetime.fromisoformat(
                granted_at.replace("Z", "+00:00")
            )

            if (
                child_id not in first_grant_by_child
                or granted_date < first_grant_by_child[child_id]
            ):
                first_grant_by_child[child_id] = granted_date

        new_this_month = sum(
            1 for granted_date in first_grant_by_child.values()
            if month_start <= granted_date < next_month
        )

        # 4. Count completed appointments this month.
        completed_res = (
            supabase_admin.table("appointments")
            .select("id", count="exact")
            .eq("doctor_id", doctor_id)
            .eq("status", "completed")
            .gte("completed_at", month_start.isoformat())
            .lt("completed_at", next_month.isoformat())
            .execute()
        )

        completed_this_month = completed_res.count or 0

        # 5. Return actual database results.
        return success_response(data={
            "today": {
                "total": len(today_items),
                "completed": completed_today
            },
            "pending_requests": {
                "count": len(pending_items),
                "items": pending_items
            },
            "total_patients": {
                "count": len(active_child_ids),
                "new_this_month": new_this_month
            },
            "completed_this_month": completed_this_month,
            "todays_schedule": todays_schedule
        })

    except Exception as e:
        logger.error(f"Error compiling doctor dashboard: {e}")

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to load doctor dashboard.",
            status_code=500
        )


@doctor_portal_bp.route("/doctor/patients", methods=["GET"])
@require_role("doctor")
def list_doctor_patients():
    """
    Lists patients with active access grants for this doctor.
    Supports search and pagination.
    """
    doctor_id = g.current_user["id"]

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
            message="Page and page_size must be valid integers.",
            status_code=400
        )

    try:
        now = datetime.now(timezone.utc)

        # 1. Retrieve active access grants.
        grants_res = (
            supabase_admin.table("record_access_grants")
            .select(
                "child_id, scope, granted_at, expires_at, revoked_at"
            )
            .eq("doctor_id", doctor_id)
            .execute()
        )

        active_grants = {}

        for grant in grants_res.data or []:
            if grant.get("revoked_at") is not None:
                continue

            expires_at = grant.get("expires_at")

            if expires_at:
                expiry = datetime.fromisoformat(
                    expires_at.replace("Z", "+00:00")
                )
                if expiry <= now:
                    continue

            child_id = grant["child_id"]

            # Keep one grant per child.
            active_grants[child_id] = grant

        child_ids = list(active_grants.keys())

        if not child_ids:
            return success_response(
                data=[],
                meta={
                    "page": page,
                    "page_size": page_size,
                    "total": 0
                }
            )

        # 2. Retrieve actual child profiles.
        children_res = (
            supabase_admin.table("children")
            .select(
                "id, first_name, last_name, birth_date, "
                "sex, photo_path"
            )
            .in_("id", child_ids)
            .is_("archived_at", "null")
            .execute()
        )

        children = children_res.data or []

        # 3. Retrieve appointments for these children.
        appointments_res = (
            supabase_admin.table("appointments")
            .select("child_id, starts_at, status")
            .eq("doctor_id", doctor_id)
            .in_("child_id", child_ids)
            .neq("status", "cancelled")
            .order("starts_at")
            .execute()
        )

        appointments_by_child = {}

        for appointment in appointments_res.data or []:
            child_id = appointment["child_id"]
            appointments_by_child.setdefault(
                child_id, []
            ).append(appointment)

        # 4. Retrieve immunization records.
        immunizations_res = (
            supabase_admin.table("immunizations")
            .select("child_id, vaccine_id, dose_number, status")
            .in_("child_id", child_ids)
            .execute()
        )

        immunizations_by_child = {}

        for record in immunizations_res.data or []:
            immunizations_by_child.setdefault(
                record["child_id"], []
            ).append(record)

        # 5. Retrieve vaccine schedule.
        schedule_res = (
            supabase_admin.table("vaccine_schedule")
            .select(
                "vaccine_id, dose_number, recommended_age_days"
            )
            .execute()
        )

        vaccine_schedule = schedule_res.data or []

        patients = []

        for child in children:
            child_id = child["id"]
            birth_date = date.fromisoformat(child["birth_date"])

            age_days = (now.date() - birth_date).days

            age_label = calculate_age_label(
                child["birth_date"]
            )

            # Determine vaccination tracking status.
            required_doses = [
                dose for dose in vaccine_schedule
                if dose["recommended_age_days"] <= age_days
            ]

            given_doses = {
                (record["vaccine_id"], record["dose_number"])
                for record in immunizations_by_child.get(
                    child_id, []
                )
                if record["status"] == "given"
            }

            if not required_doses:
                health_status = "up_to_date"
            elif not vaccine_schedule:
                health_status = "unknown"
            else:
                missing_doses = [
                    dose for dose in required_doses
                    if (
                        dose["vaccine_id"],
                        dose["dose_number"]
                    ) not in given_doses
                ]

                health_status = (
                    "vaccine_due" if missing_doses
                    else "up_to_date"
                )

            # Determine last and next appointments.
            child_appointments = appointments_by_child.get(
                child_id, []
            )

            completed_visits = [
                appointment for appointment in child_appointments
                if appointment["status"] == "completed"
            ]

            upcoming_visits = []

            for appointment in child_appointments:
                starts_at = datetime.fromisoformat(
                    appointment["starts_at"].replace(
                        "Z", "+00:00"
                    )
                )

                if (
                    starts_at >= now
                    and appointment["status"] in (
                        "pending", "confirmed"
                    )
                ):
                    upcoming_visits.append(appointment)

            last_visit = None

            if completed_visits:
                last_visit = max(
                    completed_visits,
                    key=lambda item: item["starts_at"]
                )["starts_at"]

            next_visit = None

            if upcoming_visits:
                next_visit = min(
                    upcoming_visits,
                    key=lambda item: item["starts_at"]
                )["starts_at"]

            first_name = child.get("first_name") or ""
            last_name = child.get("last_name") or ""

            name = (
                f"Baby {first_name} {last_name}"
            ).strip()

            if search_q and search_q not in name.lower():
                continue

            grant = active_grants[child_id]

            patients.append({
                "child_id": child_id,
                "name": name,
                "first_name": first_name,
                "last_name": last_name,
                "sex": child.get("sex"),
                "birth_date": child["birth_date"],
                "age_label": age_label,
                "photo_path": child.get("photo_path"),
                "health_status": health_status,
                "last_visit": last_visit,
                "next_visit": next_visit,
                "scope": grant.get("scope", "basic")
            })

        # 6. Apply pagination.
        total = len(patients)
        start = (page - 1) * page_size
        end = start + page_size

        return success_response(
            data=patients[start:end],
            meta={
                "page": page,
                "page_size": page_size,
                "total": total
            }
        )

    except Exception as e:
        logger.error(f"Error listing doctor patients: {e}")

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to retrieve doctor patients.",
            status_code=500
        )


@doctor_portal_bp.route(
    "/doctor/patients/<child_id>",
    methods=["GET"]
)
@require_role("doctor")
def get_patient_record(child_id):
    """
    Retrieves actual patient information for an authorized doctor.
    Requires an active access grant.
    """
    doctor_id = g.current_user["id"]

    try:
        if not can_access_child(
            doctor_id, "doctor", child_id
        ):
            return error_response(
                code="NOT_FOUND",
                message="Patient not found or unauthorized.",
                status_code=404
            )

        # Retrieve actual child information.
        child_res = (
            supabase_admin.table("children")
            .select(
                "id, first_name, last_name, birth_date, "
                "sex, blood_type, photo_path"
            )
            .eq("id", child_id)
            .is_("archived_at", "null")
            .maybe_single()
            .execute()
        )

        child = child_res.data

        if not child:
            return error_response(
                code="NOT_FOUND",
                message="Patient not found.",
                status_code=404
            )

        # Retrieve the doctor's active access grant.
        grant_res = (
            supabase_admin.table("record_access_grants")
            .select("scope, granted_at, expires_at")
            .eq("doctor_id", doctor_id)
            .eq("child_id", child_id)
            .is_("revoked_at", "null")
            .execute()
        )

        now = datetime.now(timezone.utc)

        active_grants = []

        for grant in grant_res.data or []:
            expires_at = grant.get("expires_at")

            if expires_at:
                expiry = datetime.fromisoformat(
                    expires_at.replace("Z", "+00:00")
                )
                if expiry <= now:
                    continue

            active_grants.append(grant)

        if not active_grants:
            return error_response(
                code="NOT_FOUND",
                message="Patient not found or unauthorized.",
                status_code=404
            )

        grant = active_grants[0]

        log_audit_event(
            action="patient_record.view",
            entity_type="children",
            entity_id=child_id,
            child_id=child_id
        )

        first_name = child.get("first_name") or ""
        last_name = child.get("last_name") or ""

        return success_response(data={
            "child_id": child["id"],
            "name": f"Baby {first_name} {last_name}".strip(),
            "first_name": first_name,
            "last_name": last_name,
            "sex": child.get("sex"),
            "birth_date": child["birth_date"],
            "age_label": calculate_age_label(
                child["birth_date"]
            ),
            "blood_type": child.get("blood_type"),
            "photo_path": child.get("photo_path"),
            "grant_scope": grant.get("scope", "basic"),
            "message": "Authorized for clinical tracking"
        })

    except Exception as e:
        logger.error(f"Error retrieving patient record: {e}")

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to retrieve patient record.",
            status_code=500
        )



@doctor_portal_bp.route("/doctor/schedule", methods=["GET"])
@require_role("doctor")
def get_doctor_schedule_grid():
    """
    Weekly schedule grid with live appointments,
    availability rules, and time blocks.
    Query parameter: ?week_start=YYYY-MM-DD
    """
    doctor_id = g.current_user["id"]

    try:
        # 1. Determine the requested week.
        week_start_str = request.args.get(
            "week_start",
            date.today().isoformat()
        )

        requested_date = date.fromisoformat(week_start_str)

        # Normalize to Monday.
        monday = requested_date - timedelta(
            days=requested_date.weekday()
        )
        next_monday = monday + timedelta(days=7)

        week_start_dt = datetime.combine(
            monday, time.min, tzinfo=timezone.utc
        )
        week_end_dt = datetime.combine(
            next_monday, time.min, tzinfo=timezone.utc
        )

        # 2. Get actual weekly availability rules.
        availability_res = (
            supabase_admin.table("doctor_availability_rules")
            .select("*")
            .eq("doctor_id", doctor_id)
            .order("weekday")
            .execute()
        )

        availability = availability_res.data or []

        # 3. Get actual time blocks overlapping this week.
        blocks_res = (
            supabase_admin.table("doctor_time_blocks")
            .select("*")
            .eq("doctor_id", doctor_id)
            .lt("starts_at", week_end_dt.isoformat())
            .gt("ends_at", week_start_dt.isoformat())
            .execute()
        )

        time_blocks = blocks_res.data or []

        # 4. Get actual appointments assigned to this doctor.
        appointments_res = (
            supabase_admin.table("appointments")
            .select(
                "id, child_id, starts_at, ends_at, "
                "status, mode, reason, "
                "children(first_name, last_name)"
            )
            .eq("doctor_id", doctor_id)
            .gte("starts_at", week_start_dt.isoformat())
            .lt("starts_at", week_end_dt.isoformat())
            .order("starts_at")
            .execute()
        )

        appointments = []

        for item in appointments_res.data or []:
            child = item.get("children") or {}

            starts_at = datetime.fromisoformat(
                item["starts_at"].replace("Z", "+00:00")
            )

            baby_name = (
                f"{child.get('first_name', '')} "
                f"{child.get('last_name', '')}"
            ).strip()

            appointments.append({
                "id": item["id"],
                "child_id": item["child_id"],
                "baby_name": baby_name or "Baby",
                "time": starts_at.strftime("%H:%M"),
                "weekday": starts_at.isoweekday(),
                "starts_at": item["starts_at"],
                "ends_at": item["ends_at"],
                "status": item["status"],
                "mode": item["mode"],
                "reason": item["reason"]
            })

        return success_response(data={
            "doctor_id": doctor_id,
            "week_start": monday.isoformat(),
            "weekly_availability": availability,
            "time_blocks": time_blocks,
            "appointments": appointments
        })

    except ValueError:
        return error_response(
            code="VALIDATION_ERROR",
            message="Invalid week_start date. Use YYYY-MM-DD.",
            status_code=400
        )

    except Exception as e:
        logger.error(f"Error loading doctor schedule: {e}")

        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to load doctor schedule.",
            status_code=500
        )

def validate_availability_payload(data):
    """Validate a doctor's weekly availability rule."""
    if not isinstance(data, dict):
        return "Request body must be a JSON object."

    weekday = data.get("weekday")
    start_time = data.get("start_time")
    end_time = data.get("end_time")
    mode = data.get("mode")

    if isinstance(weekday, bool) or not isinstance(weekday, int) or weekday < 0 or weekday > 6:
        return "Weekday must be a number from 0 (Sunday) to 6 (Saturday)."

    if not isinstance(start_time, str) or not isinstance(end_time, str):
        return "Start time and end time are required."

    try:
        start = time.fromisoformat(start_time)
        end = time.fromisoformat(end_time)
    except ValueError:
        return "Times must use HH:MM format."

    if start >= end:
        return "End time must be later than start time."

    if mode not in (None, "in_clinic", "video", "chat"):
        return "Mode must be in_clinic, video, or null."

    return None


@doctor_portal_bp.route(
    "/doctor/schedule/rules",
    methods=["POST"]
)
@require_role("doctor")
def add_doctor_availability_rule():
    doctor_id = g.current_user["id"]

    data = request.get_json(silent=True) or {}
    validation_error = validate_availability_payload(data)

    if validation_error:
        return error_response(
            code="VALIDATION_ERROR",
            message=validation_error,
            status_code=400
        )

    try:
        payload = {
            "doctor_id": doctor_id,
            "weekday": data["weekday"],
            "start_time": data["start_time"],
            "end_time": data["end_time"],
            "mode": data.get("mode")
        }

        result = (
            supabase_admin.table("doctor_availability_rules")
            .insert(payload)
            .execute()
        )

        if not result.data:
            raise Exception("Availability rule was not created.")

        return success_response(
            data=result.data[0],
            status_code=201
        )

    except Exception as e:
        logger.error(f"Error adding doctor availability: {e}")
        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to add availability.",
            status_code=500
        )


@doctor_portal_bp.route(
    "/doctor/schedule/rules/<rule_id>",
    methods=["PUT"]
)
@require_role("doctor")
def update_doctor_availability_rule(rule_id):
    doctor_id = g.current_user["id"]

    data = request.get_json(silent=True) or {}
    validation_error = validate_availability_payload(data)

    if validation_error:
        return error_response(
            code="VALIDATION_ERROR",
            message=validation_error,
            status_code=400
        )

    try:
        payload = {
            "weekday": data["weekday"],
            "start_time": data["start_time"],
            "end_time": data["end_time"],
            "mode": data.get("mode")
        }

        result = (
            supabase_admin.table("doctor_availability_rules")
            .update(payload)
            .eq("id", rule_id)
            .eq("doctor_id", doctor_id)
            .execute()
        )

        if not result.data:
            return error_response(
                code="NOT_FOUND",
                message="Availability rule not found.",
                status_code=404
            )

        return success_response(data=result.data[0])

    except Exception as e:
        logger.error(f"Error updating doctor availability: {e}")
        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to update availability.",
            status_code=500
        )


@doctor_portal_bp.route(
    "/doctor/schedule/rules/<rule_id>",
    methods=["DELETE"]
)
@require_role("doctor")
def delete_doctor_availability_rule(rule_id):
    doctor_id = g.current_user["id"]

    try:
        result = (
            supabase_admin.table("doctor_availability_rules")
            .delete()
            .eq("id", rule_id)
            .eq("doctor_id", doctor_id)
            .select("id")
            .execute()
        )

        if not result.data:
            return error_response(
                code="NOT_FOUND",
                message="Availability rule not found.",
                status_code=404
            )

        return success_response(
            data={
                "id": rule_id,
                "message": "Availability removed successfully."
            }
        )

    except Exception as e:
        logger.error(f"Error deleting doctor availability: {e}")
        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to delete availability.",
            status_code=500
        )