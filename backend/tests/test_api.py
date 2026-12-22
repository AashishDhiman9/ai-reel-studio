import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
from services import storage


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app.app)

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "healthy")

    def test_script_endpoint_uses_offline_fallback(self):
        with patch.object(app, "generate_script", side_effect=RuntimeError("offline test")):
            response = self.client.post(
                "/api/generate-script",
                json={"topic": "How does a microchip work?", "duration": 45},
            )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["generation_mode"], "local-fallback")
        self.assertEqual(body["storyboard"]["total_duration"], 45)
        self.assertEqual(len(body["storyboard"]["scenes"]), 7)
        self.assertEqual(
            [scene["visual_type"] for scene in body["storyboard"]["scenes"]],
            ["device", "transformation", "crystal", "transistor", "circuit", "binary", "chip"],
        )

    def test_failed_project_can_retry_without_requesting_gemini(self):
        project_id = "retry-test-01"
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.object(storage, "PROJECTS_DIR", Path(temporary_directory)):
                storage.create_project({
                    "id": project_id,
                    "topic": "How does a microchip work?",
                    "duration": 45,
                    "language": "English",
                    "style": "Isometric Tech",
                    "status": "failed",
                    "steps": [],
                })
                storyboard_path = storage.project_directory(project_id) / "storyboard.json"
                storyboard_path.write_text('{"title":"Saved draft","scenes":[]}', encoding="utf-8")

                with patch.object(app, "run_project_pipeline") as pipeline:
                    response = self.client.post(f"/api/projects/{project_id}/retry")

                self.assertEqual(response.status_code, 202)
                self.assertEqual(response.json()["ai_requests"], 0)
                pipeline.assert_called_once()



if __name__ == "__main__":
    unittest.main()
