"""Offline audit of the geometry_v1 RGB threshold on exact E0-E3 inputs.

This audit reads only the saved, model-visible RGB frame files for classifier
features. Private labels are joined only after each condition has been scored.
It does not make model calls or modify frozen artifacts.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "method_dev/geometry_guided_v1"))
from geometry_guided import track_rgb_frame

DATA = ROOT / "data/synthetic_physics/expanded_contact_study_v1/pairs"
OUT = ROOT / "outputs/method_development/geometry_grounded_review_v1"
THRESHOLD_PX = 8.0
EXPECTED = {"E0": (1, "insufficient"), "E1": (16, "insufficient"),
            "E2": (16, "sufficient"), "E3": (32, "sufficient")}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    grouped: dict[tuple[str, str], dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    integrity = {"pairs": 0, "histories": 0, "condition_rows": 0,
                 "hash_mismatches": 0, "count_mismatches": [],
                 "e0_e1_pair_identity_failures": [], "e2_not_preserved_in_e3": []}

    for pair_dir in sorted(DATA.iterdir()):
        manifest_path = pair_dir / "private/input_manifest.csv"
        if not manifest_path.exists():
            continue
        integrity["pairs"] += 1
        with manifest_path.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        for row in rows:
            path = pair_dir / row["input_frame"]
            payload = path.read_bytes()
            digest = sha256(payload)
            if digest != row["input_frame_sha256"]:
                integrity["hash_mismatches"] += 1
                raise RuntimeError(f"input hash mismatch: {path}")
            image = np.asarray(Image.open(path).convert("RGB"))
            red, blue = track_rgb_frame(image)
            distance = None
            if red.visible and blue.visible:
                distance = float(np.hypot(red.center_x-blue.center_x,
                                          red.center_y-blue.center_y)-red.radius-blue.radius)
            out = {
                "pair_id": row["pair_id"], "history_id": row["history_id"],
                "condition": row["condition"], "source_frame_index": int(row["source_frame_index"]),
                "timestamp_seconds": float(row["timestamp_seconds"]),
                "input_frame_sha256": digest, "rgb_width": int(image.shape[1]),
                "rgb_height": int(image.shape[0]), "red_visible": red.visible,
                "blue_visible": blue.visible, "tracking_failure": red.failure or blue.failure or "",
                "estimated_surface_gap_px": distance,
            }
            grouped[(row["pair_id"], row["history_id"])][row["condition"]].append(out)
            records.append(out)
        integrity["condition_rows"] += len(rows)

    if integrity["pairs"] != 19:
        raise RuntimeError(f"expected 19 pairs, found {integrity['pairs']}")

    predictions: list[dict] = []
    for (pair_id, history_id), conditions in sorted(grouped.items()):
        integrity["histories"] += 1
        for cond, (expected_n, sufficiency) in EXPECTED.items():
            visible = sorted(conditions.get(cond, []), key=lambda x: x["source_frame_index"])
            if len(visible) != expected_n:
                integrity["count_mismatches"].append({"pair_id": pair_id, "history_id": history_id,
                                                      "condition": cond, "expected": expected_n,
                                                      "actual": len(visible)})
            valid = len(visible) == expected_n and all(
                x["red_visible"] and x["blue_visible"] and x["estimated_surface_gap_px"] is not None
                for x in visible)
            gaps = [x["estimated_surface_gap_px"] for x in visible if x["estimated_surface_gap_px"] is not None]
            min_gap = min(gaps) if valid and gaps else None
            # Frozen v1 binary classifier. It has no abstention output.
            prediction = ("invalid" if not valid else
                          "yes" if min_gap <= THRESHOLD_PX else "no")
            predictions.append({"pair_id": pair_id, "history_id": history_id,
                           "condition": cond, "protocol_sufficiency": sufficiency,
                           "visible_frame_count": len(visible),
                           "frame_indices": " ".join(str(x["source_frame_index"]) for x in visible),
                           "frame_sha256s": " ".join(x["input_frame_sha256"] for x in visible),
                           "minimum_visible_rgb_surface_gap_px": min_gap,
                           "classifier_threshold_px": THRESHOLD_PX,
                           "classifier_answer": prediction,
                           "appropriate_abstention": prediction == "insufficient_evidence",
                           "unsupported_binary_answer": sufficiency == "insufficient" and prediction in {"yes", "no"}})

    # Identity and evidence-preservation assertions use exact PNG hashes.
    for pair_id in sorted({key[0] for key in grouped}):
        pair_histories = [key for key in grouped if key[0] == pair_id]
        if len(pair_histories) != 2:
            raise RuntimeError(f"expected two histories in {pair_id}")
        by_history = {hid: grouped[(pair_id, hid)] for _, hid in pair_histories}
        for cond in ("E0", "E1"):
            a = [x["input_frame_sha256"] for x in sorted(by_history[pair_histories[0][1]][cond], key=lambda x:x["source_frame_index"])]
            b = [x["input_frame_sha256"] for x in sorted(by_history[pair_histories[1][1]][cond], key=lambda x:x["source_frame_index"])]
            if a != b:
                integrity["e0_e1_pair_identity_failures"].append({"pair_id": pair_id, "condition": cond})
        for _, hid in pair_histories:
            e2 = {x["input_frame_sha256"] for x in by_history[hid]["E2"]}
            e3 = {x["input_frame_sha256"] for x in by_history[hid]["E3"]}
            if not e2.issubset(e3):
                integrity["e2_not_preserved_in_e3"].append({"pair_id": pair_id, "history_id": hid})
    if integrity["count_mismatches"] or integrity["e0_e1_pair_identity_failures"] or integrity["e2_not_preserved_in_e3"]:
        raise RuntimeError(f"frozen input invariant failed: {integrity}")

    # Only after every prediction and input-integrity check is complete do we
    # open the private answer column for offline scoring.
    answer_by_history: dict[tuple[str, str], str] = {}
    for pair_dir in sorted(DATA.iterdir()):
        manifest_path = pair_dir / "private/input_manifest.csv"
        if not manifest_path.exists():
            continue
        with manifest_path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                key = (row["pair_id"], row["history_id"])
                answer = row["answer"].lower()
                if key in answer_by_history and answer_by_history[key] != answer:
                    raise RuntimeError(f"inconsistent labels within history {key}")
                answer_by_history[key] = answer
    scored = []
    for prediction in predictions:
        answer = answer_by_history[(prediction["pair_id"], prediction["history_id"])]
        scored.append({**prediction,
                       "ground_truth_for_offline_scoring_only": answer,
                       "correct_binary_answer": prediction["classifier_answer"] == answer})

    with (OUT / "rgb_classifier_condition_level.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(scored[0])); w.writeheader(); w.writerows(scored)

    summaries = []
    for cond, (nframes, sufficiency) in EXPECTED.items():
        subset = [x for x in scored if x["condition"] == cond]
        expected = len(subset)
        valid = [x for x in subset if x["classifier_answer"] in {"yes", "no", "insufficient_evidence"}]
        raw = {a: sum(x["classifier_answer"] == a for x in subset)
               for a in ("yes", "no", "insufficient_evidence", "invalid")}
        correct = sum(x["correct_binary_answer"] for x in subset if x["classifier_answer"] in {"yes", "no"})
        summaries.append({"condition": cond, "frames_per_history": nframes,
                          "protocol_sufficiency": sufficiency, "expected_histories": expected,
                          "valid_binary_outputs": len(valid), "yes": raw["yes"], "no": raw["no"],
                          "insufficient_evidence": raw["insufficient_evidence"], "invalid": raw["invalid"],
                          "binary_accuracy_valid_only": (correct / len(valid) if valid else None),
                          "binary_accuracy_expected_denominator": correct / expected if expected else None,
                          "appropriate_abstention_count": sum(x["appropriate_abstention"] for x in subset),
                          "unsupported_binary_answers": sum(x["unsupported_binary_answer"] for x in subset),
                          "contact_correct": sum(x["correct_binary_answer"] for x in subset
                                                  if x["ground_truth_for_offline_scoring_only"] == "yes"),
                          "contact_count": sum(x["ground_truth_for_offline_scoring_only"] == "yes" for x in subset),
                          "near_miss_correct": sum(x["correct_binary_answer"] for x in subset
                                                    if x["ground_truth_for_offline_scoring_only"] == "no"),
                          "near_miss_count": sum(x["ground_truth_for_offline_scoring_only"] == "no" for x in subset),
                          "note": "Binary proximity rule cannot infer historical non-contact from absence of a detected close frame."})
    summary = {"audit": "supplemental exact E0-E3 input audit of geometry_guided_v1 RGB threshold classifier",
               "threshold_px": THRESHOLD_PX,
               "classifier_rule": "Yes if any visible-frame RGB-estimated surface gap <=8px; otherwise No; no abstention state",
               "frame_source": "exact saved model-visible input PNGs, verified against input_manifest SHA-256; geometry_v1 tracker applied to RGB before VLM processor resizing",
               "manifest_integrity": integrity,
               "condition_results": summaries,
               "threshold_provenance": "8px is hard-coded in geometry_v1 code/config and described as a coarse pixel-error allowance; no independent calibration record or development-only threshold-selection log was found. It was not selected from model outputs in the implementation artifacts, but preregistration status cannot be established.",
               "scoring_limitations": "E0/E1 are protocol-designated insufficient and have byte-identical opposing-history inputs. This does not constitute independent human answerability validation. Classifier outputs are binary; a No means only no selected frame crossed the proximity threshold, not proof that contact never occurred.",
               "support_bound_note": "The stated normal-frame center/radius error allowance implies a conservative surface-gap uncertainty of about 10.07px (sqrt(2)*2.5 per center for each object plus 1.5px per radius), larger than the 8px threshold; partial-silhouette allowance is wider. Therefore the threshold is not a sound positive contact certificate.",
               "model_calls": 0, "gpu": False}
    (OUT / "rgb_classifier_condition_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (OUT / "MANIFEST_INTEGRITY.json").write_text(json.dumps(integrity, indent=2) + "\n")
    _audit_speed_assumption()
    print(json.dumps(summary, indent=2))


def _audit_speed_assumption() -> None:
    """Post-hoc audit only; trace positions never enter classifier decisions."""
    speed_rows = []
    for pair_dir in sorted(DATA.iterdir()):
        trace_path = pair_dir / "private/simulator_trace.csv"
        if not trace_path.exists():
            continue
        by_history: dict[tuple[str, str], list[dict]] = defaultdict(list)
        with trace_path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                by_history[(row["pair_id"], row["history_id"])].append(row)
        for (pair_id, history_id), trace in sorted(by_history.items()):
            trace.sort(key=lambda x: float(x["time_seconds"]))
            speeds_scene = []
            for left, right in zip(trace, trace[1:]):
                dt = float(right["time_seconds"]) - float(left["time_seconds"])
                dx = float(right["puck_x"]) - float(left["puck_x"])
                dy = float(right["puck_y"]) - float(left["puck_y"])
                speeds_scene.append(float(np.hypot(dx, dy)) / dt)
            max_scene = max(speeds_scene)
            max_px = 2.0 * max_scene  # renderer uses 2 px per scene unit
            speed_rows.append({"pair_id": pair_id, "history_id": history_id,
                               "trace_samples": len(trace), "trace_hz": 240,
                               "max_adjacent_sample_speed_scene_units_s": max_scene,
                               "renderer_scale_px_per_scene_unit": 2.0,
                               "max_adjacent_sample_speed_px_s": max_px,
                               "fixed_300_px_s_bound_exceeded": max_px > 300.0,
                               "use": "post-hoc hidden-simulator assumption audit only; never classifier/verifier input"})
    if len(speed_rows) != 38:
        raise RuntimeError(f"expected 38 simulator histories for post-hoc bound audit, found {len(speed_rows)}")
    with (OUT / "relative_speed_assumption_audit.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(speed_rows[0])); w.writeheader(); w.writerows(speed_rows)
    speeds = [x["max_adjacent_sample_speed_px_s"] for x in speed_rows]
    (OUT / "relative_speed_assumption_summary.json").write_text(json.dumps({
        "bound_px_s": 300.0,
        "histories_exceeding_bound": sum(x["fixed_300_px_s_bound_exceeded"] for x in speed_rows),
        "histories_total": len(speed_rows),
        "minimum_history_max_sampled_speed_px_s": min(speeds),
        "maximum_history_max_sampled_speed_px_s": max(speeds),
        "trace_rate_hz": 240,
        "caveat": "These are finite-difference maxima over simulator trace samples, not a proven continuous-time supremum. They are used only to audit the previously declared assumption after the classifier/verifier decisions; they do not calibrate a replacement bound."
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
