import uuid
from datetime import datetime, date, timedelta, timezone
from flask import Blueprint, request, g
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_auth, require_role, can_access_child
from app.middleware.audit import log_audit_event
from app.routes.children import calculate_age_label
import logging

logger = logging.getLogger(__name__)

records_bp = Blueprint("records", __name__)

def compute_bmi(weight_kg, length_cm):
    """Computes BMI = kg / (m^2), rounded to 1 decimal place (FR-GR-02)."""
    if not weight_kg or not length_cm:
        return None
    try:
        w = float(weight_kg)
        l_m = float(length_cm) / 100.0
        if l_m <= 0:
            return None
        return round(w / (l_m * l_m), 1)
    except (ValueError, ZeroDivisionError):
        return None

# -----------------------------------------------------------------------------
# 1. Parent Dashboard Aggregator (PAR-01, p.11)
# -----------------------------------------------------------------------------
@records_bp.route("/parent/dashboard", methods=["GET"])
@require_role("parent")
def get_parent_dashboard():
    """
    Returns aggregated status of the active child for the Parent Dashboard (PAR-01, FR-CH-02).
    Query parameter: ?child_id=<child_id> (optional; defaults to first child if omitted).
    """
    parent_id = g.current_user["id"]
    child_id = request.args.get("child_id")

    if supabase_admin:
        try:
            # 1. If child_id is not passed, find first active child for this parent
            if not child_id:
                c_res = supabase_admin.table("child_guardians") \
                    .select("child_id, is_primary, children!inner(*)") \
                    .eq("parent_id", parent_id) \
                    .is_("children.archived_at", "null") \
                    .order("is_primary", desc=True) \
                    .limit(1) \
                    .execute()

                if not c_res.data:
                    # Empty state: Parent has 0 children
                    return success_response(data={
                        "child": None,
                        "latest_weight": None,
                        "latest_length": None,
                        "immunizations": {"given": 0, "scheduled_pending": 0},
                        "consultations": {"upcoming": 0, "pending_approval": 0},
                        "vaccines_due": []
                    })

                target_child = c_res.data[0]["children"]
                child_id = target_child["id"]
            else:
                # Validate parent has access to requested child
                if not can_access_child(parent_id, "parent", child_id):
                    return error_response(code="NOT_FOUND", message="Child profile not found or unauthorized", status_code=404)

                c_res = supabase_admin.table("children").select("*").eq("id", child_id).is_("archived_at", "null").execute()
                if not c_res.data:
                    return error_response(code="NOT_FOUND", message="Child profile not found", status_code=404)
                target_child = c_res.data[0]

            # 2. Latest Growth Measurements
            growth_res = supabase_admin.table("growth_measurements") \
                .select("weight_kg, length_cm, measured_on, bmi") \
                .eq("child_id", child_id) \
                .order("measured_on", desc=True) \
                .limit(1) \
                .execute()

            latest_weight = None
            latest_length = None
            if growth_res.data:
                g_item = growth_res.data[0]
                bmi_val = g_item.get("bmi") or compute_bmi(g_item.get("weight_kg"), g_item.get("length_cm"))
                latest_weight = {
                    "value": float(g_item["weight_kg"]) if g_item.get("weight_kg") else None,
                    "date": g_item.get("measured_on")
                }
                latest_length = {
                    "value": float(g_item["length_cm"]) if g_item.get("length_cm") else None,
                    "bmi": bmi_val
                }

            
            # 3. Immunization Counts
            imm_given = (
                supabase_admin.table("immunizations")
                .select("id", count="exact")
                .eq("child_id", child_id)
                .eq("status", "given")
                .execute().count or 0
            )

            imm_pending = (
                supabase_admin.table("immunizations")
                .select("id", count="exact")
                .eq("child_id", child_id)
                .eq("status", "scheduled")
                .execute().count or 0
            )

            # 4. Consultation / Appointment Counts
            upcoming_appts = supabase_admin.table("appointments").select("id", count="exact").eq("child_id", child_id).eq("status", "confirmed").execute().count or 0
            pending_appts = supabase_admin.table("appointments").select("id", count="exact").eq("child_id", child_id).eq("status", "pending").execute().count or 0

            # 5. Calculate Vaccines Due, Overdue, or Upcoming
            today = date.today()
            today_iso = today.isoformat()
            due_horizon = today + timedelta(days=14)

            birth_date = date.fromisoformat(target_child["birth_date"][:10])
            child_age_days = (today - birth_date).days

            # Get existing immunization records
            imm_res = (
                supabase_admin.table("immunizations")
                .select("id, vaccine_id, dose_number, status, scheduled_for, vaccines(code, name)")
                .eq("child_id", child_id)
                .execute()
            )

            given_map = {}
            scheduled_map = {}

            for item in imm_res.data or []:
                key = (item["vaccine_id"], item["dose_number"])

                if item.get("status") == "given":
                    given_map[key] = item
                elif item.get("status") == "scheduled":
                    scheduled_map[key] = item

            # Get the official vaccine schedule
            sched_res = (
                supabase_admin.table("vaccine_schedule")
                .select(
                    "vaccine_id, dose_number, min_age_days, "
                    "recommended_age_days, max_age_days, "
                    "vaccines!inner(code, name)"
                )
                .order("recommended_age_days")
                .execute()
            )

            vaccines_due = []
            processed_keys = set()

            for schedule in sched_res.data or []:
                key = (schedule["vaccine_id"], schedule["dose_number"])
                processed_keys.add(key)

                # Skip doses already administered
                if key in given_map:
                    continue

                recommended_days = schedule["recommended_age_days"]
                min_days = schedule.get("min_age_days") or 0
                max_days = schedule.get("max_age_days") or (recommended_days + 14)

                recommended_date = birth_date + timedelta(days=recommended_days)

                # Use a manually scheduled date when one exists
                existing = scheduled_map.get(key)
                scheduled_for = (
                    existing.get("scheduled_for")
                    if existing and existing.get("scheduled_for")
                    else recommended_date.isoformat()
                )

                # Determine vaccine status based on the child's age
                if child_age_days > max_days:
                    vaccine_status = "overdue"
                elif child_age_days >= min_days:
                    vaccine_status = "due"
                else:
                    vaccine_status = "upcoming"

                scheduled_date = date.fromisoformat(scheduled_for[:10])

                # Include overdue, due, and upcoming within 14 days
                if vaccine_status in ("overdue", "due", "upcoming"):
                    vaccine = schedule.get("vaccines") or {}

                    vaccines_due.append({
                        "id": existing.get("id") if existing else None,
                        "vaccine_code": vaccine.get("code"),
                        "vaccine_name": vaccine.get("name"),
                        "dose_number": schedule.get("dose_number"),
                        "scheduled_for": scheduled_for,
                        "status": (
                            "overdue"
                            if vaccine_status == "overdue"
                            else "due_soon"
                        )
                    })

            # Include manually scheduled vaccines not found in vaccine_schedule
            for key, item in scheduled_map.items():
                if key in processed_keys:
                    continue

                scheduled_for = item.get("scheduled_for")
                if not scheduled_for:
                    continue

                scheduled_date = date.fromisoformat(scheduled_for[:10])

                if scheduled_date <= due_horizon:
                    vaccine = item.get("vaccines") or {}

                    vaccines_due.append({
                        "id": item.get("id"),
                        "vaccine_code": vaccine.get("code"),
                        "vaccine_name": vaccine.get("name"),
                        "dose_number": item.get("dose_number"),
                        "scheduled_for": scheduled_for,
                        "status": (
                            "overdue"
                            if scheduled_date < today
                            else "due_soon"
                        )
                    })

            vaccines_due.sort(key=lambda v: v["scheduled_for"])


            return success_response(data={
                "child": target_child,
                "latest_weight": latest_weight,
                "latest_length": latest_length,
                "immunizations": {
                    "given": imm_given,
                    "scheduled_pending": sum(
                        1 for vaccine in vaccines_due
                        if vaccine["status"] != "overdue"
                    )
                },
                "consultations": {"upcoming": upcoming_appts, "pending_approval": pending_appts},
                "vaccines_due": vaccines_due
            })
        except Exception as e:
            logger.error(f"Error compiling parent dashboard: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to load dashboard data", details={"error": str(e)}, status_code=500)

    # In-memory realistic sample matching Figma PAR-01
    sample_child = {
        "id": child_id or "child-jian-123",
        "first_name": "Baby Jian",
        "last_name": "Dela Cruz",
        "birth_date": "2026-03-02",
        "sex": "male",
        "age_label": "8 months",
        "photo_path": None
    }
    return success_response(data={
        "child": sample_child,
        "latest_weight": {"value": 8.0, "date": "2026-11-10"},
        "latest_length": {"value": 69.0, "bmi": 16.8},
        "immunizations": {"given": 1, "scheduled_pending": 0},
        "consultations": {"upcoming": 1, "pending_approval": 1},
        "vaccines_due": [],
        "dry_run": True
    })

