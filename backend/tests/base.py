"""
Shared Test Infrastructure — LittleCare Backend
"""

import os
import sys
import copy
import uuid
import collections
from datetime import datetime, timezone, date, timedelta
import unittest
import jwt

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.config import TestingConfig
from app.extensions import supabase_admin, supabase_anon

# ==============================================================================
# 1. RFC 4122 v4 Standard Test UUID Fixtures (Fully valid syntax for PostgreSQL)
# ==============================================================================
VALID_PARENT_ID = "11111111-1111-4111-8111-111111111111"
VALID_PARENT_2_ID = "22222222-2222-4222-8222-222222222222"
VALID_DOCTOR_ID = "33333333-3333-4333-8333-333333333333"
VALID_DOCTOR_2_ID = "44444444-4444-4444-8444-444444444444"
VALID_UNVERIFIED_DOCTOR_ID = "55555555-5555-4555-8555-555555555555"
VALID_ADMIN_ID = "66666666-6666-4666-8666-666666666666"

VALID_CHILD_ID = "77777777-7777-4777-8777-777777777777"
VALID_CHILD_2_ID = "88888888-8888-4888-8888-888888888888"

VALID_APPOINTMENT_ID = "99999999-9999-4999-8999-999999999999"
VALID_RECORD_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
VALID_GROWTH_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
VALID_VACCINE_ID = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
VALID_CONVERSATION_ID = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
VALID_NOTIFICATION_ID = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
VALID_GRANT_ID = "ffffffff-ffff-4fff-8fff-ffffffffffff"
VALID_APPLICATION_ID = "12121212-1212-4212-8212-121212121212"

DEFAULT_TEST_JWT_SECRET = TestingConfig.SUPABASE_JWT_SECRET

# ==============================================================================
# 2. JWT Generation Helper
# ==============================================================================
def generate_test_token(user_id, email, role="parent", doctor_verification=None, status="active", jwt_secret=None, expired=False):
    """
    Generates a valid HS256 Supabase JWT with standard claims.
    """
    secret = jwt_secret or DEFAULT_TEST_JWT_SECRET
    exp_delta = -300 if expired else 3600
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "app_metadata": {
            "role": role,
            "status": status,
            "doctor_verification": doctor_verification
        },
        "user_metadata": {
            "role": role,
            "status": status
        },
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=exp_delta)).timestamp()),
        "iss": "supabase-mock-test"
    }
    return jwt.encode(payload, secret, algorithm="HS256")


# ==============================================================================
# 3. PostgREST Mock Response & Query Builder
# ==============================================================================
class MockPostgrestResponse:
    def __init__(self, data=None, count=None):
        self.data = copy.deepcopy(data) if data is not None else []
        if count is not None:
            self.count = count
        elif isinstance(self.data, list):
            self.count = len(self.data)
        else:
            self.count = 1 if self.data else 0

    def __repr__(self):
        return f"<MockPostgrestResponse count={self.count} len={len(self.data) if isinstance(self.data, list) else 1}>"


class MockUser:
    def __init__(self, user_id, email, app_metadata=None, user_metadata=None):
        self.id = str(user_id)
        self.email = email
        self.app_metadata = app_metadata or {}
        self.user_metadata = user_metadata or {}


class MockAuthResponse:
    def __init__(self, user):
        self.user = user
        self.data = {"user": user}


class MockAuthAdmin:
    def __init__(self, tables):
        self.tables = tables

    def create_user(self, payload):
        user_id = payload.get("id") or str(uuid.uuid4())
        email = payload.get("email", "mock_user@littlecare.ph")
        app_meta = payload.get("app_metadata", {})
        user_meta = payload.get("user_metadata", {})
        user = MockUser(user_id, email, app_meta, user_meta)
        return MockAuthResponse(user)


class MockAuth:
    def __init__(self, tables):
        self.tables = tables
        self.admin = MockAuthAdmin(tables)


