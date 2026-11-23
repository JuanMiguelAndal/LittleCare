import unittest
import json
import jwt
import sys
import os

# Put backend on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.config import Config

class TestConfig(Config):
    TESTING = True
    SUPABASE_JWT_SECRET = "test-secret-key-for-unit-testing-32-chars-min"

class AuthTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

    def generate_token(self, user_id, email, role="parent"):
        payload = {
            "sub": user_id,
            "email": email,
            "app_metadata": {"role": role},
            "user_metadata": {"role": role}
        }
        return jwt.encode(payload, TestConfig.SUPABASE_JWT_SECRET, algorithm="HS256")

    def test_parent_registration_validation(self):
        # Missing required fields
        res = self.client.post("/api/v1/auth/register/parent", json={
            "first_name": "Juan",
            "last_name": "Dela Cruz"
        })
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertEqual(data["error"]["code"], "VALIDATION_ERROR")

        # Missing privacy agreement
        res = self.client.post("/api/v1/auth/register/parent", json={
            "first_name": "Juan",
            "last_name": "Dela Cruz",
            "email": "juan@example.com",
            "password": "Password123!",
            "accepted_privacy": False
        })
        self.assertEqual(res.status_code, 400)
        self.assertIn("Consent", res.get_json()["error"]["message"])

    def test_parent_registration_dry_run_success(self):
        res = self.client.post("/api/v1/auth/register/parent", json={
            "first_name": "Maria",
            "last_name": "Santos",
            "email": "maria.santos@example.com",
            "mobile": "09171234567",
            "password": "StrongPassword123!",
            "accepted_privacy": True,
            "privacy_version": "1.0"
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertIn("data", data)
        self.assertEqual(data["data"]["role"], "parent")
        self.assertEqual(data["data"]["first_name"], "Maria")

    def test_doctor_registration_validation(self):
        # Missing license and certification
        res = self.client.post("/api/v1/auth/register/doctor", json={
            "first_name": "Dr. Juan",
            "last_name": "Reyes",
            "email": "dr.reyes@hospital.com",
            "password": "DoctorPassword123!"
        })
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertEqual(data["error"]["code"], "VALIDATION_ERROR")

        # Successful submission
        res = self.client.post("/api/v1/auth/register/doctor", json={
            "first_name": "Dr. Juan",
            "last_name": "Reyes",
            "email": "dr.reyes@hospital.com",
            "clinic_phone": "09181234567",
            "specialty_id": 1,
            "prc_license_no": "0123456",
            "primary_affiliation": "St. Luke's Medical Center",
            "years_experience": 8,
            "consultation_modes": ["in_clinic", "video"],
            "bio": "Specialized in General Pediatrics",
            "password": "DoctorPassword123!",
            "certified": True
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertEqual(data["data"]["role"], "doctor")
        self.assertEqual(data["data"]["verification_status"], "pending")

    def test_protected_me_endpoint_requires_token(self):
        # No token provided
        res = self.client.get("/api/v1/me")
        self.assertEqual(res.status_code, 401)
        data = res.get_json()
        self.assertEqual(data["error"]["code"], "UNAUTHENTICATED")

    def test_protected_me_endpoint_with_valid_jwt(self):
        token = self.generate_token("test-user-uuid-1234", "parent@example.com", "parent")
        res = self.client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["data"]["id"], "test-user-uuid-1234")
        self.assertEqual(data["data"]["email"], "parent@example.com")
        self.assertEqual(data["data"]["role"], "parent")

    def test_patch_me_endpoint(self):
        token = self.generate_token("test-user-uuid-1234", "parent@example.com", "parent")
        res = self.client.patch("/api/v1/me",
            headers={"Authorization": f"Bearer {token}"},
            json={"first_name": "UpdatedName", "mobile": "09187654321"}
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["data"]["first_name"], "UpdatedName")

if __name__ == "__main__":
    unittest.main()
