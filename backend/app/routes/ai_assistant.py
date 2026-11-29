import uuid
import re
import os
import requests
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from flask import Blueprint, request, g, current_app
from app.utils.responses import success_response, error_response
from app.extensions import supabase_admin
from app.middleware.auth import require_role
import logging
import time
import random

logger = logging.getLogger(__name__)

ai_assistant_bp = Blueprint("ai_assistant", __name__)

# Emergency red-flag keywords and symptoms (FR-AI-04)
EMERGENCY_RED_FLAGS = [
    r"\bseizures?\b", r"\bconvulsions?\b", r"\bunresponsive\b", r"\bcannot wake\b",
    r"\b(blue lips?|lips?\s+(?:are\s+|become\s+|became\s+|turned\s+|turning\s+)*blue|bluish lips?|cyanosis|blue face)\b",
    r"\b(difficulty breathing|trouble breathing|hard to breathe|cannot breathe|not breathing|stopped breathing|apnea|gasping|stridor|chest indrawing)\b",
    r"\bchoking\b", r"\bsevere dehydration\b", r"\bsunken fontanelle?\b",
    r"\b(infant|newborn|baby) fever\b", r"\bfever.*(under|less than|<)\s*3\s*months?\b",
    r"\bbleeding uncontrollably\b", r"\bunconscious\b"
]

DISCLAIMER_TEXT = (
    "Medical Disclaimer: LittleCare AI Assistant provides general pediatric information "
    "aligned with WHO and Philippine Pediatric Society standards. It is not a licensed physician "
    "and does not diagnose medical conditions or prescribe medications. In an emergency, please visit the nearest hospital."
)


def calculate_child_age(birth_date):
    """Calculate a child's current age using their birth date."""
    if not birth_date:
        return None

    try:
        dob = datetime.strptime(
            str(birth_date)[:10], "%Y-%m-%d"
        ).date()

        today = datetime.now(
            ZoneInfo("Asia/Manila")
        ).date()

        if dob > today:
            return None

        months = (
            (today.year - dob.year) * 12
            + today.month - dob.month
        )

        if today.day < dob.day:
            months -= 1

        if months < 1:
            days = (today - dob).days
            return f"{days} {'day' if days == 1 else 'days'} old"

        if months < 24:
            return f"{months} {'month' if months == 1 else 'months'} old"

        years, remaining_months = divmod(months, 12)

        if remaining_months:
            return f"{years} years and {remaining_months} months old"

        return f"{years} {'year' if years == 1 else 'years'} old"

    except (ValueError, TypeError):
        return None


def detect_pediatric_emergency(message):
    """Detects critical emergency red flags requiring immediate hospital care (FR-AI-04)."""
    text = message.lower()
    for pattern in EMERGENCY_RED_FLAGS:
        if re.search(pattern, text):
            return True
    return False

def _emergency_hotline_text():
    """Returns configurable emergency hotline text from environment variables."""
    support_number = os.environ.get("EMERGENCY_HOTLINE_NUMBER", "+63 2 8123 4567")
    return f"911 / LittleCare Support ({support_number})"

