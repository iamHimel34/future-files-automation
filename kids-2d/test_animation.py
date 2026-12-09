from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from animate import build_svg, camera_pose, character_pose, shot_for_time


TIMELINE = [
    {"speaker": "boy", "beat": "request", "start": 0.5, "end": 4.2},
    {"speaker": "shopkeeper", "beat": "ask_money", "start": 4.8, "end": 8.1},
    {"speaker": "boy", "beat": "empty_pocket", "start": 8.5, "end": 10.8},
    {"speaker": "boy", "beat": "show_pocket", "start": 11.1, "end": 13.4},
    {"speaker": "shopkeeper", "beat": "reassure", "start": 13.8, "end": 16.0},
    {"speaker": "shopkeeper", "beat": "handover", "start": 16.4, "end": 20.6},
    {"speaker": "boy", "beat": "thanks", "start": 21.0, "end": 24.1},
    {"speaker": "shopkeeper", "beat": "goodbye", "start": 24.5, "end": 27.4},
]


class AnimationContractTests(unittest.TestCase):
    def test_six_camera_scenes_follow_story_beats(self):
        self.assertEqual(shot_for_time(1.0, TIMELINE), "wide_shop")
        self.assertEqual(shot_for_time(4.0, TIMELINE), "boy_closeup")
        self.assertEqual(shot_for_time(5.0, TIMELINE), "shopkeeper_closeup")
        self.assertEqual(shot_for_time(9.0, TIMELINE), "pocket_reveal")
        self.assertEqual(shot_for_time(18.0, TIMELINE), "handover_closeup")
        self.assertEqual(shot_for_time(22.0, TIMELINE), "goodbye_wide")

    def test_dialogue_opens_only_the_active_speakers_mouth(self):
        self.assertEqual(character_pose("boy", 2.0, TIMELINE)["mouth"], "open")
        self.assertEqual(character_pose("shopkeeper", 2.0, TIMELINE)["mouth"], "closed")
        self.assertEqual(character_pose("shopkeeper", 6.0, TIMELINE)["mouth"], "open")
        self.assertEqual(character_pose("boy", 26.0, TIMELINE)["mouth"], "closed")

    def test_story_actions_have_distinct_character_poses(self):
        boy_pocket = character_pose("boy", 12.0, TIMELINE)
        boy_walk = character_pose("boy", 0.9, TIMELINE)
        boy_wave = character_pose("boy", 22.0, TIMELINE)
        shopkeeper_wave = character_pose("shopkeeper", 26.0, TIMELINE)
        self.assertTrue(boy_pocket["show_pocket"])
        self.assertTrue(boy_walk["walk_amount"] > 0.2)
        self.assertTrue(boy_wave["wave"])
        self.assertTrue(shopkeeper_wave["wave"])
        self.assertNotEqual(boy_pocket["arm_angle"], boy_walk["arm_angle"])


    def test_closeup_zoom_preserves_subtitle_clearance(self):
        boy_close = camera_pose(4.0, TIMELINE)
        merchant_close = camera_pose(6.0, TIMELINE)
        pocket = camera_pose(12.0, TIMELINE)
        self.assertLessEqual(boy_close["zoom"], 1.18)
        self.assertLessEqual(merchant_close["zoom"], 1.18)
        self.assertLessEqual(pocket["zoom"], 1.06)

    def test_camera_moves_within_scenes(self):
        self.assertNotEqual(camera_pose(0.5, TIMELINE)["zoom"], camera_pose(2.5, TIMELINE)["zoom"])
        self.assertNotEqual(camera_pose(17.0, TIMELINE)["zoom"], camera_pose(20.0, TIMELINE)["zoom"])

    def test_handover_packet_and_receiving_arm_are_animated(self):
        before = build_svg(16.0, TIMELINE)
        during = build_svg(18.0, TIMELINE)
        after = build_svg(21.0, TIMELINE)
        self.assertNotIn('id="biscuit-packet"', before)
        self.assertIn('id="uncle-handover-arm"', during)
        self.assertIn('id="boy-receiving-arm"', after)
        self.assertIn('id="boy-held-biscuit"', after)

    def test_svg_has_landscape_dimensions_and_safe_subtitle_band(self):
        svg = build_svg(12.0, TIMELINE)
        self.assertIn('width="1280"', svg)
        self.assertIn('height="720"', svg)
        self.assertNotIn("মায়ের দোয়া দোকান", svg)
        self.assertIn('id="empty-pocket"', svg)
        self.assertIn('y="623"', svg)

    def test_episode_continues_to_final_dialogue(self):
        early = build_svg(25.0, TIMELINE)
        late = build_svg(27.0, TIMELINE)
        self.assertNotEqual(early, late)
        self.assertIn('data-shot="goodbye_wide"', late)


    def test_generated_episode_changes_location_and_action_pose(self):
        timeline = [
            {"speaker": "boy", "beat": "story_001", "start": 0.5, "end": 5.0,
             "scene": "road", "action": "walk", "text": "চলো যাই", "bubble": "চলো যাই"},
            {"speaker": "shopkeeper", "beat": "story_002", "start": 5.5, "end": 10.0,
             "scene": "garden", "action": "point", "text": "ওই গাছটি দেখো", "bubble": "ওই গাছটি"},
        ]
        self.assertEqual(shot_for_time(2.0, timeline), "wide_shop")
        self.assertEqual(shot_for_time(7.0, timeline), "shopkeeper_closeup")
        self.assertGreater(character_pose("boy", 2.0, timeline)["walk_amount"], 0.5)
        self.assertTrue(character_pose("shopkeeper", 7.0, timeline)["speaking"])
        road = build_svg(2.0, timeline)
        garden = build_svg(7.0, timeline)
        self.assertIn('id="scene-road"', road)
        self.assertIn('id="scene-garden"', garden)
        self.assertNotEqual(road, garden)


    def test_shop_counter_only_appears_in_the_shop_scene(self):
        shop = [{"speaker": "boy", "beat": "story_001", "start": 0.5, "end": 5.0,
                 "scene": "shop", "action": "talk", "text": "একটি কথা বলি আজ", "bubble": "একটি কথা"}]
        garden = [{"speaker": "boy", "beat": "story_001", "start": 0.5, "end": 5.0,
                   "scene": "garden", "action": "talk", "text": "একটি কথা বলি আজ", "bubble": "একটি কথা"}]
        self.assertIn('id="shop-counter"', build_svg(2.0, shop))
        self.assertNotIn('id="shop-counter"', build_svg(2.0, garden))
        self.assertIn('id="story-sapling"', build_svg(2.0, garden))


    def test_sapling_prop_reflects_clue_and_repair_story_acts(self):
        clue_timeline = [
            {"speaker": "boy", "beat": "story_001", "start": 0.5, "end": 5.0,
             "scene": "garden", "act": "clue_hunt", "action": "look",
             "text": "পাতাগুলো নুয়ে আছে", "bubble": "পাতা নুয়ে আছে"},
        ]
        repair_timeline = [
            {"speaker": "boy", "beat": "story_002", "start": 0.5, "end": 5.0,
             "scene": "school", "act": "teamwork", "action": "point",
             "text": "ফাটল মেরামত করছি", "bubble": "ফাটল মেরামত"},
        ]
        clue_frame = build_svg(2.0, clue_timeline)
        repair_frame = build_svg(2.0, repair_timeline)
        self.assertIn('id="sapling-crack"', clue_frame)
        self.assertNotIn('id="sapling-repair-patch"', clue_frame)
        self.assertIn('id="sapling-repair-patch"', repair_frame)
        self.assertNotIn('id="sapling-crack"', repair_frame)


    def test_generated_scene_and_camera_hold_during_dialogue_gaps(self):
        timeline = [
            {"speaker": "boy", "beat": "story_001", "start": 0.5, "end": 2.0,
             "scene": "garden", "act": "clue_hunt", "action": "point",
             "text": "পাতার দিকে দেখো", "bubble": "পাতা দেখো"},
            {"speaker": "shopkeeper", "beat": "story_002", "start": 2.5, "end": 4.5,
             "scene": "school", "act": "teamwork", "action": "talk",
             "text": "এবার কাজটি করি", "bubble": "কাজটি করি"},
        ]
        self.assertEqual(shot_for_time(1.8, timeline), "boy_closeup")
        self.assertEqual(shot_for_time(2.2, timeline), "boy_closeup")
        self.assertEqual(camera_pose(2.0, timeline), camera_pose(2.2, timeline))
        gap_frame = build_svg(2.2, timeline)
        self.assertIn('id="scene-garden"', gap_frame)
        self.assertNotIn('id="scene-shop"', gap_frame)
        self.assertIn('id="sapling-crack"', gap_frame)

    def test_time_outside_episode_is_clamped_to_last_story_scene(self):
        self.assertEqual(shot_for_time(-2.0, TIMELINE), "wide_shop")
        self.assertEqual(shot_for_time(999.0, TIMELINE), "goodbye_wide")


if __name__ == "__main__":
    unittest.main()
