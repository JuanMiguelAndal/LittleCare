import os
import sys
import logging
from supabase import create_client

logger = logging.getLogger(__name__)

class SupabaseClientProxy:
    """
    Thread-safe / module-safe proxy for Supabase clients.
    Allows testing suites to inject mock clients without breaking
    'from app.extensions import supabase_admin' bindings in routes and middleware.
    """
    def __init__(self, target=None):
        self._target = target

    def set_client(self, target):
        self._target = target

    def get_client(self):
        return self._target

    def __getattr__(self, name):
        if self._target is None:
            raise AttributeError("Supabase client is not initialized.")
        return getattr(self._target, name)

    def __bool__(self):
        return self._target is not None

    def __repr__(self):
        return f"<SupabaseClientProxy target={self._target!r}>"

# Proxy singletons imported across the application
supabase_admin = SupabaseClientProxy()
supabase_anon = SupabaseClientProxy()

def init_supabase(app):
    """
    Initializes Supabase clients with strict test-environment isolation.
    If app.config['TESTING'] is True or os.environ['TESTING'] == '1',
    live network connections to Supabase are blocked unless USE_REAL_SUPABASE is explicitly True.
    """
    use_real_db = app.config.get("USE_REAL_SUPABASE", False) or os.environ.get("USE_REAL_SUPABASE", "0") in ("1", "true")
    is_testing = app.config.get("TESTING", False) or os.environ.get("TESTING") in ("1", "true")

    # TEST ISOLATION GUARD: Prevent tests from touching real Supabase database
    if is_testing and not use_real_db:
        mock_client = app.config.get("MOCK_SUPABASE_CLIENT")
        if mock_client is None:
            try:
                from tests.base import get_shared_mock_supabase_client
                mock_client = get_shared_mock_supabase_client()
            except (ImportError, Exception):
                mock_client = None

        supabase_admin.set_client(mock_client)
        supabase_anon.set_client(mock_client)
        logger.info("TESTING mode active: Real Supabase connection suppressed for test isolation.")
        return

    url = app.config.get("SUPABASE_URL")
    service_key = app.config.get("SUPABASE_SERVICE_ROLE_KEY")
    anon_key = app.config.get("SUPABASE_ANON_KEY")

    # Guard against placeholder or template URLs
    if url and any(ph in url for ph in ["your-project-id", "example.com", "placeholder"]):
        logger.warning(f"SUPABASE_URL contains placeholder value '{url}'. Skipping initialization.")
        supabase_admin.set_client(None)
        supabase_anon.set_client(None)
        return

    if url and service_key:
        try:
            client = create_client(url, service_key)
            supabase_admin.set_client(client)
            logger.info("Supabase Admin client initialized successfully.")
        except Exception as e:
            logger.warning(f"Could not initialize Supabase Admin client: {e}")
            supabase_admin.set_client(None)
    else:
        logger.warning("SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY missing; admin client not initialized.")
        supabase_admin.set_client(None)

    if url and anon_key:
        try:
            anon_client = create_client(url, anon_key)
            supabase_anon.set_client(anon_client)
            logger.info("Supabase Anon client initialized successfully.")
        except Exception as e:
            logger.warning(f"Could not initialize Supabase Anon client: {e}")
            supabase_anon.set_client(None)

