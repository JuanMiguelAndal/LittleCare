import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-littlecare-key-change-in-prod")
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"
    PORT = int(os.environ.get("PORT", 5000))
    FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")

    # Supabase Settings
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
    SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "")
    SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    SUPABASE_JWT_SECRET = os.environ.get("SUPABASE_JWT_SECRET", "")

    # PostgreSQL Direct Connection
    DATABASE_URL = os.environ.get("DATABASE_URL", "")

    # AI Assistant Safety Config (FR-AI-04, FR-AI-05)
    # Override EMERGENCY_HOTLINE_NUMBER in production .env if the support line changes.
    EMERGENCY_HOTLINE_NUMBER = os.environ.get("EMERGENCY_HOTLINE_NUMBER", "+63 2 8123 4567")

class TestingConfig(Config):
    """
    Isolated configuration for unit and local integration tests.
    Explicitly nulls out real Supabase credentials and database URLs to prevent
    tests from connecting to, querying, or mutating the real Supabase project.
    """
    TESTING = True
    DEBUG = False
    SUPABASE_URL = ""
    SUPABASE_ANON_KEY = ""
    SUPABASE_SERVICE_ROLE_KEY = ""
    DATABASE_URL = ""
    SUPABASE_JWT_SECRET = "test-jwt-secret-key-for-unit-testing-32-chars-minimum"
    USE_REAL_SUPABASE = False
    MOCK_SUPABASE_CLIENT = None

