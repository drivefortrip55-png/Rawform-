import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app, settings

class SmokeTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_frontend(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("RAW FORMS", r.text)

    def test_health_disables_providers_even_with_keys(self):
        with patch.object(settings, "enable_ai", False), patch.object(settings, "openai_api_key", "test"), patch.object(settings, "fashn_api_key", "test"):
            data = self.client.get("/api/health").json()
            self.assertEqual(data["status"], "ok")
            self.assertFalse(any(data["providers"].values()))
            self.assertEqual(self.client.get("/api/fashn/connection").status_code, 503)
            self.assertEqual(self.client.post("/api/v1/analyze", data={"consent":"true"}).status_code, 503)

    def test_consent_required(self):
        self.assertEqual(self.client.post("/api/v1/analyze", data={"consent":"false"}).status_code, 400)

if __name__ == "__main__":
    unittest.main()
