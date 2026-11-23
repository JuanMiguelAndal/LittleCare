import unittest
from datetime import datetime, timedelta, timezone
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tests.base import BaseTestCase

class BookingTestCase(BaseTestCase):
    def test_doctors_search_and_detail(self):
        token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {token}"}

        # Search
        res = self.client.get("/api/v1/doctors?q=santos", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertGreater(len(data), 0)
        self.assertIn("santos", data[0]["name"].lower())

        # Detail
        doc_id = data[0]["id"]
        res_detail = self.client.get(f"/api/v1/doctors/{doc_id}", headers=headers)
        self.assertEqual(res_detail.status_code, 200)
        self.assertIn("specialty", res_detail.get_json()["data"])

    def test_doctor_availability_slots(self):
        token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {token}"}

        res = self.client.get(f"/api/v1/doctors/{self.doctor_id}/availability", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertIn("slots", data)
        self.assertGreater(len(data["slots"]), 0)
        first_slot = data["slots"][0]
        self.assertIn("starts_at", first_slot)
        self.assertIn("ends_at", first_slot)

    def test_book_appointment_validation(self):
        token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {token}"}

        # Missing reason
        future_slot = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
        res = self.client.post("/api/v1/appointments", headers=headers, json={
            "child_id": self.child_id,
            "doctor_id": self.doctor_id,
            "starts_at": future_slot,
            "mode": "video"
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Past time
        past_slot = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        res = self.client.post("/api/v1/appointments", headers=headers, json={
            "child_id": self.child_id,
            "doctor_id": self.doctor_id,
            "starts_at": past_slot,
            "reason": "Routine Checkup"
        })
        self.assertEqual(res.status_code, 400)
        self.assertIn("future", res.get_json()["error"]["message"])

        # Successful booking
        res = self.client.post("/api/v1/appointments", headers=headers, json={
            "child_id": self.child_id,
            "doctor_id": self.doctor_id,
            "starts_at": future_slot,
            "mode": "in_clinic",
            "reason": "Routine 8-Month Checkup",
            "parent_notes": "Baby is feeding well, want to check growth milestones."
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()["data"]
        self.assertEqual(data["status"], "pending")
        self.assertEqual(data["reason"], "Routine 8-Month Checkup")

    def test_appointments_listing_with_status_counts(self):
        token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {token}"}

        res = self.client.get("/api/v1/appointments", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        meta = res.get_json()["meta"]

        self.assertGreater(len(data), 0)
        self.assertIn("counts", meta)
        self.assertIn("upcoming", meta["counts"])
        self.assertIn("pending", meta["counts"])

    def test_cancel_and_reschedule(self):
        token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {token}"}

        # Cancel
        res_cancel = self.client.post(f"/api/v1/appointments/{self.appointment_id}/cancel", headers=headers, json={
            "reason": "Family emergency, unable to attend"
        })
        self.assertEqual(res_cancel.status_code, 200)
        self.assertEqual(res_cancel.get_json()["data"]["status"], "cancelled")

        # Reschedule
        new_time = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
        res_resched = self.client.post(f"/api/v1/appointments/{self.appointment_id}/reschedule", headers=headers, json={
            "starts_at": new_time
        })
        self.assertEqual(res_resched.status_code, 200)
        self.assertEqual(res_resched.get_json()["data"]["status"], "pending")

if __name__ == "__main__":
    unittest.main()
