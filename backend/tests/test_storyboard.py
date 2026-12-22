import unittest

from pydantic import ValidationError

from agents.script_agent import create_local_storyboard
from services.storyboard import VideoRequest, normalize_storyboard


class StoryboardTests(unittest.TestCase):
    def test_microchip_storyboard_has_valid_scene_timing(self):
        request = VideoRequest(topic="How does a microchip work?", duration=45)
        raw = create_local_storyboard(request.topic, request.duration, request.language, request.style)
        storyboard = normalize_storyboard(raw, request)

        self.assertEqual(storyboard.total_duration, 45)
        self.assertEqual(len(storyboard.scenes), 7)
        self.assertEqual(storyboard.scenes[0].duration_seconds, 6)
        self.assertEqual(storyboard.scenes[0].visual_type, "device")
        self.assertEqual(
            [scene.visual_type for scene in storyboard.scenes],
            ["device", "transformation", "crystal", "transistor", "circuit", "binary", "chip"],
        )
        self.assertTrue(all(scene.visual_plan.subject and scene.visual_plan.composition for scene in storyboard.scenes))
        self.assertTrue(all(scene.narration and scene.visual_description for scene in storyboard.scenes))

    def test_generated_scene_metadata_is_sanitized_and_mapped(self):
        request = VideoRequest(topic="How does a logic gate work?", duration=30)
        raw = {
            "title": "Processor basics",
            "scenes": [
                {
                    "title": "Binary data",
                    "duration_seconds": 7,
                    "narration": "Bits use two distinguishable states.",
                    "visual_description": "Ones and zeroes travel over a circuit.",
                },
                {
                    "title": "Switches",
                    "duration_seconds": 8,
                    "narration": "A transistor works as a tiny switch.",
                    "visual_description": "A gate opens and closes.",
                },
            ],
        }
        storyboard = normalize_storyboard(raw, request)

        self.assertEqual(sum(scene.duration_seconds for scene in storyboard.scenes), 30)
        self.assertEqual(storyboard.scenes[0].visual_type, "binary")
        self.assertEqual(storyboard.scenes[1].visual_type, "transistor")

    def test_video_request_rejects_duration_outside_limits(self):
        with self.assertRaises(ValidationError):
            VideoRequest(topic="A valid topic", duration=91)


if __name__ == "__main__":
    unittest.main()
