"""Integration checks for the generated synthetic pair; offline only."""
import csv
import hashlib
import json
import unittest
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/synthetic_physics/initial_pair"
PACKETS = ROOT / "data/synthetic_physics/reviewer_packets"


def rows(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SyntheticContactIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = rows(DATA / "private/input_manifest.csv")
        cls.sources = rows(DATA / "private/source_frame_manifest.csv")
        cls.trace = rows(DATA / "private/simulator_trace.csv")
        cls.key = json.loads((DATA / "private/ground_truth_key.json").read_text())

    def test_generated_frame_counts_timestamps_and_equal_budget(self):
        for condition, count in (("E0", 1), ("E1", 16), ("E2", 16), ("E3", 32)):
            subsets = [r for r in self.inputs if r["condition"] == condition]
            self.assertEqual(len(subsets), count * 2)
            for hid in self.key["history_id_to_answer"]:
                group = [r for r in subsets if r["history_id"] == hid]
                self.assertEqual(len(group), count)
                self.assertEqual(len({r["source_frame_index"] for r in group}), count)
                self.assertEqual(len({r["timestamp_seconds"] for r in group}), count)
        e1 = [r for r in self.inputs if r["condition"] == "E1"]
        e2 = [r for r in self.inputs if r["condition"] == "E2"]
        self.assertEqual(len(e1), len(e2))

    def test_e0_e1_identical_and_e2_spans_event_window(self):
        histories = list(self.key["history_id_to_answer"])
        for condition in ("E0", "E1"):
            a = sorted((r for r in self.inputs if r["history_id"] == histories[0] and r["condition"] == condition), key=lambda r: int(r["source_frame_index"]))
            b = sorted((r for r in self.inputs if r["history_id"] == histories[1] and r["condition"] == condition), key=lambda r: int(r["source_frame_index"]))
            self.assertEqual([r["source_frame_index"] for r in a], [r["source_frame_index"] for r in b])
            self.assertEqual([r["input_frame_sha256"] for r in a], [r["input_frame_sha256"] for r in b])
        event_start, event_end = 2.4, 3.6
        e2 = [r for r in self.inputs if r["condition"] == "E2"]
        idx = sorted({int(r["source_frame_index"]) for r in e2})
        self.assertEqual(len(idx), 16)
        self.assertLessEqual(idx[0] / 30, event_start)
        self.assertGreaterEqual(idx[-1] / 30, event_end)
        self.assertEqual({r["source_frame_index"] for r in e2 if r["history_id"] == histories[0]},
                         {r["source_frame_index"] for r in e2 if r["history_id"] == histories[1]})

    def test_simulator_truth_opposes_and_clearance_is_verified(self):
        answers = list(self.key["history_id_to_answer"].values())
        self.assertEqual(set(answers), {"yes", "no"})
        for hid, answer in self.key["history_id_to_answer"].items():
            gaps = [float(r["signed_surface_gap_px"]) for r in self.trace if r["history_id"] == hid]
            contacts = [r for r in self.trace if r["history_id"] == hid and r["contact"] == "true"]
            if answer == "yes":
                self.assertGreaterEqual(len(contacts), 96)
            else:
                self.assertGreaterEqual(min(gaps), 24.0)
                self.assertEqual(contacts, [])

    def test_matched_initial_and_final_states(self):
        histories = list(self.key["history_id_to_answer"])
        source_by_history = {h: {int(r["source_frame_index"]): r for r in self.sources if r["history_id"] == h} for h in histories}
        for index in (0, 179):
            a, b = source_by_history[histories[0]][index], source_by_history[histories[1]][index]
            self.assertEqual((a["puck_x"], a["puck_y"]), (b["puck_x"], b["puck_y"]))
            self.assertEqual(a["source_frame_sha256"], b["source_frame_sha256"])

    def test_rendered_objects_are_in_frame_and_match_simulator_positions(self):
        selected = {0, 72, 90, 108, 179}
        for row in self.sources:
            index = int(row["source_frame_index"])
            if index not in selected:
                continue
            image = Image.open(DATA / "private/source_frames" /
                               ("contact" if row["answer"] == "yes" else "near_miss") /
                               f"frame_{index:06d}.png").convert("RGB")
            expected_x, expected_y = round(float(row["puck_x"]) * 2), round(float(row["puck_y"]) * 2)
            self.assertGreater(expected_x - 32, 0)
            self.assertLess(expected_x + 32, image.width - 1)
            self.assertGreater(expected_y - 32, 0)
            self.assertLess(expected_y + 32, image.height - 1)
            self.assertEqual(image.getpixel((expected_x, expected_y)), (202, 74, 64))

    def test_model_visible_names_strip_labels_and_private_annotations(self):
        visible = DATA / "model_visible/inputs"
        for path in visible.rglob("*"):
            if path.is_file():
                self.assertNotRegex(path.name.lower(), r"contact|near.?miss|yes|no|e[0-3]")
                self.assertNotIn("private", path.parts)
        for r in self.inputs:
            self.assertTrue((DATA / r["input_frame"]).is_file())
            self.assertRegex(r["input_frame_sha256"], r"^[0-9a-f]{64}$")

    def test_blinded_packets_do_not_contain_answer_or_condition_key(self):
        for reviewer in (1, 2):
            folder = PACKETS / f"reviewer_{reviewer}_stage1"
            page = (folder / "observations.html").read_text().lower()
            self.assertNotIn("contact history", page)
            self.assertNotIn("near_miss", page)
            self.assertNotIn("ground_truth", page)
            self.assertNotIn("event_opportunity", page)
            self.assertEqual(len(rows(folder / "response_sheet.csv")), 4)
            self.assertNotRegex(page, r"\be[0-3]\b")
            stage2 = (PACKETS / f"reviewer_{reviewer}_stage2_hold_until_lock/full_source.html").read_text().lower()
            self.assertNotIn("near_miss", stage2)
            self.assertNotIn("contact history", stage2)
            self.assertNotIn("2.4", stage2)
            self.assertNotIn("3.6", stage2)
            self.assertEqual(len(rows(PACKETS / f"reviewer_{reviewer}_stage2_hold_until_lock/stage2_response_sheet.csv")), 4)


if __name__ == "__main__":
    unittest.main()
