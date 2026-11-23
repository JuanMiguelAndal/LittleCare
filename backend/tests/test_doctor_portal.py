import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tests.base import BaseTestCase

class DoctorPortalTestCase(BaseTestCase):
    def test_doctor_dashboard_role_guard(self):
        # Parent accessing doctor dashboard -> 403
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        res_parent = self.client.get("/api/v1/doctor/dashboard", headers={"Authorization": f"Bearer {parent_token}"})
        self.assertEqual(res_parent.status_code, 403)

        # Doctor accessing -> 200
        doc_token = self.generate_token(self.doctor_id, "dr.santos@hospital.com", role="doctor")
        res_doc = self.client.get("/api/v1/doctor/dashboard", headers={"Authorization": f"Bearer {doc_token}"})
        self.assertEqual(res_doc.status_code, 200)
        data = res_doc.get_json()["data"]

        self.assertIn("today", data)
        self.assertIn("pending_requests", data)
        self.assertIn("total_patients", data)
        self.assertIn("todays_schedule", data)

    def test_appointment_triage_actions(self):
        doc_token = self.generate_token(self.doctor_id, "dr.santos@hospital.com", role="doctor")
        headers = {"Authorization": f"Bearer {doc_token}"}

        # Approve
        res_approve = self.client.post(f"/api/v1/appointments/{self.appointment_id}/approve", headers=headers)
        self.assertEqual(res_approve.status_code, 200)
        self.assertEqual(res_approve.get_json()["data"]["status"], "confirmed")
        self.assertEqual(res_approve.get_json()["data"]["access_grant"], "basic")

        # Start
        res_start = self.client.post(f"/api/v1/appointments/{self.appointment_id}/start", headers=headers)
        self.assertEqual(res_start.status_code, 200)
        self.assertEqual(res_start.get_json()["data"]["status"], "in_progress")

        # Complete
        res_complete = self.client.post(f"/api/v1/appointments/{self.appointment_id}/complete", headers=headers)
        self.assertEqual(res_complete.status_code, 200)
        self.assertEqual(res_complete.get_json()["data"]["status"], "completed")

        # Decline
        res_decline = self.client.post(f"/api/v1/appointments/{self.appointment_id}/decline", headers=headers, json={"reason": "Schedule full"})
        self.assertEqual(res_decline.status_code, 200)
        self.assertEqual(res_decline.get_json()["data"]["status"], "declined")

    def test_consultation_notes_management(self):
        doc_token = self.generate_token(self.doctor_id, "dr.santos@hospital.com", role="doctor")
        doc_headers = {"Authorization": f"Bearer {doc_token}"}

        # Save draft notes
        res_put = self.client.put(f"/api/v1/appointments/{self.appointment_id}/notes", headers=doc_headers, json={
            "diagnosis": "Healthy infant with mild diaper dermatitis",
            "recommendations": "Apply zinc oxide ointment with each diaper change. Keep area clean and dry.",
            "follow_up_date": "2026-12-10",
            "private_notes": "Mother seemed reassured after education."
        })
        self.assertEqual(res_put.status_code, 200)
        data = res_put.get_json()["data"]
        self.assertEqual(data["diagnosis"], "Healthy infant with mild diaper dermatitis")

        # Finalize notes
        res_finalize = self.client.post(f"/api/v1/appointments/{self.appointment_id}/notes/finalize", headers=doc_headers)
        self.assertEqual(res_finalize.status_code, 200)

        # Parent retrieval strips private notes
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        res_parent_get = self.client.get(f"/api/v1/appointments/{self.appointment_id}/notes", headers={"Authorization": f"Bearer {parent_token}"})
        self.assertEqual(res_parent_get.status_code, 200)
        self.assertIsNone(res_parent_get.get_json()["data"].get("private_notes"))

    def test_doctor_patients_and_schedule(self):
        doc_token = self.generate_token(self.doctor_id, "dr.santos@hospital.com", role="doctor")
        headers = {"Authorization": f"Bearer {doc_token}"}

        # Patients roster
        res_patients = self.client.get("/api/v1/doctor/patients", headers=headers)
        self.assertEqual(res_patients.status_code, 200)
        self.assertGreater(len(res_patients.get_json()["data"]), 0)

        # Schedule
        res_sched = self.client.get("/api/v1/doctor/schedule", headers=headers)
        self.assertEqual(res_sched.status_code, 200)
        self.assertIn("weekly_availability", res_sched.get_json()["data"])

if __name__ == "__main__":
    unittest.main()
