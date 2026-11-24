import unittest
from datetime import date, timedelta
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.routes.growth import calculate_who_z_and_percentile
from tests.base import BaseTestCase

class GrowthAndVaccinesTestCase(BaseTestCase):
    def test_who_z_score_and_percentile_math(self):
        # Median value (y = M) -> z should be approximately 0.0, percentile 50.0%
        z, pctl = calculate_who_z_and_percentile(7.9, 0.0147, 7.9, 0.10)
        self.assertEqual(z, 0.0)
        self.assertEqual(pctl, 50.0)

    def test_log_growth_measurement_validation(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        # Future measurement date
        future_date = (date.today() + timedelta(days=2)).isoformat()
        res = self.client.post(f"/api/v1/children/{self.child_id}/growth", headers=headers, json={
            "measured_on": future_date,
            "weight_kg": 7.5
        })
        self.assertEqual(res.status_code, 400)
        self.assertIn("future", res.get_json()["error"]["message"])

        # Implausible weight (e.g. 150 kg for an infant)
        res = self.client.post(f"/api/v1/children/{self.child_id}/growth", headers=headers, json={
            "measured_on": "2026-11-10",
            "weight_kg": 150.0
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Successful log
        res = self.client.post(f"/api/v1/children/{self.child_id}/growth", headers=headers, json={
            "measured_on": "2026-11-10",
            "weight_kg": 8.0,
            "length_cm": 69.0,
            "head_circ_cm": 43.0,
            "notes": "Healthy active infant"
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()["data"]
        self.assertEqual(data["weight_kg"], 8.0)
        self.assertEqual(data["length_cm"], 69.0)
        self.assertEqual(data["bmi"], 16.8)

    def test_growth_percentiles_curves(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        res = self.client.get(f"/api/v1/children/{self.child_id}/growth/percentiles?indicator=weight_for_age", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]

        self.assertIn("curves", data)
        self.assertIn("measured_points", data)
        self.assertGreater(len(data["curves"]), 0)
        first_curve_point = data["curves"][0]
        self.assertIn("p50", first_curve_point)
        self.assertIn("p3", first_curve_point)
        self.assertIn("p97", first_curve_point)

    def test_vaccine_schedule(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        res = self.client.get("/api/v1/vaccines/schedule", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertGreater(len(data), 0)
        codes = [item["code"] for item in data]
        self.assertIn("BCG", codes)
        self.assertIn("PENTA", codes)

    def test_child_immunizations_history(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        res = self.client.get(f"/api/v1/children/{self.child_id}/immunizations", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertGreater(len(data), 0)

        # Check status values
        statuses = [d["status"] for d in data]
        self.assertTrue(any(s in ["given", "due", "overdue", "upcoming"] for s in statuses))

    def test_log_vaccine_dose(self):
        # Parent log
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        res = self.client.post(f"/api/v1/children/{self.child_id}/immunizations",
            headers={"Authorization": f"Bearer {parent_token}"},
            json={
                "vaccine_id": 3,
                "dose_number": 3,
                "administered_on": "2026-11-14",
                "facility": "Health Center",
                "batch_label": "6-Month Vaccines"
            }
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.get_json()["data"]["verified_by_doctor"], False)

        # Doctor log
        doc_token = self.generate_token(self.doctor_id, "dr.santos@hospital.com", role="doctor")
        res_doc = self.client.post(f"/api/v1/children/{self.child_id}/immunizations",
            headers={"Authorization": f"Bearer {doc_token}"},
            json={
                "vaccine_id": 1,
                "dose_number": 1,
                "administered_on": "2026-03-02",
                "facility": "St. Luke's Medical Center"
            }
        )
        self.assertEqual(res_doc.status_code, 201)
        self.assertEqual(res_doc.get_json()["data"]["verified_by_doctor"], True)

if __name__ == "__main__":
    unittest.main()