# -----------------------------------------------------------------------------
# 2. Health Records Overview & Unified Feed (PAR-02, p.12)
# -----------------------------------------------------------------------------
@records_bp.route("/children/<child_id>/records/overview", methods=["GET"])
@require_auth
def get_records_overview(child_id):
    """
    Returns Growth Summary card data and Recent Records feed for Health Records Overview tab.
    (PAR-02, Specification §8.7).
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id, needed_scope="basic"):
        return error_response(code="NOT_FOUND", message="Child profile not found or unauthorized", status_code=404)

    if role in ["doctor", "admin"]:
        log_audit_event(action="child.records.overview", entity_type="children", entity_id=child_id, child_id=child_id)

    if supabase_admin:
        try:
            # 1. Growth series for chart (last 10 entries ascending)
            growth_res = supabase_admin.table("growth_measurements") \
                .select("id, measured_on, weight_kg, length_cm, head_circ_cm, bmi") \
                .eq("child_id", child_id) \
                .order("measured_on", desc=False) \
                .limit(10) \
                .execute()

            growth_series = growth_res.data
            latest_growth = growth_series[-1] if growth_series else None

            # 2. Recent typed records (merged top 10 from immunizations, checkups, growth)
            recent_items = []

            # Checkups
            ck_res = supabase_admin.table("checkups") \
                .select("id, checkup_type, checkup_date, summary, provider_name") \
                .eq("child_id", child_id) \
                .order("checkup_date", desc=True) \
                .limit(5) \
                .execute()
            for ck in ck_res.data:
                recent_items.append({
                    "id": ck["id"],
                    "type": "checkup",
                    "title": ck.get("checkup_type", "Routine Checkup"),
                    "subtitle": ck.get("summary") or f"Provider: {ck.get('provider_name', 'General Pediatrician')}",
                    "date": ck.get("checkup_date")
                })

            # Immunizations
            imm_res = supabase_admin.table("immunizations") \
                .select("id, vaccine_id, administered_on, status, batch_label, vaccines(name, code)") \
                .eq("child_id", child_id) \
                .eq("status", "given") \
                .order("administered_on", desc=True) \
                .limit(5) \
                .execute()
            for imm in imm_res.data:
                vac = imm.get("vaccines") or {}
                recent_items.append({
                    "id": imm["id"],
                    "type": "immunization",
                    "title": imm.get("batch_label") or f"{vac.get('name', 'Vaccine')} Given",
                    "subtitle": f"{vac.get('code', '')} Dose Administered",
                    "date": imm.get("administered_on")
                })

            # Growth entries
            for gm in (growth_series[-5:] if growth_series else []):
                recent_items.append({
                    "id": gm["id"],
                    "type": "growth",
                    "title": "Growth Measurement",
                    "subtitle": f"Weight: {gm.get('weight_kg')} kg • Length: {gm.get('length_cm')} cm",
                    "date": gm.get("measured_on")
                })

            # Sort merged recent items descending by date
            recent_items.sort(key=lambda x: x.get("date") or "", reverse=True)

            return success_response(data={
                "growth_summary": {
                    "latest": latest_growth,
                    "series": growth_series
                },
                "recent_records": recent_items[:10]
            })
        except Exception as e:
            logger.error(f"Error fetching records overview: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to load records overview", details={"error": str(e)}, status_code=500)

    # Dry-run fallback matching Figma p.12
    return success_response(data={
        "growth_summary": {
            "latest": {"weight_kg": 8.0, "length_cm": 69.0, "bmi": 16.8, "measured_on": "2026-11-10"},
            "series": [
                {"measured_on": "2026-05-10", "weight_kg": 5.2, "length_cm": 58.0, "bmi": 15.5},
                {"measured_on": "2026-08-10", "weight_kg": 7.0, "length_cm": 64.0, "bmi": 17.1},
                {"measured_on": "2026-11-10", "weight_kg": 8.0, "length_cm": 69.0, "bmi": 16.8}
            ]
        },
        "recent_records": [
            {"id": "rec-1", "type": "immunization", "title": "6-Month Vaccines", "subtitle": "Pentavalent, OPV, PCV", "date": "2026-11-14"},
            {"id": "rec-2", "type": "checkup", "title": "Routine Checkup", "subtitle": "Healthy weight gain and milestone progression", "date": "2026-11-10"},
            {"id": "rec-3", "type": "growth", "title": "Growth Measurement", "subtitle": "Weight: 8.0 kg • Length: 69.0 cm", "date": "2026-11-10"}
        ],
        "dry_run": True
    })

# -----------------------------------------------------------------------------
# 3. Checkups CRUD (FR-CK-01, Specification §8.7)
# -----------------------------------------------------------------------------
@records_bp.route("/children/<child_id>/checkups", methods=["GET"])
@require_auth
def list_checkups(child_id):
    """Lists checkups for a given child."""
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id, needed_scope="basic"):
        return error_response(code="NOT_FOUND", message="Child profile not found or unauthorized", status_code=404)

    if supabase_admin:
        try:
            res = supabase_admin.table("checkups") \
                .select("*, doctor_profiles(prc_license_no, profiles(first_name, last_name))") \
                .eq("child_id", child_id) \
                .order("checkup_date", desc=True) \
                .execute()
            return success_response(data=res.data)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to list checkups", details={"error": str(e)}, status_code=500)

    return success_response(data=[])

@records_bp.route("/children/<child_id>/checkups", methods=["POST"])
@require_auth
def create_checkup(child_id):
    """
    Creates a new checkup record (FR-CK-01).
    Recorded by parent or doctor with access grant.
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id, needed_scope="basic"):
        return error_response(code="NOT_FOUND", message="Child profile not found or unauthorized", status_code=404)

    data = request.get_json() or {}
    checkup_type = data.get("checkup_type", "Routine Checkup").strip()
    checkup_date_str = data.get("checkup_date", date.today().isoformat()).strip()
    provider_name = data.get("provider_name", "").strip()
    summary = data.get("summary", "").strip()
    findings = data.get("findings", "").strip()
    appointment_id = data.get("appointment_id")

    if not checkup_type:
        return error_response(code="VALIDATION_ERROR", message="checkup_type is required", status_code=400)

    try:
        datetime.strptime(checkup_date_str, "%Y-%m-%d")
    except ValueError:
        return error_response(code="VALIDATION_ERROR", message="checkup_date must be in YYYY-MM-DD format", status_code=400)

    payload = {
        "child_id": child_id,
        "checkup_type": checkup_type,
        "checkup_date": checkup_date_str,
        "provider_name": provider_name if provider_name else None,
        "summary": summary if summary else None,
        "findings": findings if findings else None,
        "source": "doctor" if role == "doctor" else "parent",
        "recorded_by": user_id,
        "appointment_id": appointment_id if appointment_id else None
    }

    if role == "doctor":
        payload["doctor_id"] = user_id

    if supabase_admin:
        try:
            res = supabase_admin.table("checkups").insert(payload).execute()
            if role == "doctor":
                log_audit_event(action="checkup.create", entity_type="checkups", child_id=child_id)
            return success_response(data=res.data[0] if res.data else {}, status_code=201)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to create checkup", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": str(uuid.uuid4()), **payload, "dry_run": True}, status_code=201)