class MockTableQuery:
    def __init__(self, tables, table_name):
        self.tables = tables
        self.table_name = table_name
        self.op = "select"
        self.columns = "*"
        self.count_mode = None
        self.payload = None
        self.filters = []  # list of (field, op, val)
        self.orders = []   # list of (field, desc)
        self.limit_val = None
        self.range_val = None
        self.on_conflict = None

    def select(self, columns="*", count=None):
        self.op = "select"
        self.columns = columns
        self.count_mode = count
        return self

    def insert(self, data):
        self.op = "insert"
        self.payload = data
        return self

    def update(self, data):
        self.op = "update"
        self.payload = data
        return self

    def delete(self):
        self.op = "delete"
        return self

    def upsert(self, data, on_conflict=None):
        self.op = "upsert"
        self.payload = data
        self.on_conflict = on_conflict
        return self

    def eq(self, column, value):
        self.filters.append((column, "eq", value))
        return self

    def neq(self, column, value):
        self.filters.append((column, "neq", value))
        return self

    def is_(self, column, value):
        self.filters.append((column, "is", value))
        return self

    def in_(self, column, values):
        self.filters.append((column, "in", values))
        return self

    def gte(self, column, value):
        self.filters.append((column, "gte", value))
        return self

    def lte(self, column, value):
        self.filters.append((column, "lte", value))
        return self

    def gt(self, column, value):
        self.filters.append((column, "gt", value))
        return self

    def lt(self, column, value):
        self.filters.append((column, "lt", value))
        return self

    def like(self, column, pattern):
        self.filters.append((column, "like", pattern))
        return self

    def ilike(self, column, pattern):
        self.filters.append((column, "ilike", pattern))
        return self

    def order(self, column, desc=False):
        self.orders.append((column, desc))
        return self

    def limit(self, count):
        self.limit_val = count
        return self

    def range(self, start, end):
        self.range_val = (start, end)
        return self

    def _matches(self, row):
        for col, op, val in self.filters:
            row_val = row.get(col)
            if op == "eq":
                if str(row_val).lower() != str(val).lower():
                    return False
            elif op == "neq":
                if str(row_val).lower() == str(val).lower():
                    return False
            elif op == "is":
                if str(val).lower() == "null" or val is None:
                    if row_val is not None and row_val != "":
                        return False
                else:
                    if row_val != val:
                        return False
            elif op == "in":
                vals_lower = [str(v).lower() for v in val]
                if str(row_val).lower() not in vals_lower:
                    return False
            elif op == "gte":
                if row_val is None or row_val < val:
                    return False
            elif op == "lte":
                if row_val is None or row_val > val:
                    return False
            elif op == "gt":
                if row_val is None or row_val <= val:
                    return False
            elif op == "lt":
                if row_val is None or row_val >= val:
                    return False
            elif op in ("like", "ilike"):
                pat = str(val).replace("%", "").lower()
                if pat not in str(row_val).lower():
                    return False
        return True

    def _enrich_relations(self, row):
        """Resolves common PostgREST nested table relations in mock memory."""
        res = copy.deepcopy(row)
        
        # child_guardians -> children
        if self.table_name == "child_guardians" and "children" in str(self.columns):
            child_id = res.get("child_id")
            for c in self.tables.get("children", []):
                if c.get("id") == child_id:
                    res["children"] = copy.deepcopy(c)
                    break

        # appointments -> children, doctor_profiles
        if self.table_name == "appointments":
            if "children" in str(self.columns):
                child_id = res.get("child_id")
                for c in self.tables.get("children", []):
                    if c.get("id") == child_id:
                        res["children"] = copy.deepcopy(c)
                        break
            if "doctor_profiles" in str(self.columns):
                doc_id = res.get("doctor_id")
                for d in self.tables.get("doctor_profiles", []):
                    if d.get("user_id") == doc_id or d.get("id") == doc_id:
                        d_copy = copy.deepcopy(d)
                        # Join profile into doctor_profile
                        for p in self.tables.get("profiles", []):
                            if p.get("id") == d.get("user_id"):
                                d_copy["profiles"] = copy.deepcopy(p)
                                break
                        res["doctor_profiles"] = d_copy
                        break

        # doctor_profiles -> profiles & specialties
        if self.table_name == "doctor_profiles":
            if "profiles" in str(self.columns):
                user_id = res.get("user_id")
                for p in self.tables.get("profiles", []):
                    if p.get("id") == user_id:
                        res["profiles"] = copy.deepcopy(p)
                        break
            if "specialties" in str(self.columns):
                spec_id = res.get("specialty_id")
                for s in self.tables.get("specialties", []):
                    if s.get("id") == spec_id:
                        res["specialties"] = copy.deepcopy(s)
                        break

        # ai_conversations -> children
        if self.table_name == "ai_conversations" and "children" in str(self.columns):
            child_id = res.get("child_id")
            for c in self.tables.get("children", []):
                if c.get("id") == child_id:
                    res["children"] = copy.deepcopy(c)
                    break

        return res

    def execute(self):
        table_rows = self.tables.setdefault(self.table_name, [])

        if self.op == "select":
            matched = [row for row in table_rows if self._matches(row)]
            total_count = len(matched)

            # Order
            for col, desc in self.orders:
                def _sort_key(r):
                    val = r.get(col)
                    if val is None:
                        return (0, 0)
                    if isinstance(val, (int, float)):
                        return (1, val)
                    return (2, str(val))
                matched.sort(key=_sort_key, reverse=desc)

            # Slice
            if self.range_val:
                start, end = self.range_val
                matched = matched[start:end+1]
            elif self.limit_val:
                matched = matched[:self.limit_val]

            # Enrich joined relations
            results = [self._enrich_relations(r) for r in matched]
            return MockPostgrestResponse(data=results, count=total_count if self.count_mode == "exact" else total_count)

        elif self.op == "insert":
            items = self.payload if isinstance(self.payload, list) else [self.payload]
            inserted = []
            for item in items:
                row = copy.deepcopy(item)
                if "id" not in row:
                    row["id"] = str(uuid.uuid4())
                if "created_at" not in row:
                    row["created_at"] = datetime.now(timezone.utc).isoformat()
                table_rows.append(row)
                inserted.append(row)
            return MockPostgrestResponse(data=inserted, count=len(inserted))

        elif self.op == "update":
            updated = []
            for row in table_rows:
                if self._matches(row):
                    row.update(self.payload)
                    row["updated_at"] = datetime.now(timezone.utc).isoformat()
                    updated.append(copy.deepcopy(row))
            return MockPostgrestResponse(data=updated, count=len(updated))

        elif self.op == "delete":
            kept = []
            deleted = []
            for row in table_rows:
                if self._matches(row):
                    deleted.append(row)
                else:
                    kept.append(row)
            self.tables[self.table_name] = kept
            return MockPostgrestResponse(data=deleted, count=len(deleted))

        elif self.op == "upsert":
            items = self.payload if isinstance(self.payload, list) else [self.payload]
            conflict_cols = [c.strip() for c in (self.on_conflict or "id").split(",")]
            upserted = []
            for item in items:
                # Find matching existing row
                found = None
                for row in table_rows:
                    if all(str(row.get(col)).lower() == str(item.get(col)).lower() for col in conflict_cols if col in item and col in row):
                        found = row
                        break
                if found:
                    found.update(item)
                    found["updated_at"] = datetime.now(timezone.utc).isoformat()
                    upserted.append(copy.deepcopy(found))
                else:
                    row = copy.deepcopy(item)
                    if "id" not in row:
                        row["id"] = str(uuid.uuid4())
                    if "created_at" not in row:
                        row["created_at"] = datetime.now(timezone.utc).isoformat()
                    table_rows.append(row)
                    upserted.append(row)
            return MockPostgrestResponse(data=upserted, count=len(upserted))

        return MockPostgrestResponse()