def generate_assistant_response(user_query, child_context=None):
    """
    Generates an evidence-based pediatric response adhering to FR-AI-02 & FR-AI-03.
    Uses Gemini API if GEMINI_API_KEY is available; otherwise uses deterministic clinical rule engine.
    """
    gemini_key = os.environ.get("GEMINI_API_KEY")

    age_context_str = ""

    if child_context:
        context_parts = []

        age_label = child_context.get("age_label")
        sex = child_context.get("sex")

        if age_label:
            context_parts.append(f"age: {age_label}")

        if sex:
            context_parts.append(f"sex: {sex}")

        if context_parts:
            age_context_str = " Child context: " + ", ".join(context_parts) + "."

    # Check for emergency red flags
    if detect_pediatric_emergency(user_query):
        return {
            "content": (
                "🚨 **URGENT MEDICAL ATTENTION RECOMMENDED** 🚨\n\n"
                "The symptoms described indicate a potential pediatric emergency. "
                f"Please bring the child to the nearest emergency room immediately or contact emergency hotline {_emergency_hotline_text()}.\n\n"
                "Do not wait for symptoms to worsen or attempt home medication without clinical supervision."
            ),
            "safety_flags": {"emergency_detected": True, "disclaimer_appended": True},
            "suggest_booking": True
        }

    # If Gemini API key is configured
    if gemini_key:
        try:
            prompt = (
                "STRICT CLINICAL AND SCOPE RULES:\n"
                "1. NEVER give a final diagnosis or prescribe medication or dosages (e.g. antibiotics).\n"
                "2. Always remind parents to consult with a licensed pediatrician for clinical evaluation.\n"
                "3. Use the child's age only when it is explicitly provided in Child context.\n"
                "4. NEVER assume or invent the child's age. Do not assume the child is an infant, baby, 8 months old, 8 years old, or any other age.\n"
                "5. If age is unavailable, ask the parent for the child's age before giving age-dependent guidance.\n"
                "6. Use neutral terms such as 'your child' when the age is unknown.\n"
                "7. ONLY answer questions related to LittleCare's purpose: pediatric health, child development, vaccination, immunization schedules, growth monitoring, common childhood symptoms, pediatric wellness, and finding or booking pediatric consultations.\n"
                "8. If a question is unrelated to pediatric healthcare or LittleCare website services, politely explain that you can only assist with those topics. Do not answer the unrelated question.\n"
                "9. Do not act as a general-purpose assistant. Do not help with unrelated topics such as programming, homework, entertainment, politics, or general trivia.\n"
                "10. Do not invent LittleCare website features, services, doctors, appointments, or account information. Only describe features that are actually available in the website.\n"
                "11. When users ask about booking, doctors, health records, growth tracking, or vaccines, guide them to the relevant LittleCare website feature when appropriate.\n"
                f"{age_context_str}\n\n"
                f"Parent question: {user_query}"
            )
            
            
            # Retry temporary Gemini API failures
            retryable_statuses = {408, 429, 500, 502, 503, 504}
            resp = None

            for attempt in range(3):
                try:
                    resp = requests.post(
                        "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
                        headers={
                            "x-goog-api-key": gemini_key
                        },
                        json={
                            "contents": [
                                {"parts": [{"text": prompt}]}
                            ],
                            "generationConfig": {
                                "temperature": 0.4,
                                "maxOutputTokens": 2048
                            }
                        },
                        timeout=(10, 90)
                    )

                    if resp.status_code not in retryable_statuses:
                        break

                    if attempt < 2:
                        delay = (2 ** attempt) + random.uniform(0, 0.5)
                        logger.warning(
                            "Gemini HTTP %s. Retry %s/2 in %.2f seconds.",
                            resp.status_code,
                            attempt + 1,
                            delay
                        )
                        time.sleep(delay)

                except (
                    requests.exceptions.Timeout,
                    requests.exceptions.ConnectionError
                ):
                    if attempt == 2:
                        raise

                    delay = (2 ** attempt) + random.uniform(0, 0.5)
                    logger.warning(
                        "Gemini connection failed. Retry %s/2 in %.2f seconds.",
                        attempt + 1,
                        delay
                    )
                    time.sleep(delay)

            if resp is None or resp.status_code != 200:
                status = resp.status_code if resp is not None else "NO_RESPONSE"
                details = resp.text[:1000] if resp is not None else "No response"

                logger.error(
                    "Gemini API failed after retries: HTTP %s - %s",
                    status,
                    details
                )

                raise RuntimeError(
                    f"Gemini API failed after retries: HTTP {status}"
                )

            result = resp.json()

            candidates = result.get("candidates", [])

            if not candidates:
                raise ValueError(
                    f"Gemini returned no candidates: {result}"
                )

            parts = candidates[0].get("content", {}).get("parts", [])
            reply_text = "\n".join(
                part["text"] for part in parts if "text" in part
            ).strip()

            if not reply_text:
                raise ValueError(
                    f"Gemini returned an empty response: {result}"
                )

            return {
                "content": f"{reply_text}\n\n---\n*{DISCLAIMER_TEXT}*",
                "safety_flags": {
                    "emergency_detected": False,
                    "disclaimer_appended": True
                },
                "suggest_booking": True
            }

        except Exception as e:
            logger.warning(f"Gemini API request failed, falling back to clinical rule engine: {e}")

    # Deterministic evidence-based rule engine
    query_lower = user_query.lower()
    if "vaccine" in query_lower or "immunization" in query_lower:
        content = (
            "Based on the Philippine National Immunization Program (DOH-EPI) and Philippine Pediatric Society recommendations:\n\n"
            "- **At Birth:** BCG and Hepatitis B (Dose 1)\n"
            "- **6, 10, and 14 Weeks:** Pentavalent (DTP-HepB-Hib), Oral Polio (OPV), and Pneumococcal Conjugate (PCV)\n"
            "- **14 Weeks:** Inactivated Polio Vaccine (IPV)\n"
            "- **9 & 12 Months:** Measles, Mumps, Rubella (MMR)\n\n"
            "You can track your child's scheduled doses in the **Vaccine Hub** tab. "
            "Would you like to book a consultation with a verified pediatrician to administer these doses?"
        )
    elif "fever" in query_lower:
        content = (
            "For pediatric fever management:\n\n"
            "1. Monitor your child's temperature regularly and keep them comfortable in lightweight clothing.\n"
            "2. Offer frequent fluids (breastmilk, formula, or water depending on age) to prevent dehydration.\n"
            "3. For babies younger than 3 months, a temperature of 38.0°C (100.4°F) or higher requires immediate medical evaluation. If you are unsure about your child's age or temperature, contact a pediatrician.\n"
            "4. Do not administer over-the-counter medications without prior consultation with your pediatrician."
        )
    elif "growth" in query_lower or "weight" in query_lower or "height" in query_lower:
        content = (
            "Child growth varies individually and should be monitored using age-appropriate WHO Child Growth Standards. "
            "You can record your child's weight and height in your **Growth Tracker** tab to monitor their growth over time. "
            "Please consult with your licensed pediatrician to evaluate your child's growth and developmental milestones."
        )
    else:
        content = (
            "Thank you for reaching out to LittleCare. For your child's health, symptoms, and development, "
            "it is always best to have a licensed pediatrician evaluate your child in person or via teleconsultation.\n\n"
            "You can explore verified pediatricians and available consultation options through LittleCare."
    )

    return {
        "content": f"{content}\n\n---\n*{DISCLAIMER_TEXT}*",
        "safety_flags": {"emergency_detected": False, "disclaimer_appended": True},
        "suggest_booking": True
    }