@records_bp.route("/checkups/<checkup_id>", methods=["GET"])
@require_auth
def get_checkup_detail(checkup_id):
    """Retrieves checkup detail by ID."""
    if supabase_admin:
        try:
            res = supabase_admin.table("checkups").select("*").eq("id", checkup_id).execute()
            if not res.data:
                return error_response(code="NOT_FOUND", message="Checkup record not found", status_code=404)
            ck = res.data[0]
            if not can_access_child(g.current_user["id"], g.current_user["role"], ck["child_id"]):
                return error_response(code="NOT_FOUND", message="Checkup record not found", status_code=404)
            return success_response(data=ck)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to retrieve checkup", details={"error": str(e)}, status_code=500)
    return success_response(data={"id": checkup_id, "checkup_type": "Routine Checkup", "dry_run": True})

# -----------------------------------------------------------------------------
# 4. Medical History CRUD (FR-CK-03, Specification §8.7)
# -----------------------------------------------------------------------------
@records_bp.route("/children/<child_id>/medical-history", methods=["GET"])
@require_auth
def list_medical_history(child_id):
    """
    Lists medical history entries (conditions, allergies, medications, surgeries, etc.).
    Requires full grant scope for doctors (FR-AC-02, §8.7).
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id, needed_scope="full"):
        return error_response(code="NOT_FOUND", message="Child medical history not found or unauthorized", status_code=404)

    entry_type = request.args.get("entry_type")

    if supabase_admin:
        try:
            query = supabase_admin.table("medical_history_entries") \
                .select("*") \
                .eq("child_id", child_id) \
                .order("created_at", desc=True)
            if entry_type:
                query = query.eq("entry_type", entry_type)
            res = query.execute()

            if role in ["doctor", "admin"]:
                log_audit_event(action="medical_history.read", entity_type="children", entity_id=child_id, child_id=child_id)

            return success_response(data=res.data)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to load medical history", details={"error": str(e)}, status_code=500)

    return success_response(data=[])

@records_bp.route("/children/<child_id>/medical-history", methods=["POST"])
@require_auth
def create_medical_history_entry(child_id):
    """
    Creates a medical history record (condition, allergy, medication, surgery, hospitalization, family_history, note).
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id, needed_scope="full"):
        return error_response(code="NOT_FOUND", message="Child profile not found or unauthorized", status_code=404)

    data = request.get_json() or {}
    entry_type = data.get("entry_type", "").strip().lower()
    title = data.get("title", "").strip()
    description = data.get("description", "").strip()
    onset_date = data.get("onset_date")
    resolved_date = data.get("resolved_date")

    valid_types = ["condition", "allergy", "medication", "surgery", "hospitalization", "family_history", "note"]
    if entry_type not in valid_types:
        return error_response(code="VALIDATION_ERROR", message=f"entry_type must be one of: {', '.join(valid_types)}", status_code=400)

    if not title:
        return error_response(code="VALIDATION_ERROR", message="title is required", status_code=400)

    payload = {
        "child_id": child_id,
        "entry_type": entry_type,
        "title": title,
        "description": description if description else None,
        "onset_date": onset_date if onset_date else None,
        "resolved_date": resolved_date if resolved_date else None,
        "source": "doctor" if role == "doctor" else "parent",
        "recorded_by": user_id
    }

    if supabase_admin:
        try:
            res = supabase_admin.table("medical_history_entries").insert(payload).execute()
            if role == "doctor":
                log_audit_event(action="medical_history.create", entity_type="medical_history_entries", child_id=child_id)
            return success_response(data=res.data[0] if res.data else {}, status_code=201)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to create medical history entry", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": str(uuid.uuid4()), **payload, "dry_run": True}, status_code=201)