# ==============================================================================
# 4. In-Memory Mock Supabase Client & Default Database Fixtures
# ==============================================================================
def get_default_test_database():
    """Returns a fresh dictionary of pre-seeded test tables for LittleCare."""
    return {
        "doctor_verification_applications": [
            {
                "id": VALID_APPLICATION_ID,
                "doctor_id": VALID_UNVERIFIED_DOCTOR_ID,
                "status": "pending",
                "prc_license_number": "PRC-654321",
                "documents": ["license.pdf", "ptr.pdf"],
                "submitted_at": "2026-01-01T00:00:00Z"
            }
        ],

        "doctor_verification_documents": [
            {
                "id": "13131313-1313-4313-8313-131313131313",
                "application_id": VALID_APPLICATION_ID,
                "doc_type": "prc_id",
                "storage_path": f"{VALID_UNVERIFIED_DOCTOR_ID}/verification/test-prc-id.pdf",
                "uploaded_at": "2026-01-01T00:00:00Z"
            }
        ],

        "profiles": [
            {
                "id": VALID_PARENT_ID,
                "role": "parent",
                "status": "active",
                "first_name": "Maria",
                "last_name": "Santos",
                "email": "parent@littlecare.ph",
                "mobile": "+639171234567",
                "created_at": "2026-01-01T00:00:00Z"
            },
            {
                "id": VALID_PARENT_2_ID,
                "role": "parent",
                "status": "active",
                "first_name": "Juan",
                "last_name": "Dela Cruz",
                "email": "parent2@littlecare.ph",
                "mobile": "+639181234567",
                "created_at": "2026-01-01T00:00:00Z"
            },
            {
                "id": VALID_DOCTOR_ID,
                "role": "doctor",
                "status": "active",
                "first_name": "Ramon",
                "last_name": "Santos",
                "email": "doctor@littlecare.ph",
                "mobile": "+639191234567",
                "created_at": "2026-01-01T00:00:00Z"
            },
            {
                "id": VALID_DOCTOR_2_ID,
                "role": "doctor",
                "status": "active",
                "first_name": "Beatriz",
                "last_name": "Cruz",
                "email": "doctor2@littlecare.ph",
                "mobile": "+639221234567",
                "created_at": "2026-01-01T00:00:00Z"
            },
            {
                "id": VALID_UNVERIFIED_DOCTOR_ID,
                "role": "doctor",
                "status": "active",
                "first_name": "Clara",
                "last_name": "Reyes",
                "email": "unverified@littlecare.ph",
                "mobile": "+639201234567",
                "created_at": "2026-01-01T00:00:00Z"
            },
            {
                "id": VALID_ADMIN_ID,
                "role": "admin",
                "status": "active",
                "first_name": "Admin",
                "last_name": "LittleCare",
                "email": "admin@littlecare.ph",
                "mobile": "+639211234567",
                "created_at": "2026-01-01T00:00:00Z"
            }
        ],
        "doctor_profiles": [
            {
                "id": "10000000-0000-4000-8000-000000000001",
                "user_id": VALID_DOCTOR_ID,
                "prc_license_number": "PRC-123456",
                "prc_license_no": "PRC-123456",
                "ptr_number": "PTR-987654",
                "specialty_id": 1,
                "clinic_name": "LittleCare Children's Clinic",
                "clinic_address": "Quezon City, Metro Manila",
                "clinic_phone": "+63281234567",
                "primary_affiliation": "LittleCare Children's Clinic",
                "consultation_fee": 800.00,
                "consultation_modes": ["in_clinic", "video"],
                "verification": "approved",
                "availability_status": "active",
                "is_publicly_listed": True,
                "slot_minutes": 30,
                "years_experience": 10,
                "bio": "Experienced pediatrician specializing in infant health and growth."
            },
            {
                "id": "20000000-0000-4000-8000-000000000002",
                "user_id": VALID_UNVERIFIED_DOCTOR_ID,
                "prc_license_number": "PRC-654321",
                "prc_license_no": "PRC-654321",
                "ptr_number": "PTR-123456",
                "specialty_id": 1,
                "clinic_name": "St. Luke's Medical Center",
                "clinic_address": "Taguig, Metro Manila",
                "clinic_phone": "+63287654321",
                "primary_affiliation": "St. Luke's Medical Center",
                "consultation_fee": 1200.00,
                "consultation_modes": ["in_clinic"],
                "verification": "pending",
                "availability_status": "unavailable",
                "is_publicly_listed": False,
                "slot_minutes": 30,
                "years_experience": 4,
                "bio": "Pediatric resident."
            }
        ],
        "specialties": [
            {"id": 1, "name": "General Pediatrics", "description": "Primary healthcare and preventive medicine for children."},
            {"id": 2, "name": "Pediatric Cardiology", "description": "Specialized care for pediatric heart conditions."},
            {"id": 3, "name": "Pediatric Pulmonology", "description": "Care for asthma, allergies, and pediatric respiratory conditions."}
        ],
        "children": [
            {
                "id": VALID_CHILD_ID,
                "first_name": "Baby",
                "last_name": "Santos",
                "birth_date": (date.today() - timedelta(days=240)).isoformat(),
                "sex": "female",
                "gender": "female",
                "blood_type": "O+",
                "allergies": ["Peanuts"],
                "created_at": "2026-01-01T00:00:00Z"
            },
            {
                "id": VALID_CHILD_2_ID,
                "first_name": "Junior",
                "last_name": "Dela Cruz",
                "birth_date": (date.today() - timedelta(days=700)).isoformat(),
                "sex": "male",
                "gender": "male",
                "blood_type": "A+",
                "allergies": [],
                "created_at": "2026-01-01T00:00:00Z"
            }
        ],
        "child_guardians": [
            {
                "id": "30000000-0000-4000-8000-000000000001",
                "child_id": VALID_CHILD_ID,
                "parent_id": VALID_PARENT_ID,
                "relationship": "mother",
                "is_primary": True
            },
            {
                "id": "40000000-0000-4000-8000-000000000002",
                "child_id": VALID_CHILD_2_ID,
                "parent_id": VALID_PARENT_2_ID,
                "relationship": "father",
                "is_primary": True
            }
        ],
        "record_access_grants": [
            {
                "id": VALID_GRANT_ID,
                "child_id": VALID_CHILD_ID,
                "doctor_id": VALID_DOCTOR_ID,
                "scope": "full",
                "revoked_at": None,
                "expires_at": None
            }
        ],
        "appointments": [
            {
                "id": VALID_APPOINTMENT_ID,
                "child_id": VALID_CHILD_ID,
                "doctor_id": VALID_DOCTOR_ID,
                "booked_by": VALID_PARENT_ID,
                "parent_id": VALID_PARENT_ID,
                "status": "pending",
                "scheduled_at": "2026-12-01T09:00:00Z",
                "starts_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
                "ends_at": (datetime.now(timezone.utc) + timedelta(days=2, minutes=30)).isoformat(),
                "mode": "in_clinic",
                "type": "in_person",
                "reason": "Routine 8-Month Checkup",
                "chief_complaint": "Routine 8-month developmental checkup",
                "parent_notes": "Baby is feeding well, want to check growth milestones.",
                "created_at": "2026-01-01T00:00:00Z"
            }
        ],
        "doctor_verification_documents": [
            {
                "id": "13131313-1313-4313-8313-131313131313",
                "application_id": VALID_APPLICATION_ID,
                "doc_type": "prc_id",
                "storage_path": f"{VALID_UNVERIFIED_DOCTOR_ID}/verification/test-prc-id.pdf",
                "uploaded_at": "2026-01-01T00:00:00Z"
            }
        ],

        "vaccines": [
            {"id": 1, "code": "BCG", "name": "Bacillus Calmette–Guérin", "description": "Tuberculosis vaccine"},
            {"id": 2, "code": "HEPB", "name": "Hepatitis B", "description": "Hepatitis B pediatric vaccine"},
            {"id": 3, "code": "PENTA", "name": "Pentavalent", "description": "DTP-HepB-Hib vaccine"}
        ],
        "vaccine_schedule": [
            {
                "id": 1,
                "vaccine_id": 1,
                "dose_number": 1,
                "min_age_days": 0,
                "recommended_age_days": 0,
                "max_age_days": 30,
                "source": "DOH-EPI",
                "vaccines": {"id": 1, "code": "BCG", "name": "Bacillus Calmette–Guérin", "description": "Tuberculosis"}
            },
            {
                "id": 2,
                "vaccine_id": 2,
                "dose_number": 1,
                "min_age_days": 0,
                "recommended_age_days": 0,
                "max_age_days": 30,
                "source": "DOH-EPI",
                "vaccines": {"id": 2, "code": "HEPB", "name": "Hepatitis B", "description": "Hepatitis B"}
            },
            {
                "id": 3,
                "vaccine_id": 3,
                "dose_number": 1,
                "min_age_days": 42,
                "recommended_age_days": 42,
                "max_age_days": 90,
                "source": "DOH-EPI",
                "vaccines": {"id": 3, "code": "PENTA", "name": "Pentavalent", "description": "Pentavalent"}
            },
            {
                "id": 4,
                "vaccine_id": 3,
                "dose_number": 2,
                "min_age_days": 70,
                "recommended_age_days": 70,
                "max_age_days": 120,
                "source": "DOH-EPI",
                "vaccines": {"id": 3, "code": "PENTA", "name": "Pentavalent", "description": "Pentavalent"}
            },
            {
                "id": 5,
                "vaccine_id": 3,
                "dose_number": 3,
                "min_age_days": 98,
                "recommended_age_days": 98,
                "max_age_days": 150,
                "source": "DOH-EPI",
                "vaccines": {"id": 3, "code": "PENTA", "name": "Pentavalent", "description": "Pentavalent"}
            }
        ],
        "immunizations": [],
        "growth_measurements": [
            {
                "id": VALID_GROWTH_ID,
                "child_id": VALID_CHILD_ID,
                "measured_on": (date.today() - timedelta(days=30)).isoformat(),
                "weight_kg": 8.0,
                "length_cm": 69.0,
                "head_circumference_cm": 44.0,
                "recorded_by": VALID_PARENT_ID
            }
        ],
        "checkups": [],
        "consultation_notes": [],
        "medical_history_entries": [],
        "notifications": [
            {
                "id": VALID_NOTIFICATION_ID,
                "user_id": VALID_PARENT_ID,
                "title": "Welcome to LittleCare",
                "message": "Your pediatric account is now active.",
                "type": "system",
                "read_at": None,
                "created_at": "2026-01-01T00:00:00Z"
            }
        ],
        "ai_conversations": [
            {
                "id": VALID_CONVERSATION_ID,
                "parent_id": VALID_PARENT_ID,
                "child_id": VALID_CHILD_ID,
                "title": "Infant Nutrition Guidance",
                "deleted_at": None,
                "created_at": "2026-01-01T00:00:00Z"
            }
        ],
        "ai_messages": [],
        "audit_logs": [],
        "consent_records": [],
        "doctor_availability": [
            {"id": 1, "doctor_id": VALID_DOCTOR_ID, "day_of_week": 1, "start_time": "09:00", "end_time": "17:00", "slot_duration_minutes": 30}
        ],
        "doctor_time_blocks": [],
        "contact_messages": []
    }


