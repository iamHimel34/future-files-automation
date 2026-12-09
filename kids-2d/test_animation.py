from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from animate import build_svg, camera_pose, character_pose, shot_for_time


class AnimationContractTests(unittest.TestCase):
    def test_shot_timeline_has_three_distinct_compositions(self):
        self.assertEqual(shot_for_time(0.5), "wide_shop")
        self.assertEqual(shot_for_time(5.0), "two_shot")
        self.assertEqual(shot_for_time(10.0), "close_up")

    def test_dialogue_opens_only_the_active_speakers_mouth(self):
        timeline = [
            {"speaker": "boy", "start": 1.0, "end": 2.4},
            {"speaker": "shopkeeper", "start": 3.0, "end": 4.2},
        ]
        self.assertEqual(character_pose("boy", 1.6, timeline)["mouth"], "open")
        self.assertEqual(character_pose("shopkeeper", 1.6, timeline)["mouth"], "closed")
        self.assertEqual(character_pose("shopkeeper", 3.5, timeline)["mouth"], "open")
        self.assertEqual(character_pose("boy", 5.0, timeline)["mouth"], "closed")

    def test_rig_pose_changes_over_time(self):
        timeline = [{"speaker": "boy", "start": 0.5, "end": 2.5}]
        early = character_pose("boy", 0.8, timeline)
        later = character_pose("boy", 2.0, timeline)
        self.assertIn("arm_angle", early)
        self.assertNotEqual(early["arm_angle"], later["arm_angle"])

    def test_svg_has_landscape_dimensions_and_real_vector_scene(self):
        svg = build_svg(2.0, [{"speaker": "boy", "start": 1.0, "end": 3.0}])
        self.assertIn('width="1280"', svg)
        self.assertIn('height="720"', svg)
        self.assertIn("<svg", svg)
        self.assertIn("দোকান", svg)
        self.assertIn("boy-mouth", svg)

    def test_camera_moves_within_each_shot(self):
        self.assertNotEqual(camera_pose(0.5)["zoom"], camera_pose(3.5)["zoom"])
        self.assertNotEqual(camera_pose(9.0)["zoom"], camera_pose(13.0)["zoom"])

    def test_closeup_keeps_animating_after_twelve_seconds(self):
        timeline = [{"speaker": "shopkeeper", "start": 9.0, "end": 13.0}]
        first = build_svg(12.2, timeline)
        later = build_svg(13.2, timeline)
        self.assertNotEqual(first, later)
        self.assertIn('data-shot="close_up"', later)

    def test_time_outside_episode_is_clamped_to_valid_scene(self):
        self.assertEqual(shot_for_time(-2.0), "wide_shop")
        self.assertEqual(shot_for_time(999.0), "close_up")


if __name__ == "__main__":
    unittest.main()
