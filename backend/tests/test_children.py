import unittest
from datetime import date, timedelta
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.routes.children import calculate_age_label
from tests.base import BaseTestCase, VALID_PARENT_ID, VALID_CHILD_ID, VALID_DOCTOR_ID

class ChildrenTestCase(BaseTestCase):
    def test_age_label_calculation(self):
        today = date.today()
        # 15 days old
        bdate_15d = today - timedelta(days=15)
        self.assertEqual(calculate_age_label(bdate_15d), "15 days")

        # ~8 months old (240 days)
        bdate_8m = today - timedelta(days=240)
        label = calculate_age_label(bdate_8m)
        self.assertIn("months", label)

        # ~3 years old (1100 days)
        bdate_3y = today - timedelta(days=1100)
        label_3y = calculate_age_label(bdate_3y)
        self.assertIn("years", label_3y)

    def test_list_children_requires_parent_role(self):
        # Without auth -> 401
        res = self.client.get("/api/v1/children")
        self.assertEqual(res.status_code, 401)

        # With doctor role -> 403
        doc_token = self.generate_token(self.doctor_id, "doctor@hospital.com", role="doctor")
        res_doc = self.client.get("/api/v1/children", headers={"Authorization": f"Bearer {doc_token}"})
        self.assertEqual(res_doc.status_code, 403)

        # With parent role -> 200
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        res_parent = self.client.get("/api/v1/children", headers={"Authorization": f"Bearer {parent_token}"})
        self.assertEqual(res_parent.status_code, 200)

    def test_create_child_validation(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        # Missing name
        res = self.client.post("/api/v1/children", headers=headers, json={
            "birth_date": "2026-01-01",
            "sex": "male"
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Future birth date
        future_date = (date.today() + timedelta(days=5)).isoformat()
        res = self.client.post("/api/v1/children", headers=headers, json={
            "first_name": "Baby",
            "birth_date": future_date,
            "sex": "male"
        })
        self.assertEqual(res.status_code, 400)
        self.assertIn("future", res.get_json()["error"]["message"])

        # Invalid sex
        res = self.client.post("/api/v1/children", headers=headers, json={
            "first_name": "Baby",
            "birth_date": "2026-01-01",
            "sex": "other"
        })
        self.assertEqual(res.status_code, 400)

        # Successful creation
        res = self.client.post("/api/v1/children", headers=headers, json={
            "first_name": "Baby Jian",
            "last_name": "Dela Cruz",
            "birth_date": "2026-03-02",
            "sex": "male",
            "birth_weight_kg": 3.4,
            "birth_length_cm": 50.0,
            "relationship": "mother"
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()["data"]
        self.assertEqual(data["first_name"], "Baby Jian")
        self.assertEqual(data["is_primary"], True)
        self.assertIn("age_label", data)

    def test_get_and_patch_child(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        # Get
        res = self.client.get(f"/api/v1/children/{self.child_id}", headers=headers)
        self.assertEqual(res.status_code, 200)

        # Patch
        res_patch = self.client.patch(f"/api/v1/children/{self.child_id}", headers=headers, json={
            "blood_type": "O+"
        })
        self.assertEqual(res_patch.status_code, 200)
        self.assertEqual(res_patch.get_json()["data"]["blood_type"], "O+")

    def test_archive_child(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        res = self.client.delete(f"/api/v1/children/{self.child_id}", headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertIn("archived successfully", res.get_json()["data"]["message"])

    def test_photo_upload_url(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        res = self.client.post(f"/api/v1/children/{self.child_id}/photo-upload-url", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertIn("upload_url", data)
        self.assertIn("storage_path", data)

if __name__ == "__main__":
    unittest.main()
