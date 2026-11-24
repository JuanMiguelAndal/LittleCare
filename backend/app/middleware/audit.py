from flask import request, g
from app.extensions import supabase_admin
import logging

logger = logging.getLogger(__name__)

def log_audit_event(action, entity_type=None, entity_id=None, child_id=None, metadata=None):
    """
    Records an immutable audit event to audit_logs.
    Mandatory for compliance with Philippine Data Privacy Act (RA 10173) §5.9 & §5.14
    whenever doctors or admins access or modify child health data.
    """
    if not supabase_admin:
        logger.debug(f"[AUDIT LOG (dry run)]: action={action}, entity={entity_type}:{entity_id}, child={child_id}")
        return

    try:
        actor_id = g.current_user.get("id") if hasattr(g, "current_user") else None
        actor_role = g.current_user.get("role") if hasattr(g, "current_user") else None
        ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr)
        user_agent = request.headers.get("User-Agent", "")

        supabase_admin.table("audit_logs").insert({
            "actor_id": actor_id,
            "actor_role": actor_role,
            "action": action,
            "entity_type": entity_type,
            "entity_id": str(entity_id) if entity_id else None,
            "child_id": str(child_id) if child_id else None,
            "ip": ip_addr,
            "user_agent": user_agent,
            "metadata": metadata or {}
        }).execute()
    except Exception as e:
        logger.error(f"Failed to record audit log: {e}")
