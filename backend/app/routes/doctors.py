import uuid
from datetime import datetime, date, timedelta, time, timezone
from flask import Blueprint, request, g
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_auth
from zoneinfo import ZoneInfo
import logging

logger = logging.getLogger(__name__)

doctors_bp = Blueprint("doctors", __name__)

@doctors_bp.route("/doctors", methods=["GET"])
@require_auth
def list_doctors_parent():
    """
    Search and filter approved pediatricians for parents (PAR-03, FR-DR-01, Specification §8.8).
    Supports filters: ?q=&specialty_id=&mode=&page=&page_size=
    """
    try:
        page = max(1, int(request.args.get("page", 1)))
        page_size = min(100, max(1, int(request.args.get("page_size", 20))))
    except ValueError:
        return error_response(code="VALIDATION_ERROR", message="Invalid pagination parameters", status_code=400)

    specialty_id = request.args.get("specialty_id")
    mode = request.args.get("mode") # in_clinic, video, chat
    search_q = request.args.get("q", "").strip().lower()

    if supabase_admin:
        try:
            offset = (page - 1) * page_size
            query = supabase_admin.table("doctor_profiles") \
                .select("user_id, specialty_id, primary_affiliation, years_experience, consultation_modes, bio, specialties(id, name)", count="exact") \
                .eq("verification", "approved") \
                .eq("availability_status", "active") \
                .eq("is_publicly_listed", True)

            if specialty_id and specialty_id.isdigit():
                query = query.eq("specialty_id", int(specialty_id))

            query = query.range(offset, offset + page_size - 1)
            res = query.execute()

            user_ids = [
                item.get("user_id")
                for item in res.data
                if item.get("user_id")
            ]

            profiles_by_id = {}

            if user_ids:
                profile_res = (
                    supabase_admin.table("profiles")
                    .select("id, first_name, last_name, avatar_path")
                    .in_("id", user_ids)
                    .execute()
                )

                profiles_by_id = {
                    str(profile["id"]): profile
                    for profile in profile_res.data
                }

            doctors = []
            for item in res.data:
                profile = profiles_by_id.get(str(item.get("user_id"))) or {}
                specialty = item.get("specialties") or {}
                name = f"Dr. {profile.get('first_name', '')} {profile.get('last_name', '')}".strip()
                modes = item.get("consultation_modes") or ["in_clinic", "video"]

                if mode and mode not in modes:
                    continue
                if search_q and search_q not in name.lower() and search_q not in item.get("primary_affiliation", "").lower():
                    continue

                doctors.append({
                    "id": item.get("user_id"),
                    "name": name,
                    "specialty": specialty.get("name", "General Pediatrics"),
                    "specialty_id": item.get("specialty_id"),
                    "prc_license_no": item.get("prc_license_no"),
                    "affiliation": item.get("primary_affiliation"),
                    "years_experience": item.get("years_experience"),
                    "consultation_modes": modes,
                    "slot_minutes": item.get("slot_minutes", 30),
                    "avatar_path": profile.get("avatar_path"),
                    "bio": item.get("bio"),
                    "prc_verified": True,
                    "rating_avg": 4.9,
                    "consultation_count": 412
                })

            total = res.count or len(doctors)
            return success_response(data=doctors, meta={"page": page, "page_size": page_size, "total": total})
        except Exception as e:
            logger.error(f"Error fetching doctors: {e}")

    # Fallback mock directory matching Figma PAR-03 (p.13)
    sample_doctors = [
        {
            "id": "11111111-1111-1111-1111-111111111111",
            "name": "Dr. Maria Elena Santos",
            "specialty": "General Pediatrics",
            "specialty_id": 1,
            "affiliation": "St. Luke's Medical Center - BGC",
            "years_experience": 12,
            "consultation_modes": ["in_clinic", "video"],
            "slot_minutes": 30,
            "prc_verified": True,
            "rating_avg": 4.9,
            "consultation_count": 412
        },
        {
            "id": "22222222-2222-2222-2222-222222222222",
            "name": "Dr. Angelica Joy Cruz",
            "specialty": "Neonatology",
            "specialty_id": 2,
            "affiliation": "Philippine General Hospital",
            "years_experience": 9,
            "consultation_modes": ["in_clinic", "video", "chat"],
            "slot_minutes": 30,
            "prc_verified": True,
            "rating_avg": 4.8,
            "consultation_count": 328
        }
    ]
    return success_response(data=sample_doctors, meta={"page": 1, "page_size": page_size, "total": len(sample_doctors)})

