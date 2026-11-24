import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tests.base import BaseTestCase, VALID_APPLICATION_ID

class AdminTestCase(BaseTestCase):
    def test_admin_dashboard_role_guard(self):
        # Non-admin rejected
        doc_token = self.generate_token(self.doctor_id, "doctor@hospital.com", role="doctor")
        res_doc = self.client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {doc_token}"})
        self.assertEqual(res_doc.status_code, 403)

        # Admin approved
        admin_token = self.generate_token(self.admin_id, "admin@littlecare.ph", role="admin")
        res_admin = self.client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {admin_token}"})
        self.assertEqual(res_admin.status_code, 200)
        data = res_admin.get_json()["data"]

        self.assertIn("stats", data)
        self.assertIn("pending_verifications", data)
        self.assertIn("consultations_trend", data)
        self.assertIn("recent_activity", data)
    def test_doctor_verification_workflow(self):
        admin_token = self.generate_token(
            self.admin_id,
            "admin@littlecare.ph",
            role="admin"
        )
        headers = {"Authorization": f"Bearer {admin_token}"}

        # Queue list
        res = self.client.get(
            "/api/v1/admin/verifications?status=pending",
            headers=headers
        )
        self.assertEqual(res.status_code, 200)
        self.assertGreater(len(res.get_json()["data"]), 0)

        # Approve
        res_appr = self.client.post(
            f"/api/v1/admin/verifications/{VALID_APPLICATION_ID}/approve",
            headers=headers,
            json={"confirm_credentials_reviewed": True}
        )
        self.assertEqual(res_appr.status_code, 200)
        self.assertEqual(res_appr.get_json()["data"]["status"], "approved")    


    def test_doctor_verification_rejection_workflow(self):

        print("REJECTION TEST IS RUNNING")
        print("MOCK APPLICATIONS:", self.mock_db.tables.get("doctor_verification_applications"))
        admin_token = self.generate_token(
            self.admin_id,
            "admin@littlecare.ph",
            role="admin"
        )
        headers = {"Authorization": f"Bearer {admin_token}"}

        # Reject without reason -> 400
        res_rej_fail = self.client.post(
            f"/api/v1/admin/verifications/{VALID_APPLICATION_ID}/reject",
            headers=headers,
            json={}
        )
        self.assertEqual(res_rej_fail.status_code, 400)
        self.assertEqual(
            res_rej_fail.get_json()["error"]["code"],
            "VALIDATION_ERROR"
        )

        print("EXPECTED APPLICATION ID:", VALID_APPLICATION_ID)
        print("MOCK APPLICATIONS:", self.mock_db.tables.get("doctor_verification_applications"))
        # Reject with reason -> 200
        res_rej = self.client.post(
            f"/api/v1/admin/verifications/{VALID_APPLICATION_ID}/reject",
            headers=headers,
            json={
                "reason": "PRC license verification document is expired or illegible"
            }
        )
        print("REJECTION STATUS:", res_rej.status_code)
        print("REJECTION RESPONSE:", res_rej.get_json())
        self.assertEqual(res_rej.status_code, 200)
        self.assertEqual(res_rej.get_json()["data"]["status"], "rejected")

    def test_user_management(self):
        admin_token = self.generate_token(self.admin_id, "admin@littlecare.ph", role="admin")
        headers = {"Authorization": f"Bearer {admin_token}"}

        # List users
        res_users = self.client.get("/api/v1/admin/users", headers=headers)
        self.assertEqual(res_users.status_code, 200)
        data = res_users.get_json()["data"]
        self.assertGreater(len(data), 0)
        self.assertIn("children_count", data[0])

        # Suspend user
        res_susp = self.client.post(f"/api/v1/admin/users/{self.parent_id}/suspend", headers=headers, json={
            "reason": "Suspicious login activity reported"
        })
        self.assertEqual(res_susp.status_code, 200)
        self.assertEqual(res_susp.get_json()["data"]["status"], "suspended")

        # Reactivate user
        res_react = self.client.post(f"/api/v1/admin/users/{self.parent_id}/reactivate", headers=headers)
        self.assertEqual(res_react.status_code, 200)
        self.assertEqual(res_react.get_json()["data"]["status"], "active")

    def test_admin_consultations_data_minimization(self):
        admin_token = self.generate_token(self.admin_id, "admin@littlecare.ph", role="admin")
        headers = {"Authorization": f"Bearer {admin_token}"}

        res = self.client.get("/api/v1/admin/consultations", headers=headers)
        self.assertEqual(res.status_code, 200)
        consults = res.get_json()["data"]

        # Ensure NO diagnoses or clinical notes exposed in admin consultation overview
        for c in consults:
            self.assertNotIn("diagnosis", c)
            self.assertNotIn("clinical_notes", c)
            self.assertNotIn("recommendations", c)
            self.assertIn("mode", c)
            self.assertIn("status", c)

if __name__ == "__main__":
    unittest.main()
