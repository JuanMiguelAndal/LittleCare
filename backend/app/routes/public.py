import uuid
from datetime import datetime, timezone
from flask import Blueprint, request
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
import logging

logger = logging.getLogger(__name__)

public_bp = Blueprint("public", __name__)

@public_bp.route("/health", methods=["GET"])
def health_check():
    """Liveness & readiness probe for Render and client uptime monitoring."""
    return success_response(
        data={"status": "healthy", "service": "LittleCare API", "version": "1.0.0"}
    )

@public_bp.route("/public/specialties", methods=["GET"])
def list_public_specialties():
    """
    Returns list of pediatric specialties for public dropdowns and search filters.
    (FR-PB-01, Specification §8.1)
    """
    if supabase_admin:
        try:
            res = supabase_admin.table("specialties").select("id, name, description").order("id").execute()
            return success_response(data=res.data)
        except Exception as e:
            logger.error(f"Error fetching specialties: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to load specialties", details={"error": str(e)}, status_code=500)

    # Standard fallback list matching seed data
    fallback_specialties = [
        {"id": 1, "name": "General Pediatrics", "description": "Comprehensive medical care for infants, children, and adolescents."},
        {"id": 2, "name": "Neonatology", "description": "Specialized care for newborns, premature infants, and high-risk deliveries."},
        {"id": 3, "name": "Pediatric Cardiology", "description": "Diagnosis and treatment of heart conditions in children."},
        {"id": 4, "name": "Developmental Pediatrics", "description": "Evaluation and support for child developmental milestones and learning."},
        {"id": 5, "name": "Pediatric Pulmonology", "description": "Management of respiratory diseases and chronic lung conditions."},
        {"id": 6, "name": "Pediatric Infectious Disease", "description": "Treatment of complex viral, bacterial, and pediatric infections."},
        {"id": 7, "name": "Pediatric Gastroenterology", "description": "Specialized digestive, hepatic, and pediatric nutritional care."},
        {"id": 8, "name": "Pediatric Endocrinology", "description": "Hormonal, growth disorders, and juvenile diabetes management."}
    ]
    return success_response(data=fallback_specialties)