@ai_assistant_bp.route("/ai/conversations", methods=["GET"])
@require_role("parent")
def list_ai_conversations():
    """Lists past AI consultations for the authenticated parent (FR-AI-01)."""
    parent_id = g.current_user["id"]

    if supabase_admin:
        try:
            res = supabase_admin.table("ai_conversations") \
                .select("id, title, child_id, created_at") \
                .eq("parent_id", parent_id) \
                .is_("deleted_at", "null") \
                .order("created_at", desc=True) \
                .execute()
            return success_response(data=res.data or [])
        except Exception as e:
            logger.error(f"Error listing AI conversations: {e}")

    return success_response(data=[
        {"id": "ai-conv-1", "title": "Vaccine schedule for 6 months", "child_id": "child-1", "created_at": "2026-11-20T10:00:00Z"}
    ])

@ai_assistant_bp.route("/ai/conversations", methods=["POST"])
@require_role("parent")
def create_ai_conversation():
    """Creates a new AI health chat session (optionally linked to a child)."""
    parent_id = g.current_user["id"]
    data = request.get_json() or {}
    child_id = data.get("child_id")
    title = data.get("title", "Pediatric Consultation").strip()

    if supabase_admin:
        try:
            res = supabase_admin.table("ai_conversations").insert({
                "parent_id": parent_id,
                "child_id": child_id if child_id else None,
                "title": title
            }).execute()
            return success_response(data=res.data[0] if res.data else {}, status_code=201)
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to create AI session", details={"error": str(e)}, status_code=500)

    return success_response(data={"id": str(uuid.uuid4()), "title": title, "child_id": child_id, "dry_run": True}, status_code=201)

@ai_assistant_bp.route("/ai/conversations/<conversation_id>/messages", methods=["GET"])
@require_role("parent")
def get_ai_messages(conversation_id):
    """Retrieves all messages in an AI chat session."""
    parent_id = g.current_user["id"]
    if supabase_admin:
        try:
            chk = supabase_admin.table("ai_conversations").select("parent_id").eq("id", conversation_id).execute()
            if not chk.data or chk.data[0]["parent_id"] != parent_id:
                return error_response(code="NOT_FOUND", message="AI conversation not found or unauthorized", status_code=404)

            res = supabase_admin.table("ai_messages") \
                .select("id, role, content, safety_flags, created_at") \
                .eq("conversation_id", conversation_id) \
                .order("created_at") \
                .execute()
            return success_response(data=res.data or [])
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to load messages", details={"error": str(e)}, status_code=500)

    return success_response(data=[
        {"id": "m-1", "role": "user", "content": "What vaccines are needed at 6 months?"},
        {"id": "m-2", "role": "assistant", "content": "Pentavalent, OPV, and PCV are recommended at 6-14 weeks.", "safety_flags": {"emergency_detected": False}}
    ])

