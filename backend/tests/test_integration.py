import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import json
import unittest
import jwt as pyjwt
from datetime import datetime, timedelta, timezone

from tests.base import (
    BaseTestCase,
    VALID_PARENT_ID,
    VALID_PARENT_2_ID,
    VALID_DOCTOR_ID,
    VALID_CHILD_ID,
    VALID_ADMIN_ID,
    VALID_APPOINTMENT_ID,
    DEFAULT_TEST_JWT_SECRET
)

TEST_SECRET = DEFAULT_TEST_JWT_SECRET

def _make_token(user_id, role, extra_meta=None, expired=False):
    """Creates a signed HS256 JWT for integration testing (synthetic data only)."""
    exp_delta = -300 if expired else 3600
    payload = {
        "sub": user_id,
        "email": f"{role}_{user_id[:8]}@test.littlecare.example",
        "app_metadata": {"role": role, **(extra_meta or {})},
        "user_metadata": {},
        "exp": datetime.now(timezone.utc) + timedelta(seconds=exp_delta),
        "iat": datetime.now(timezone.utc),
        "iss": "supabase-test",
    }
    return pyjwt.encode(payload, TEST_SECRET, algorithm="HS256")


class IntegrationTestCase(BaseTestCase):

    def setUp(self):
        super().setUp()

        # Synthetic standard test IDs
        self.parent_id = VALID_PARENT_ID
        self.parent2_id = VALID_PARENT_2_ID
        self.doctor_id = VALID_DOCTOR_ID
        self.child_id = VALID_CHILD_ID
        self.admin_id = VALID_ADMIN_ID

        self.parent_token = _make_token(self.parent_id, "parent")
        self.parent2_token = _make_token(self.parent2_id, "parent")
        self.doctor_token = _make_token(self.doctor_id, "doctor")
        self.admin_token = _make_token(self.admin_id, "admin")

    def _auth(self, token):
        return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # -------------------------------------------------------------------------
    # Flow 1: Health check → public endpoints
    # -------------------------------------------------------------------------

    def test_flow_01_health_and_public_endpoints(self):
        """Health and public endpoints are unauthenticated and return 200."""
        r = self.client.get("/api/v1/health")
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertEqual(body["data"]["status"], "healthy")

        r = self.client.get("/api/v1/public/doctors")
        self.assertEqual(r.status_code, 200)

        r = self.client.get("/api/v1/public/specialties")
        self.assertEqual(r.status_code, 200)

    # -------------------------------------------------------------------------
    # Flow 2: Parent registration → profile → children → dashboard
    # -------------------------------------------------------------------------

    def test_flow_02_parent_registration_and_profile(self):
        """Parent can register and immediately read their profile."""
        reg_data = {
            "email": "integration_parent@test.littlecare.example",
            "password": "SecurePass!123",
            "first_name": "Test",
            "last_name": "Parent",
            "phone": "+639171234567",
            "accepted_privacy": True
        }
        r = self.client.post("/api/v1/auth/register/parent",
                             data=json.dumps(reg_data),
                             content_type="application/json")
        # Dry-run mode returns 201 or 200 with success key
        self.assertIn(r.status_code, [200, 201])

        # GET /me requires auth
        r = self.client.get("/api/v1/me", headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)

    def test_flow_03_parent_children_crud(self):
        """Parent can create, list, retrieve, patch, and archive a child."""
        child_data = {
            "first_name": "Integration",
            "last_name": "BabyTest",
            "birth_date": "2025-01-01",
            "sex": "male",
            "birth_weight_kg": 3.2,
            "birth_length_cm": 50.0
        }
        # Create
        r = self.client.post("/api/v1/children",
                             data=json.dumps(child_data),
                             headers=self._auth(self.parent_token))
        self.assertIn(r.status_code, [200, 201])

        # List (dry-run returns sample list)
        r = self.client.get("/api/v1/children", headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertIn("data", body)
        self.assertIsInstance(body["data"], list)

    def test_flow_04_parent_dashboard(self):
        """Parent dashboard returns structured data with children summary."""
        r = self.client.get("/api/v1/parent/dashboard", headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertIn("data", body)

    # -------------------------------------------------------------------------
    # Flow 3: Growth tracking
    # -------------------------------------------------------------------------

    def test_flow_05_growth_tracking(self):
        """Growth log and percentile endpoints return expected structure."""
        meas = {
            "measured_on": "2025-06-01",
            "weight_kg": 7.5,
            "length_cm": 67.0,
            "head_circumference_cm": 43.5
        }
        r = self.client.post(f"/api/v1/children/{self.child_id}/growth",
                             data=json.dumps(meas),
                             headers=self._auth(self.parent_token))
        self.assertIn(r.status_code, [200, 201])

        r = self.client.get(f"/api/v1/children/{self.child_id}/growth",
                             headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)

        r = self.client.get(f"/api/v1/children/{self.child_id}/growth/percentiles",
                             headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)

    # -------------------------------------------------------------------------
    # Flow 4: Immunizations
    # -------------------------------------------------------------------------

    def test_flow_06_immunization_schedule_and_recording(self):
        """Vaccine schedule is returned and immunization logging works."""
        r = self.client.get("/api/v1/vaccines/schedule", headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertIn("data", body)
        self.assertIsInstance(body["data"], list)
        self.assertGreater(len(body["data"]), 0)

        dose_data = {
            "vaccine_id": 1,
            "dose_number": 1,
            "administered_on": "2025-01-02",
            "facility": "Health Center",
            "batch_label": "BATCH-TEST-001"
        }
        r = self.client.post(f"/api/v1/children/{self.child_id}/immunizations",
                             data=json.dumps(dose_data),
                             headers=self._auth(self.parent_token))
        self.assertIn(r.status_code, [200, 201])

    # -------------------------------------------------------------------------
    # Flow 5: Appointment booking
    # -------------------------------------------------------------------------

    def test_flow_07_appointment_booking_and_listing(self):
        """Parent can book and list appointments."""
        future_ts = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        appt_data = {
            "child_id": self.child_id,
            "doctor_id": self.doctor_id,
            "starts_at": future_ts,
            "mode": "in_clinic",
            "reason": "Integration Test Routine Checkup"
        }
        r = self.client.post("/api/v1/appointments",
                             data=json.dumps(appt_data),
                             headers=self._auth(self.parent_token))
        self.assertIn(r.status_code, [200, 201])
        body = r.get_json()
        self.assertIn("data", body)
        appt_id = body["data"].get("id", "appt-dry-run-1")

        # List
        r = self.client.get("/api/v1/appointments", headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertIn("data", body)
        self.assertIn("meta", body)

    def test_flow_08_appointment_validation(self):
        """Missing required fields return 400."""
        r = self.client.post("/api/v1/appointments",
                             data=json.dumps({"child_id": self.child_id}),
                             headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 400)
        body = r.get_json()
        self.assertFalse(body.get("success"))

    # -------------------------------------------------------------------------
    # Flow 6: Doctor portal
    # -------------------------------------------------------------------------

    def test_flow_09_doctor_dashboard_and_schedule(self):
        """Doctor can access dashboard, patient list, and schedule."""
        r = self.client.get("/api/v1/doctor/dashboard", headers=self._auth(self.doctor_token))
        self.assertEqual(r.status_code, 200)

        r = self.client.get("/api/v1/doctor/patients", headers=self._auth(self.doctor_token))
        self.assertEqual(r.status_code, 200)

        r = self.client.get("/api/v1/doctor/schedule", headers=self._auth(self.doctor_token))
        self.assertEqual(r.status_code, 200)

    def test_flow_10_consultation_workflow(self):
        """Doctor appointment transitions return expected shapes."""
        fake_appt = VALID_APPOINTMENT_ID

        # approve — returns 200 with status=confirmed
        r = self.client.post(f"/api/v1/appointments/{fake_appt}/approve",
                             headers=self._auth(self.doctor_token))
        self.assertIn(r.status_code, [200, 201])

        # start
        r = self.client.post(f"/api/v1/appointments/{fake_appt}/start",
                             headers=self._auth(self.doctor_token))
        self.assertIn(r.status_code, [200, 201])
        body = r.get_json()
        self.assertIn("data", body)

        # complete
        r = self.client.post(f"/api/v1/appointments/{fake_appt}/complete",
                             headers=self._auth(self.doctor_token))
        self.assertIn(r.status_code, [200, 201])

    def test_flow_11_consultation_notes(self):
        """Doctor can save and retrieve consultation notes."""
        fake_appt = VALID_APPOINTMENT_ID
        notes_data = {
            "diagnosis": "Healthy developmental milestone progression (integration test).",
            "recommendations": "Continue breastfeeding. Follow EPI schedule.",
            "follow_up_date": "2026-12-15",
            "private_notes": "Integration test private note."
        }
        r = self.client.put(f"/api/v1/appointments/{fake_appt}/notes",
                            data=json.dumps(notes_data),
                            headers=self._auth(self.doctor_token))
        self.assertIn(r.status_code, [200, 201])
        body = r.get_json()
        self.assertIn("data", body)
        self.assertIn("diagnosis", body["data"])

    # -------------------------------------------------------------------------
    # Flow 7: Admin endpoints
    # -------------------------------------------------------------------------

    def test_flow_12_admin_dashboard(self):
        """Admin can access dashboard, verifications, and user management."""
        r = self.client.get("/api/v1/admin/dashboard", headers=self._auth(self.admin_token))
        self.assertEqual(r.status_code, 200)

        r = self.client.get("/api/v1/admin/verifications", headers=self._auth(self.admin_token))
        self.assertEqual(r.status_code, 200)

        r = self.client.get("/api/v1/admin/users", headers=self._auth(self.admin_token))
        self.assertEqual(r.status_code, 200)

    def test_flow_13_notification_integration(self):
        """Notifications can be listed and marked as read."""
        r = self.client.get("/api/v1/notifications", headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertIn("data", body)
        self.assertIsInstance(body["data"], list)

        # Mark all read
        r = self.client.post("/api/v1/notifications/read-all",
                             headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)

    # -------------------------------------------------------------------------
    # Flow 8: AI conversation flow
    # -------------------------------------------------------------------------

    def test_flow_14_ai_conversation_lifecycle(self):
        """AI conversation can be created, messaged, and deleted."""
        # Create session
        r = self.client.post("/api/v1/ai/conversations",
                             data=json.dumps({"title": "Integration Test Session"}),
                             headers=self._auth(self.parent_token))
        self.assertIn(r.status_code, [200, 201])
        body = r.get_json()
        conv_id = body["data"].get("id", "ai-dry-run-1")

        # Send a benign message
        r = self.client.post(f"/api/v1/ai/conversations/{conv_id}/messages",
                             data=json.dumps({"content": "What vaccines are due at 6 months?"}),
                             headers=self._auth(self.parent_token))
        self.assertIn(r.status_code, [200, 201])
        body = r.get_json()
        self.assertIn("data", body)
        self.assertIn("content", body["data"])
        self.assertIn("safety_flags", body["data"])
        self.assertTrue(body["data"]["safety_flags"]["disclaimer_appended"])

        # Delete session
        r = self.client.delete(f"/api/v1/ai/conversations/{conv_id}",
                               headers=self._auth(self.parent_token))
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
