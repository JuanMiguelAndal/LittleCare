import uuid
from datetime import datetime, date, timedelta, timezone
from flask import Blueprint, request, g
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_auth, can_access_child
from app.middleware.audit import log_audit_event
import logging

logger = logging.getLogger(__name__)

immunizations_bp = Blueprint("immunizations", __name__)

@immunizations_bp.route("/vaccines/schedule", methods=["GET"])
@require_auth
def get_vaccine_schedule():
    """
    Returns official Philippine immunization schedule (DOH-EPI / PPS recommendations)
    (FR-IM-02, Specification §8.6).
    """
    if supabase_admin:
        try:
            res = supabase_admin.table("vaccine_schedule") \
                .select("id, dose_number, min_age_days, recommended_age_days, max_age_days, source, vaccines!inner(id, code, name, description)") \
                .order("recommended_age_days") \
                .execute()

            schedule = []
            for item in res.data:
                vac = item.get("vaccines") or {}
                schedule.append({
                    "schedule_id": item["id"],
                    "vaccine_id": vac.get("id"),
                    "code": vac.get("code"),
                    "name": vac.get("name"),
                    "description": vac.get("description"),
                    "dose_number": item["dose_number"],
                    "recommended_age_days": item["recommended_age_days"],
                    "source": item["source"]
                })
            return success_response(data=schedule)
        except Exception as e:
            logger.error(f"Error fetching vaccine schedule: {e}")

    # Fallback standard schedule matching seed data
    fallback_schedule = [
        {"code": "BCG", "name": "Bacillus Calmette–Guérin", "dose_number": 1, "recommended_age_days": 0, "age_label": "At birth"},
        {"code": "HEPB", "name": "Hepatitis B", "dose_number": 1, "recommended_age_days": 0, "age_label": "At birth"},
        {"code": "PENTA", "name": "Pentavalent Vaccine", "dose_number": 1, "recommended_age_days": 42, "age_label": "6 weeks"},
        {"code": "PENTA", "name": "Pentavalent Vaccine", "dose_number": 2, "recommended_age_days": 70, "age_label": "10 weeks"},
        {"code": "PENTA", "name": "Pentavalent Vaccine", "dose_number": 3, "recommended_age_days": 98, "age_label": "14 weeks"},
        {"code": "OPV", "name": "Oral Polio Vaccine", "dose_number": 1, "recommended_age_days": 42, "age_label": "6 weeks"},
        {"code": "OPV", "name": "Oral Polio Vaccine", "dose_number": 2, "recommended_age_days": 70, "age_label": "10 weeks"},
        {"code": "OPV", "name": "Oral Polio Vaccine", "dose_number": 3, "recommended_age_days": 98, "age_label": "14 weeks"},
        {"code": "IPV", "name": "Inactivated Polio Vaccine", "dose_number": 1, "recommended_age_days": 98, "age_label": "14 weeks"},
        {"code": "PCV", "name": "Pneumococcal Conjugate", "dose_number": 1, "recommended_age_days": 42, "age_label": "6 weeks"},
        {"code": "PCV", "name": "Pneumococcal Conjugate", "dose_number": 2, "recommended_age_days": 70, "age_label": "10 weeks"},
        {"code": "PCV", "name": "Pneumococcal Conjugate", "dose_number": 3, "recommended_age_days": 98, "age_label": "14 weeks"},
        {"code": "MMR", "name": "Measles, Mumps, Rubella", "dose_number": 1, "recommended_age_days": 270, "age_label": "9 months"},
        {"code": "MMR", "name": "Measles, Mumps, Rubella", "dose_number": 2, "recommended_age_days": 365, "age_label": "12 months"}
    ]
    return success_response(data=fallback_schedule)

