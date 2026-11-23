import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.routes.records import compute_bmi
from tests.base import BaseTestCase

class RecordsTestCase(BaseTestCase):
    def test_compute_bmi(self):
        # 8.0 kg, 69 cm -> 8 / (0.69^2) = 16.803 -> 16.8 (FR-GR-02)
        bmi = compute_bmi(8.0, 69.0)
        self.assertEqual(bmi, 16.8)

        # Edge cases
        self.assertIsNone(compute_bmi(None, 69.0))
        self.assertIsNone(compute_bmi(8.0, 0))

    def test_parent_dashboard_endpoint(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        res = self.client.get("/api/v1/parent/dashboard", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]

        self.assertIn("child", data)
        self.assertIn("latest_weight", data)
        self.assertIn("latest_length", data)
        self.assertIn("immunizations", data)
        self.assertIn("consultations", data)
        self.assertIn("vaccines_due", data)

    def test_records_overview_endpoint(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        res = self.client.get(f"/api/v1/children/{self.child_id}/records/overview", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]

        self.assertIn("growth_summary", data)
        self.assertIn("recent_records", data)
        self.assertTrue(len(data["recent_records"]) > 0)

    def test_checkups_crud(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        # Create checkup with invalid date
        res = self.client.post(f"/api/v1/children/{self.child_id}/checkups", headers=headers, json={
            "checkup_type": "6-Month Checkup",
            "checkup_date": "invalid-date"
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Create checkup success
        res = self.client.post(f"/api/v1/children/{self.child_id}/checkups", headers=headers, json={
            "checkup_type": "Routine Checkup",
            "checkup_date": "2026-11-10",
            "provider_name": "Dr. Angelica Joy Cruz",
            "summary": "Healthy weight gain and development",
            "findings": "Normal cardiac and pulmonary exam."
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()["data"]
        self.assertEqual(data["checkup_type"], "Routine Checkup")

    def test_medical_history_crud(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        # Invalid entry_type
        res = self.client.post(f"/api/v1/children/{self.child_id}/medical-history", headers=headers, json={
            "entry_type": "unknown_type",
            "title": "Allergy to Penicillin"
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Create valid medical history
        res = self.client.post(f"/api/v1/children/{self.child_id}/medical-history", headers=headers, json={
            "entry_type": "allergy",
            "title": "Amoxicillin Rash",
            "description": "Mild cutaneous erythematous rash developed in infancy.",
            "onset_date": "2026-06-15"
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()["data"]
        self.assertEqual(data["entry_type"], "allergy")
        self.assertEqual(data["title"], "Amoxicillin Rash")

if __name__ == "__main__":
    unittest.main()