@public_bp.route("/public/doctors", methods=["GET"])
def list_public_doctors():
    """
    Public directory of verified pediatricians.
    Only includes approved, publicly listed, active doctors.
    """
    try:
        page = max(1, int(request.args.get("page", 1)))
        page_size = min(100, max(1, int(request.args.get("page_size", 20))))
    except ValueError:
        return error_response(
            code="VALIDATION_ERROR",
            message="Invalid pagination parameters",
            status_code=400
        )

    specialty_id = request.args.get("specialty_id")
    search_q = request.args.get("q", "").strip().lower()

    if supabase_admin:
        try:
            offset = (page - 1) * page_size

            query = (
                supabase_admin.table("doctor_profiles")
                .select(
                    "user_id, specialty_id, primary_affiliation, "
                    "years_experience, consultation_modes, bio, "
                    "profiles!inner(first_name, last_name, avatar_path), "
                    "specialties(id, name)",
                    count="exact"
                )
                .eq("verification", "approved")
                .eq("is_publicly_listed", True)
                .eq("availability_status", "active")
            )

            if specialty_id and specialty_id.isdigit():
                query = query.eq("specialty_id", int(specialty_id))

            query = query.range(offset, offset + page_size - 1)
            res = query.execute()

            # Count actual completed consultations for doctors on this page.
            consultation_counts = {}

            doctor_ids = [
                item.get("user_id")
                for item in res.data
                if item.get("user_id")
            ]

            if doctor_ids:
                offset_count = 0
                batch_size = 1000

                while True:
                    completed_res = (
                        supabase_admin.table("appointments")
                        .select("doctor_id")
                        .in_("doctor_id", doctor_ids)
                        .eq("status", "completed")
                        .range(
                            offset_count,
                            offset_count + batch_size - 1
                        )
                        .execute()
                    )

                    completed_appointments = completed_res.data or []

                    for appointment in completed_appointments:
                        doctor_id = str(appointment.get("doctor_id"))

                        consultation_counts[doctor_id] = (
                            consultation_counts.get(doctor_id, 0) + 1
                        )

                    if len(completed_appointments) < batch_size:
                        break

                    offset_count += batch_size

            doctors = []

            for item in res.data:
                profile = item.get("profiles") or {}
                specialty = item.get("specialties") or {}

                name = (
                    f"Dr. {profile.get('first_name', '')} "
                    f"{profile.get('last_name', '')}"
                ).strip()

                affiliation = item.get("primary_affiliation") or ""

                if (
                    search_q
                    and search_q not in name.lower()
                    and search_q not in affiliation.lower()
                ):
                    continue

                doctor_id = str(item.get("user_id"))

                doctors.append({
                    "id": item.get("user_id"),
                    "name": name,
                    "specialty": specialty.get(
                        "name", "General Pediatrics"
                    ),
                    "specialty_id": item.get("specialty_id"),
                    "affiliation": item.get("primary_affiliation"),
                    "years_experience": item.get("years_experience"),
                    "consultation_modes": item.get(
                        "consultation_modes",
                        ["in_clinic", "video"]
                    ),
                    "avatar_path": profile.get("avatar_path"),
                    "bio": item.get("bio"),
                    "prc_verified": True,
                    "consultation_count": consultation_counts.get(
                        doctor_id, 0
                    )
                })

            total = (
                res.count
                if res.count is not None
                else len(doctors)
            )

            return success_response(
                data=doctors,
                meta={
                    "page": page,
                    "page_size": page_size,
                    "total": total
                }
            )

        except Exception as e:
            logger.exception(
                f"Error fetching public doctors from Supabase: {e}"
            )

    # Fallback sample directory for frontend testing.
    # No fabricated consultation counts are included.
    sample_doctors = [
        {
            "id": "11111111-1111-1111-1111-111111111111",
            "name": "Dr. Maria Elena Santos",
            "specialty": "General Pediatrics",
            "specialty_id": 1,
            "affiliation": "St. Luke's Medical Center - BGC",
            "years_experience": 12,
            "consultation_modes": ["in_clinic", "video"],
            "avatar_path": None,
            "bio": "Experienced pediatrician dedicated to newborn care and early childhood developmental tracking.",
            "prc_verified": True
        },
        {
            "id": "22222222-2222-2222-2222-222222222222",
            "name": "Dr. Angelica Joy Cruz",
            "specialty": "Neonatology",
            "specialty_id": 2,
            "affiliation": "Philippine General Hospital",
            "years_experience": 9,
            "consultation_modes": ["in_clinic", "video", "chat"],
            "avatar_path": None,
            "bio": "Neonatal specialist focused on pre-term infants and low birth weight growth monitoring.",
            "prc_verified": True
        },
        {
            "id": "33333333-3333-3333-3333-333333333333",
            "name": "Dr. Juan Miguel Mercado",
            "specialty": "Pediatric Cardiology",
            "specialty_id": 3,
            "affiliation": "The Medical City",
            "years_experience": 15,
            "consultation_modes": ["in_clinic", "video"],
            "avatar_path": None,
            "bio": "Pediatric cardiologist handling pediatric murmurs and congenital heart monitoring.",
            "prc_verified": True
        }
    ]

    filtered = sample_doctors

    if specialty_id and specialty_id.isdigit():
        filtered = [
            doctor for doctor in filtered
            if doctor["specialty_id"] == int(specialty_id)
        ]

    if search_q:
        filtered = [
            doctor for doctor in filtered
            if search_q in doctor["name"].lower()
            or search_q in doctor["affiliation"].lower()
        ]

    return success_response(
        data=filtered,
        meta={
            "page": 1,
            "page_size": page_size,
            "total": len(filtered)
        }
    )