class MockStorageBucket:
    def create_signed_upload_url(self, path):
        return {"signed_url": f"https://mock-storage.local/upload/{path}", "url": f"https://mock-storage.local/upload/{path}"}
    def create_signed_url(self, path, expires_in=3600):
        return {"signed_url": f"https://mock-storage.local/{path}"}

class MockStorage:
    def from_(self, bucket_name):
        return MockStorageBucket()

class MockSupabaseClient:
    """
    In-memory Mock Supabase Client that replaces live Supabase PostgREST and Auth
    during tests. Safe against any writes or reads touching the real database.
    """
    def __init__(self, initial_data=None):
        self.tables = collections.defaultdict(list)
        seed = initial_data if initial_data is not None else get_default_test_database()
        for k, v in seed.items():
            self.tables[k] = copy.deepcopy(v)
        self.auth = MockAuth(self.tables)
        self.storage = MockStorage()

    def table(self, table_name):
        return MockTableQuery(self.tables, table_name)

    def reset(self, initial_data=None):
        self.tables.clear()
        seed = initial_data if initial_data is not None else get_default_test_database()
        for k, v in seed.items():
            self.tables[k] = copy.deepcopy(v)


_SHARED_MOCK_CLIENT = None

def get_shared_mock_supabase_client():
    """Returns a module-level singleton mock Supabase client for default testing."""
    global _SHARED_MOCK_CLIENT
    if _SHARED_MOCK_CLIENT is None:
        _SHARED_MOCK_CLIENT = MockSupabaseClient()
    return _SHARED_MOCK_CLIENT


