from supabase import create_client, Client
from app.config import Config
import logging

logger = logging.getLogger(__name__)

supabase_admin: Client | None = None
supabase_anon: Client | None = None

def init_supabase(app):
    global supabase_admin, supabase_anon
    url = app.config.get("SUPABASE_URL")
    service_key = app.config.get("SUPABASE_SERVICE_ROLE_KEY")
    anon_key = app.config.get("SUPABASE_ANON_KEY")

    if url and service_key:
        try:
            supabase_admin = create_client(url, service_key)
            logger.info("Supabase Admin client initialized successfully.")
        except Exception as e:
            logger.warning(f"Could not initialize Supabase Admin client: {e}")
    else:
        logger.warning("SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY missing; admin client not initialized.")

    if url and anon_key:
        try:
            supabase_anon = create_client(url, anon_key)
            logger.info("Supabase Anon client initialized successfully.")
        except Exception as e:
            logger.warning(f"Could not initialize Supabase Anon client: {e}")