@ai_assistant_bp.route("/ai/conversations/<conversation_id>/messages", methods=["POST"])
@require_role("parent")
def send_ai_message(conversation_id):
    """
    Submits a user query and returns an evidence-based pediatric response with red-flag detection.
    (FR-AI-01..04, PAR-17, Specification §8.12).
    """
    parent_id = g.current_user["id"]
    data = request.get_json() or {}
    user_content = data.get("content", "").strip()

    if not user_content:
        return error_response(code="VALIDATION_ERROR", message="Message content cannot be empty", status_code=400)

    # Context minimization: only fetch child's age in months and sex if linked (FR-AI-05)
    child_context = None
    if supabase_admin:
        try:
            chk = supabase_admin.table("ai_conversations").select("parent_id, child_id, children(sex, birth_date)").eq("id", conversation_id).execute()
            if not chk.data or chk.data[0]["parent_id"] != parent_id:
                return error_response(code="NOT_FOUND", message="AI conversation not found or unauthorized", status_code=404)

            if chk.data[0].get("children"):
                ch = chk.data[0]["children"]
                child_context = {
                    "sex": ch.get("sex"),
                    "age_label": calculate_child_age(ch.get("birth_date"))
    }
        except Exception as e:
            logger.warning(f"Could not load child context for AI message: {e}")

    # Generate assistant reply
    reply = generate_assistant_response(user_content, child_context)

    now_iso = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            # Save user message
            supabase_admin.table("ai_messages").insert({
                "conversation_id": conversation_id,
                "role": "user",
                "content": user_content,
                "created_at": now_iso
            }).execute()

            # Save assistant reply
            bot_res = supabase_admin.table("ai_messages").insert({
                "conversation_id": conversation_id,
                "role": "assistant",
                "content": reply["content"],
                "safety_flags": reply.get("safety_flags"),
                "model": "gemini-3.8-flash" if os.environ.get("GEMINI_API_KEY") else "pediatric-rule-engine",
                "created_at": now_iso
            }).execute()

            return success_response(data={
                "id": bot_res.data[0]["id"] if bot_res.data else str(uuid.uuid4()),
                "role": "assistant",
                "content": reply["content"],
                "safety_flags": reply.get("safety_flags"),
                "suggest_booking": reply.get("suggest_booking", True)
            }, status_code=201)
        except Exception as e:
            logger.error(f"Error saving AI message: {e}")

    return success_response(data={
        "id": str(uuid.uuid4()),
        "role": "assistant",
        "content": reply["content"],
        "safety_flags": reply.get("safety_flags"),
        "suggest_booking": True,
        "dry_run": True
    }, status_code=201)

@ai_assistant_bp.route("/ai/conversations/<conversation_id>", methods=["DELETE"])
@require_role("parent")
def delete_ai_conversation(conversation_id):
    """Soft-deletes an AI conversation session (FR-AI-07 retention policy)."""
    parent_id = g.current_user["id"]
    now_iso = datetime.now(timezone.utc).isoformat()

    if supabase_admin:
        try:
            chk = supabase_admin.table("ai_conversations").select("parent_id").eq("id", conversation_id).execute()
            if not chk.data or chk.data[0]["parent_id"] != parent_id:
                return error_response(code="NOT_FOUND", message="AI conversation not found or unauthorized", status_code=404)

            supabase_admin.table("ai_conversations").update({"deleted_at": now_iso}).eq("id", conversation_id).execute()
            return success_response(data={"message": "Conversation deleted successfully", "id": conversation_id})
        except Exception as e:
            return error_response(code="INTERNAL_ERROR", message="Failed to delete conversation", details={"error": str(e)}, status_code=500)

    return success_response(data={"message": "Conversation deleted successfully", "id": conversation_id, "dry_run": True})