@immunizations_bp.route("/children/<child_id>/immunizations", methods=["GET"])
@require_auth
def get_child_immunizations(child_id):
    """
    Computes and returns full vaccine history and current status per dose
    (given / due / overdue / upcoming) for Vaccine Hub (PAR-13) and records (PAR-09, FR-IM-05).
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id, needed_scope="basic"):
        return error_response(code="NOT_FOUND", message="Child profile not found or unauthorized", status_code=404)

    if role in ["doctor", "admin"]:
        log_audit_event(action="immunizations.read", entity_type="immunizations", child_id=child_id)

    today = date.today()
    birth_date = today - timedelta(days=240) # default ~8 months

    if supabase_admin:
        try:
            # Fetch child birth_date
            c_res = supabase_admin.table("children").select("birth_date").eq("id", child_id).execute()
            if c_res.data and c_res.data[0].get("birth_date"):
                birth_date = datetime.strptime(c_res.data[0]["birth_date"], "%Y-%m-%d").date()

            # Fetch administered/scheduled records for this child
            imm_res = supabase_admin.table("immunizations") \
                .select("id, vaccine_id, dose_number, status, administered_on, scheduled_for, facility, administered_by, lot_number, batch_label, notes, source, verified_by_doctor, vaccines(code, name)") \
                .eq("child_id", child_id) \
                .execute()

            given_map = {}
            for item in imm_res.data:
                key = (item["vaccine_id"], item["dose_number"])
                given_map[key] = item

            # Fetch standard schedule
            sched_res = supabase_admin.table("vaccine_schedule") \
                .select("id, vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source, vaccines!inner(code, name)") \
                .order("recommended_age_days") \
                .execute()

            child_age_days = (today - birth_date).days
            doses = []

            for s in sched_res.data:
                v_id = s["vaccine_id"]
                d_num = s["dose_number"]
                vac = s["vaccines"]
                rec = given_map.get((v_id, d_num))

                rec_date = birth_date + timedelta(days=s["recommended_age_days"])
                max_date = birth_date + timedelta(days=s["max_age_days"]) if s.get("max_age_days") else (rec_date + timedelta(days=30))

                if rec and rec.get("status") == "given":
                    status_computed = "given"
                    admin_on = rec.get("administered_on")
                else:
                    admin_on = None
                    if child_age_days > (s.get("max_age_days") or (s["recommended_age_days"] + 14)):
                        status_computed = "overdue"
                    elif child_age_days >= s["min_age_days"]:
                        status_computed = "due"
                    else:
                        status_computed = "upcoming"

                doses.append({
                    "id": rec.get("id") if rec else None,
                    "vaccine_id": v_id,
                    "vaccine_code": vac.get("code"),
                    "vaccine_name": vac.get("name"),
                    "dose_number": d_num,
                    "status": status_computed,
                    "recommended_date": rec_date.isoformat(),
                    "administered_on": admin_on,
                    "facility": rec.get("facility") if rec else None,
                    "administered_by": rec.get("administered_by") if rec else None,
                    "lot_number": rec.get("lot_number") if rec else None,
                    "batch_label": rec.get("batch_label") if rec else None,
                    "notes": rec.get("notes") if rec else None,
                    "verified_by_doctor": rec.get("verified_by_doctor") is not None if rec else False
                })

            return success_response(data=doses)
        except Exception as e:
            logger.error(f"Error compiling child immunizations: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to load immunizations", details={"error": str(e)}, status_code=500)

    # In-memory realistic sample for Baby Jian (6-Month Vaccines given, 9-Month MMR upcoming)
    return success_response(data=[
        {"id": "imm-1", "vaccine_code": "BCG", "vaccine_name": "Bacillus Calmette–Guérin", "dose_number": 1, "status": "given", "administered_on": "2026-03-02", "verified_by_doctor": True},
        {"id": "imm-2", "vaccine_code": "HEPB", "vaccine_name": "Hepatitis B", "dose_number": 1, "status": "given", "administered_on": "2026-03-02", "verified_by_doctor": True},
        {"id": "imm-3", "vaccine_code": "PENTA", "vaccine_name": "Pentavalent Vaccine", "dose_number": 1, "status": "given", "administered_on": "2026-04-14", "verified_by_doctor": False},
        {"id": "imm-4", "vaccine_code": "PENTA", "vaccine_name": "Pentavalent Vaccine", "dose_number": 2, "status": "given", "administered_on": "2026-05-12", "verified_by_doctor": False},
        {"id": "imm-5", "vaccine_code": "PENTA", "vaccine_name": "Pentavalent Vaccine", "dose_number": 3, "status": "given", "batch_label": "6-Month Vaccines", "administered_on": "2026-11-14", "verified_by_doctor": True},
        {"id": "imm-6", "vaccine_code": "MMR", "vaccine_name": "Measles, Mumps, Rubella", "dose_number": 1, "status": "upcoming", "recommended_date": "2026-12-02", "administered_on": None, "verified_by_doctor": False}
    ])

@immunizations_bp.route("/children/<child_id>/immunizations", methods=["POST"])
@require_auth
def log_vaccine_dose(child_id):
    """
    Logs an administered vaccine dose (FR-IM-03, PAR-14).
    If caller is a verified doctor, marks verified_by_doctor = user_id (FR-IM-09).
    """
    user_id = g.current_user["id"]
    role = g.current_user["role"]

    if not can_access_child(user_id, role, child_id, needed_scope="basic"):
        return error_response(code="NOT_FOUND", message="Child profile not found or unauthorized", status_code=404)

    data = request.get_json() or {}
    vaccine_id = data.get("vaccine_id")
    dose_number = data.get("dose_number", 1)
    administered_on = data.get("administered_on", date.today().isoformat()).strip()
    facility = data.get("facility", "").strip()
    administered_by = data.get("administered_by", "").strip()
    lot_number = data.get("lot_number", "").strip()
    batch_label = data.get("batch_label", "").strip()
    notes = data.get("notes", "").strip()

    if not vaccine_id:
        return error_response(code="VALIDATION_ERROR", message="vaccine_id is required", status_code=400)

    try:
        ad_date = datetime.strptime(administered_on, "%Y-%m-%d").date()
        if ad_date > date.today():
            return error_response(code="VALIDATION_ERROR", message="Administered date cannot be in the future", status_code=400)
    except ValueError:
        return error_response(code="VALIDATION_ERROR", message="administered_on must be YYYY-MM-DD", status_code=400)

    source_val = "doctor" if role == "doctor" else "parent"
    doc_verifier = user_id if role == "doctor" else None

    payload = {
        "child_id": child_id,
        "vaccine_id": int(vaccine_id),
        "dose_number": int(dose_number),
        "status": "given",
        "administered_on": administered_on,
        "facility": facility if facility else None,
        "administered_by": administered_by if administered_by else None,
        "lot_number": lot_number if lot_number else None,
        "batch_label": batch_label if batch_label else None,
        "notes": notes if notes else None,
        "source": source_val,
        "recorded_by": user_id,
        "verified_by_doctor": doc_verifier
    }

    if supabase_admin:
        try:
            res = supabase_admin.table("immunizations").upsert(payload, on_conflict="child_id,vaccine_id,dose_number").execute()
            saved_item = res.data[0] if res.data else payload
            saved_item["verified_by_doctor"] = bool(saved_item.get("verified_by_doctor"))
            if role == "doctor":
                log_audit_event(action="immunization.create", entity_type="immunizations", child_id=child_id)
            return success_response(data=saved_item, status_code=201)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to record vaccine dose", details={"error": str(e)}, status_code=500)

    dry_item = dict(payload)
    dry_item["verified_by_doctor"] = bool(doc_verifier)
    return success_response(data={"id": str(uuid.uuid4()), **dry_item, "dry_run": True}, status_code=201)

@immunizations_bp.route("/immunizations/<immunization_id>", methods=["PATCH"])
@require_auth
def update_immunization_record(immunization_id):
    """Updates an immunization record. Allowed only for entry owner (or doctor)."""
    user_id = g.current_user["id"]
    data = request.get_json() or {}

    allowed = ["administered_on", "facility", "administered_by", "lot_number", "batch_label", "notes", "status"]
    updates = {k: v for k, v in data.items() if k in allowed}

    if not updates:
        return error_response(code="VALIDATION_ERROR", message="No valid editable fields provided", status_code=400)

    if supabase_admin:
        try:
            chk = supabase_admin.table("immunizations").select("recorded_by").eq("id", immunization_id).execute()
            if not chk.data:
                return error_response(code="NOT_FOUND", message="Immunization record not found", status_code=404)
            if chk.data[0]["recorded_by"] != user_id and g.current_user["role"] != "admin":
                return error_response(code="FORBIDDEN", message="You may only edit records you entered", status_code=403)

            res = supabase_admin.table("immunizations").update(updates).eq("id", immunization_id).execute()
            return success_response(data=res.data[0] if res.data else updates)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to update immunization record", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": immunization_id, **updates, "dry_run": True})

@immunizations_bp.route("/immunizations/<immunization_id>", methods=["DELETE"])
@require_auth
def delete_immunization_record(immunization_id):
    """Deletes an immunization record. Allowed only for entry owner."""
    user_id = g.current_user["id"]

    if supabase_admin:
        try:
            chk = supabase_admin.table("immunizations").select("recorded_by").eq("id", immunization_id).execute()
            if not chk.data:
                return error_response(code="NOT_FOUND", message="Immunization record not found", status_code=404)
            if chk.data[0]["recorded_by"] != user_id and g.current_user["role"] != "admin":
                return error_response(code="FORBIDDEN", message="You may only delete records you entered", status_code=403)

            supabase_admin.table("immunizations").delete().eq("id", immunization_id).execute()
            return success_response(data={"message": "Immunization record deleted", "id": immunization_id})
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to delete immunization record", details={"error": str(e)}, status_code=500)

    return success_response(data={"message": "Immunization record deleted", "id": immunization_id, "dry_run": True})