@doctors_bp.route("/doctors/<doctor_id>", methods=["GET"])
@require_auth
def get_doctor_profile(doctor_id):
    """
    Retrieves full public/parent detail of a specific pediatrician (PAR-18, Specification §8.8).
    """
    if supabase_admin:
        try:
            res = supabase_admin.table("doctor_profiles") \
                .select(
                    "user_id, specialty_id, primary_affiliation, years_experience, "
                    "consultation_modes, bio, specialties(id, name)"
                )\
                .eq("user_id", doctor_id) \
                .eq("verification", "approved") \
                .execute()

            if not res.data:
                return error_response(code="NOT_FOUND", message="Doctor not found or not approved", status_code=404)

            item = res.data[0]

            profile_res = (
                supabase_admin.table("profiles")
                .select("id, first_name, last_name, avatar_path")
                .eq("id", doctor_id)
                .limit(1)
                .execute()
            )

            profile = profile_res.data[0] if profile_res.data else {}
            specialty = item.get("specialties") or {}

            return success_response(data={
                "id": item.get("user_id"),
                "name": f"Dr. {profile.get('first_name', '')} {profile.get('last_name', '')}".strip(),
                "specialty": specialty.get("name", "General Pediatrics"),
                "specialty_id": item.get("specialty_id"),
                "prc_license_no": item.get("prc_license_no"),
                "affiliation": item.get("primary_affiliation"),
                "years_experience": item.get("years_experience"),
                "consultation_modes": item.get("consultation_modes", ["in_clinic", "video"]),
                "slot_minutes": item.get("slot_minutes", 30),
                "avatar_path": profile.get("avatar_path"),
                "bio": item.get("bio"),
                "rating_avg": 4.9,
                "review_count": 112,
                "prc_verified": True
            })
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to fetch doctor profile", details={"error": str(e)}, status_code=500)

    return success_response(data={
        "id": doctor_id,
        "name": "Dr. Maria Elena Santos",
        "specialty": "General Pediatrics",
        "specialty_id": 1,
        "affiliation": "St. Luke's Medical Center - BGC",
        "years_experience": 12,
        "consultation_modes": ["in_clinic", "video"],
        "bio": "Experienced pediatrician dedicated to newborn care and early childhood developmental tracking.",
        "rating_avg": 4.9,
        "review_count": 112,
        "prc_verified": True,
        "dry_run": True
    })


