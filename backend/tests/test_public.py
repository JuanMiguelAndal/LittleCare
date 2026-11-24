import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.config import Config

class TestConfig(Config):
    TESTING = True

class PublicEndpointsTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

    def test_health_endpoint(self):
        res = self.client.get("/api/v1/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["data"]["status"], "healthy")
        self.assertEqual(data["data"]["service"], "LittleCare API")

    def test_public_specialties(self):
        res = self.client.get("/api/v1/public/specialties")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("data", data)
        self.assertGreater(len(data["data"]), 0)
        first_specialty = data["data"][0]
        self.assertIn("name", first_specialty)
        self.assertIn("id", first_specialty)

    def test_public_doctors_listing(self):
        res = self.client.get("/api/v1/public/doctors")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("data", data)
        self.assertIn("meta", data)
        self.assertEqual(data["meta"]["page"], 1)

        # Specialty filter test
        res_filter = self.client.get("/api/v1/public/doctors?specialty_id=1")
        self.assertEqual(res_filter.status_code, 200)

        # Name search filter test
        res_search = self.client.get("/api/v1/public/doctors?q=Santos")
        self.assertEqual(res_search.status_code, 200)
        docs = res_search.get_json()["data"]
        self.assertTrue(all("santos" in d["name"].lower() for d in docs))

    def test_contact_form_validation(self):
        # Missing fields
        res = self.client.post("/api/v1/public/contact", json={
            "full_name": "Juan Dela Cruz"
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Invalid email
        res = self.client.post("/api/v1/public/contact", json={
            "full_name": "Juan Dela Cruz",
            "email": "invalid-email-string",
            "subject": "Help",
            "message": "Need assistance"
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Valid submission
        res = self.client.post("/api/v1/public/contact", json={
            "full_name": "Juan Dela Cruz",
            "email": "juan@example.com",
            "subject": "Inquiry about consultations",
            "message": "Hello, I would like to ask about vaccination scheduling."
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertEqual(data["data"]["status"], "received")

    def test_legal_documents(self):
        # Privacy policy
        res = self.client.get("/api/v1/public/legal/privacy")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["data"]["document"], "privacy_policy")

        # Terms of service
        res = self.client.get("/api/v1/public/legal/terms")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["data"]["document"], "terms_of_service")

        # Invalid document type
        res = self.client.get("/api/v1/public/legal/nonexistent")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.get_json()["error"]["code"], "NOT_FOUND")

if __name__ == "__main__":
    unittest.main()