@public_bp.route("/public/contact", methods=["POST"])
def submit_contact_message():
    """
    Submits a support contact message (PUB-05, FR-PB-01, Specification §8.1).
    Body: full_name, email, subject, message
    Saves to contact_messages table with status 'new'.
    """
    data = request.get_json() or {}

    full_name = data.get("full_name", "").strip()
    email = data.get("email", "").strip().lower()
    subject = data.get("subject", "").strip()
    message = data.get("message", "").strip()

    if not full_name:
        return error_response(code="VALIDATION_ERROR", message="Full name is required", status_code=400)
    if not email or "@" not in email:
        return error_response(code="VALIDATION_ERROR", message="A valid email address is required", status_code=400)
    if not subject:
        return error_response(code="VALIDATION_ERROR", message="Subject is required", status_code=400)
    if not message:
        return error_response(code="VALIDATION_ERROR", message="Message body is required", status_code=400)

    if supabase_admin:
        try:
            res = supabase_admin.table("contact_messages").insert({
                "full_name": full_name,
                "email": email,
                "subject": subject,
                "message": message,
                "status": "new"
            }).execute()
            inserted_id = res.data[0]["id"] if res.data else str(uuid.uuid4())
            return success_response(data={
                "id": inserted_id,
                "status": "received",
                "message": "Thank you for contacting LittleCare. Our support team will get back to you shortly."
            }, status_code=201)
        except Exception as e:
            logger.error(f"Error saving contact message: {e}")
            return error_response(code="INTERNAL_ERROR", message="Failed to save contact message", details={"error": str(e)}, status_code=500)
    else:
        return success_response(data={
            "id": str(uuid.uuid4()),
            "status": "received",
            "dry_run": True,
            "message": "Thank you for contacting LittleCare. Our support team will get back to you shortly."
        }, status_code=201)

@public_bp.route("/public/legal/<doc_type>", methods=["GET"])
def get_legal_document(doc_type):
    """
    Retrieves public legal texts and policies (PUB-06, PUB-07, NFR-PR-01).
    Supported types: 'privacy', 'terms', 'dpa'
    """
    doc_type_clean = doc_type.strip().lower()

    if doc_type_clean == "privacy":
        return success_response(data={
            "document": "privacy_policy",
            "version": "1.0",
            "effective_date": "2026-11-23",
            "title": "LittleCare Privacy Policy & Data Privacy Act of 2012 Notice",
            "summary": "LittleCare adheres strictly to the Philippine Data Privacy Act of 2012 (RA 10173). Child health data is classified as sensitive personal information and is protected with end-to-end access authorization and immutable audit logging.",
            "sections": [
                {"heading": "Consent & Guardianship", "body": "Health information of minors is collected and processed solely with the explicit consent of the verified parent or legal guardian."},
                {"heading": "Doctor Access Control", "body": "Healthcare professionals may access a child's records only with an active access grant established through an approved consultation."},
                {"heading": "Your Rights", "body": "Parents retain full rights to view access logs, revoke doctor permissions, download portable health summaries, or request record erasure."}
            ]
        })

    elif doc_type_clean == "terms":
        return success_response(data={
            "document": "terms_of_service",
            "version": "1.0",
            "effective_date": "2026-11-23",
            "title": "LittleCare Terms of Service",
            "summary": "Terms governing the use of LittleCare pediatric platform for parents and verified medical practitioners.",
            "sections": [
                {"heading": "Platform Scope", "body": "LittleCare connects licensed pediatricians with parents for clinical consultations and health tracking."},
                {"heading": "Medical Practitioner Verification", "body": "All doctors must hold an active Philippine Professional Regulation Commission (PRC) medical license verified by platform administrators prior to practicing."},
                {"heading": "Emergency Medical Services", "body": "LittleCare does not replace emergency medical interventions. In critical or life-threatening situations, parents must immediately seek emergency hospital care."}
            ]
        })

    elif doc_type_clean == "dpa":
        return success_response(data={
            "document": "data_privacy_act_compliance",
            "version": "1.0",
            "compliance_officer": "dpo@littlecare.ph",
            "law": "Republic Act No. 10173 (Data Privacy Act of 2012)",
            "jurisdiction": "Republic of the Philippines"
        })

    return error_response(code="NOT_FOUND", message=f"Legal document '{doc_type}' not found. Valid types: 'privacy', 'terms', 'dpa'.", status_code=404)