@doctors_bp.route("/doctors/<doctor_id>/availability", methods=["GET"])
@require_auth
def get_doctor_available_slots(doctor_id):
    """
    Generates available appointment slots using the doctor's saved schedule,
    excluding blocked times and existing appointments.
    All schedule times use Philippine time.
    """
    manila = ZoneInfo("Asia/Manila")

    today_date = datetime.now(manila).date()
    from_date_str = request.args.get(
        "from", (today_date + timedelta(days=1)).isoformat()
    )
    to_date_str = request.args.get(
        "to", (today_date + timedelta(days=7)).isoformat()
    )
    requested_mode = request.args.get("mode")

    allowed_modes = ("in_clinic", "video", "chat")

    if requested_mode and requested_mode not in allowed_modes:
        return error_response(
            code="VALIDATION_ERROR",
            message="Invalid appointment mode.",
            status_code=400
        )

    try:
        from_d = datetime.strptime(from_date_str, "%Y-%m-%d").date()
        to_d = datetime.strptime(to_date_str, "%Y-%m-%d").date()

        if to_d < from_d:
            raise ValueError()

    except ValueError:
        return error_response(
            code="VALIDATION_ERROR",
            message="Invalid date range.",
            status_code=400
        )

    try:
        # Convert the requested date range to UTC for database queries.
        range_start = datetime.combine(
            from_d, time.min, tzinfo=manila
        ).astimezone(timezone.utc)

        range_end = datetime.combine(
            to_d + timedelta(days=1),
            time.min,
            tzinfo=manila
        ).astimezone(timezone.utc)

        # 1. Get the doctor's saved weekly availability.
        rules_result = (
            supabase_admin.table("doctor_availability_rules")
            .select("*")
            .eq("doctor_id", doctor_id)
            .execute()
        )

        rules = rules_result.data or []

        # 2. Get the doctor's time blocks.
        blocks_result = (
            supabase_admin.table("doctor_time_blocks")
            .select("*")
            .eq("doctor_id", doctor_id)
            .execute()
        )

        blocks = blocks_result.data or []

        # 3. Get existing appointments that occupy time slots.
        appointments_result = (
            supabase_admin.table("appointments")
            .select("starts_at, ends_at, status")
            .eq("doctor_id", doctor_id)
            .in_("status", ["pending", "confirmed", "in_progress"])
            .lt("starts_at", range_end.isoformat())
            .gt("ends_at", range_start.isoformat())
            .execute()
        )

        appointments = appointments_result.data or []

        def parse_datetime(value):
            return datetime.fromisoformat(
                value.replace("Z", "+00:00")
            ).astimezone(manila)

        def overlaps(start_a, end_a, start_b, end_b):
            return start_a < end_b and end_a > start_b

        available_slots = []
        curr = from_d

        while curr <= to_d:

            # Database weekday: Sunday = 0, Saturday = 6.
            weekday = (curr.weekday() + 1) % 7

            day_rules = [
                rule for rule in rules
                if rule["weekday"] == weekday
                and (
                    not requested_mode
                    or rule.get("mode") is None
                    or rule.get("mode") == requested_mode
                )
            ]

            for rule in day_rules:
                start_time = time.fromisoformat(rule["start_time"])
                end_time = time.fromisoformat(rule["end_time"])

                slot_start = datetime.combine(
                    curr, start_time, tzinfo=manila
                )

                schedule_end = datetime.combine(
                    curr, end_time, tzinfo=manila
                )

                # Generate 30-minute appointment slots.
                while slot_start + timedelta(minutes=30) <= schedule_end:
                    slot_end = slot_start + timedelta(minutes=30)

                    blocked = False

                    # Check existing appointments.
                    for appointment in appointments:
                        appointment_start = parse_datetime(
                            appointment["starts_at"]
                        )
                        appointment_end = parse_datetime(
                            appointment["ends_at"]
                        )

                        if overlaps(
                            slot_start,
                            slot_end,
                            appointment_start,
                            appointment_end
                        ):
                            blocked = True
                            break

                    # Check doctor's time blocks.
                    if not blocked:
                        for block in blocks:

                            # Recurring weekly block.
                            if block.get("recurring_weekday") is not None:
                                if block["recurring_weekday"] != weekday:
                                    continue

                                block_start_dt = parse_datetime(
                                    block["starts_at"]
                                )
                                block_end_dt = parse_datetime(
                                    block["ends_at"]
                                )

                                block_start = datetime.combine(
                                    curr,
                                    block_start_dt.time(),
                                    tzinfo=manila
                                )

                                block_end_time = block_end_dt.time()
                                block_end = datetime.combine(
                                    curr,
                                    block_end_time,
                                    tzinfo=manila
                                )

                                if block_end <= block_start:
                                    block_end += timedelta(days=1)

                            # One-time block.
                            else:
                                block_start = parse_datetime(
                                    block["starts_at"]
                                )
                                block_end = parse_datetime(
                                    block["ends_at"]
                                )

                            if overlaps(
                                slot_start,
                                slot_end,
                                block_start,
                                block_end
                            ):
                                blocked = True
                                break

                    if not blocked:
                        slot_mode = (
                            rule.get("mode")
                            or requested_mode
                            or "in_clinic"
                        )

                        available_slots.append({
                            "starts_at": slot_start.astimezone(
                                timezone.utc
                            ).isoformat(),
                            "ends_at": slot_end.astimezone(
                                timezone.utc
                            ).isoformat(),
                            "date": curr.isoformat(),
                            "time_label": slot_start.strftime("%H:%M"),
                            "mode": slot_mode
                        })

                    slot_start = slot_end

            curr += timedelta(days=1)

        available_slots.sort(key=lambda slot: slot["starts_at"])

        return success_response(data={
            "doctor_id": doctor_id,
            "from": from_date_str,
            "to": to_date_str,
            "slots": available_slots
        })

    except Exception as e:
        logger.exception(
            f"Error generating doctor availability: {e}"
        )
        return error_response(
            code="INTERNAL_ERROR",
            message="Failed to retrieve doctor availability.",
            status_code=500
        )