# ==============================================================================
# 5. BaseTestCase for Backend Tests
# ==============================================================================
class BaseTestCase(unittest.TestCase):
    """
    Standard base test case for LittleCare backend tests.
    Ensures complete isolation from real Supabase database and provides
    standard RFC 4122 v4 fixtures, token generation, and mock storage.
    """
    def setUp(self):
        # Create a fresh mock client and bind to proxies
        self.mock_db = MockSupabaseClient()
        supabase_admin.set_client(self.mock_db)
        supabase_anon.set_client(self.mock_db)

        # Create testing Flask app bound to this test's fresh mock_db
        class InstanceTestingConfig(TestingConfig):
            MOCK_SUPABASE_CLIENT = self.mock_db

        self.app = create_app(InstanceTestingConfig)
        self.client = self.app.test_client()

        # Fixtures
        self.parent_id = VALID_PARENT_ID
        self.parent_2_id = VALID_PARENT_2_ID
        self.doctor_id = VALID_DOCTOR_ID
        self.doctor_2_id = VALID_DOCTOR_2_ID
        self.unverified_doctor_id = VALID_UNVERIFIED_DOCTOR_ID
        self.admin_id = VALID_ADMIN_ID
        self.child_id = VALID_CHILD_ID
        self.child_2_id = VALID_CHILD_2_ID
        self.appointment_id = VALID_APPOINTMENT_ID
        self.conversation_id = VALID_CONVERSATION_ID

    def tearDown(self):
        # Reset mock database to ensure no test state leaks
        self.mock_db.reset()

    def generate_token(self, user_id, email=None, role="parent", doctor_verification=None, status="active", expired=False):
        user_email = email or f"{role}_{str(user_id)[:8]}@littlecare.ph"
        return generate_test_token(
            user_id=user_id,
            email=user_email,
            role=role,
            doctor_verification=doctor_verification,
            status=status,
            expired=expired
        )

    def auth_headers(self, user_id, email=None, role="parent", doctor_verification=None, status="active", expired=False):
        token = self.generate_token(user_id, email, role, doctor_verification, status, expired=expired)
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }


def skip_unless_live_supabase(test_func):
    """
    Decorator to skip tests that require a live Supabase connection
    unless RUN_LIVE_SUPABASE_TESTS or USE_REAL_SUPABASE is set to '1' or 'true'.
    """
    condition = (
        os.environ.get("RUN_LIVE_SUPABASE_TESTS", "").lower() in ("1", "true")
        or os.environ.get("USE_REAL_SUPABASE", "").lower() in ("1", "true")
    )
    return unittest.skipUnless(
        condition,
        "Skipping test that requires a live Supabase database. Set RUN_LIVE_SUPABASE_TESTS=1 to enable."
    )(test_func)
