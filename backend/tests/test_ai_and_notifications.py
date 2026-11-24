import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.routes.ai_assistant import detect_pediatric_emergency
from tests.base import BaseTestCase, VALID_NOTIFICATION_ID

class AIAndNotificationsTestCase(BaseTestCase):
    def test_emergency_red_flag_detection(self):
        # Critical symptoms -> True (FR-AI-04)
        self.assertTrue(detect_pediatric_emergency("My baby is having a seizure and won't wake up"))
        self.assertTrue(detect_pediatric_emergency("Infant has severe difficulty breathing and blue lips"))
        self.assertTrue(detect_pediatric_emergency("Child is unresponsive with sunken fontanelle"))

        # Routine questions -> False
        self.assertFalse(detect_pediatric_emergency("What vaccines are due at 6 months?"))
        self.assertFalse(detect_pediatric_emergency("How much weight should a 2 month old gain?"))

    def test_ai_conversations_flow(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        # Create session
        res_conv = self.client.post("/api/v1/ai/conversations", headers=headers, json={
            "title": "Vaccination Consultation"
        })
        self.assertEqual(res_conv.status_code, 201)
        conv_id = res_conv.get_json()["data"]["id"]

        # Empty message validation
        res_empty = self.client.post(f"/api/v1/ai/conversations/{conv_id}/messages", headers=headers, json={
            "content": "   "
        })
        self.assertEqual(res_empty.status_code, 400)
        self.assertEqual(res_empty.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Standard question -> regular guidance + disclaimer
        res_msg = self.client.post(f"/api/v1/ai/conversations/{conv_id}/messages", headers=headers, json={
            "content": "When is the MMR vaccine given?"
        })
        self.assertEqual(res_msg.status_code, 201)
        data = res_msg.get_json()["data"]
        self.assertIn("MMR", data["content"])
        self.assertIn("Medical Disclaimer", data["content"])
        self.assertFalse(data["safety_flags"]["emergency_detected"])
        self.assertTrue(data["suggest_booking"])

        # Emergency question -> immediate urgent care escalation
        res_emerg = self.client.post(f"/api/v1/ai/conversations/{conv_id}/messages", headers=headers, json={
            "content": "My baby has difficulty breathing and cannot wake up"
        })
        self.assertEqual(res_emerg.status_code, 201)
        data_emerg = res_emerg.get_json()["data"]
        self.assertTrue(data_emerg["safety_flags"]["emergency_detected"])
        self.assertIn("URGENT MEDICAL ATTENTION", data_emerg["content"])

        # Delete conversation
        res_del = self.client.delete(f"/api/v1/ai/conversations/{conv_id}", headers=headers)
        self.assertEqual(res_del.status_code, 200)

    def test_notifications_endpoints(self):
        parent_token = self.generate_token(self.parent_id, "parent@example.com", role="parent")
        headers = {"Authorization": f"Bearer {parent_token}"}

        # List notifications
        res = self.client.get("/api/v1/notifications", headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        meta = res.get_json()["meta"]
        self.assertGreater(len(data), 0)
        self.assertIn("unread_count", meta)

        # Mark single read
        res_read = self.client.post(f"/api/v1/notifications/{VALID_NOTIFICATION_ID}/read", headers=headers)
        self.assertEqual(res_read.status_code, 200)

        # Mark all read
        res_read_all = self.client.post("/api/v1/notifications/read-all", headers=headers)
        self.assertEqual(res_read_all.status_code, 200)

if __name__ == "__main__":
    unittest.main()
