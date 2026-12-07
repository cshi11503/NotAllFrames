import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from geometry_guided import (geometry_guided_indices, minimum_distance_indices,
    motion_indices, seeded_random_indices, track_rgb_frame, track_video,
    uniform_indices)


class GeometryGuidedTests(unittest.TestCase):
    def synthetic_frame(self, red_x=100, red_y=80):
        frame=np.full((180,320,3),245,dtype=np.uint8)
        cv2.circle(frame,(red_x,red_y),14,(230,55,45),-1)
        cv2.circle(frame,(210,80),24,(55,105,165),-1)
        return frame

    def test_tracker_finds_two_colored_disks_and_distance(self):
        red,blue=track_rgb_frame(self.synthetic_frame())
        self.assertTrue(red.visible);self.assertTrue(blue.visible)
        self.assertAlmostEqual(red.center_x,100,delta=1)
        self.assertAlmostEqual(blue.center_x,210,delta=1)
        self.assertAlmostEqual(red.radius,14,delta=1)
        self.assertAlmostEqual(blue.radius,24,delta=1)
        track=track_video([self.synthetic_frame()]*20)
        self.assertAlmostEqual(track[0].surface_distance_px,72,delta=2)

    def test_missing_object_is_flagged(self):
        frame=np.full((180,320,3),245,dtype=np.uint8)
        red,blue=track_rgb_frame(frame)
        self.assertFalse(red.visible);self.assertFalse(blue.visible)
        with self.assertRaises(ValueError):
            geometry_guided_indices(track_video([frame]*20))

    def test_all_selectors_return_exact_unique_chronological_budget(self):
        frames=[]
        for i in range(180):
            x=int(80+190*abs(i-90)/90)
            frames.append(self.synthetic_frame(x,40))
        track=track_video(frames)
        methods=[uniform_indices(180),seeded_random_indices(180,seed=431),motion_indices(frames),
                 minimum_distance_indices(track),geometry_guided_indices(track)]
        for ids in methods:
            self.assertEqual(len(ids),16)
            self.assertEqual(len(set(ids)),16)
            self.assertEqual(ids,sorted(ids))

    def test_random_is_reproducible_and_distinct_from_uniform(self):
        self.assertEqual(seeded_random_indices(180,seed=10),seeded_random_indices(180,seed=10))
        self.assertNotEqual(seeded_random_indices(180,seed=10),uniform_indices(180))


if __name__=="__main__":
    unittest.main()
