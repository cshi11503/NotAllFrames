"""Freeze a four-pair, three-condition diagnostic manifest; performs no inference."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))
from geometry_guided import track_video  # noqa: E402
from structured_evidence import build_structured_observations, reasoning_prompt  # noqa: E402

DATA = ROOT / "data/synthetic_physics/expanded_contact_study_v1"
OUT = ROOT / "outputs/method_development/geometry_guided_v1/pilot_v1"
SELECTED_PAIRS = ["P005", "P006", "P007", "P008"]
CONDITIONS = ["visual_only", "geometry_only", "geometry_augmented"]
QUESTION = "During its pass around the blue bumper, does the red puck touch it?"
MODEL = {
    "model_id": "Qwen/Qwen2.5-VL-7B-Instruct",
    "revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5",
    "dtype": "bfloat16", "attention": "sdpa", "gpu_target": "NVIDIA H200",
    "max_new_tokens": 128, "temperature": "existing model default; no override",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pair_dirs = {}
    for directory in (DATA / "pairs").iterdir():
        metadata = json.loads((directory / "private/generation_manifest.json").read_text())
        pair_dirs[metadata["automated_eligibility"]["pair_id"]] = directory
    selection_rows = list(csv.DictReader((ROOT / "outputs/method_development/geometry_guided_v1/frame_selection_by_history.csv").open()))
    primary_path = ROOT / "outputs/expanded_primary_h200_20261205/raw_outputs.jsonl"
    cached_rows = [json.loads(line) for line in primary_path.open()]
    request_rows, scoring_key, baseline_rows = [], [], []
    for pair_id in SELECTED_PAIRS:
        pair = pair_dirs[pair_id]
        manifests = list(csv.DictReader((pair / "private/source_frame_manifest.csv").open()))
        for label in ("yes", "no"):
            sr = next(x for x in selection_rows if x["pair_id"] == pair_id and x["label"] == label and x["method"] == "geometry_guided")
            history_id = sr["history_id"]
            baseline_rows.append({"pair_id": pair_id, "history_id": history_id, "gold_label": label,
                                  "geometry_classifier_prediction": sr["geometry_only_prediction_tolerance_8px"],
                                  "selected_rgb_min_gap_px": float(sr["minimum_selected_rgb_surface_gap_px"])})
            indices = [int(x) for x in sr["selected_indices"].split()]
            source_class = "contact" if label == "yes" else "near_miss"
            paths = [pair / "private/source_frames" / source_class / f"frame_{i:06d}.png" for i in indices]
            if any(not p.is_file() for p in paths):
                raise FileNotFoundError(f"missing selected RGB source frame for {pair_id}/{history_id}")
            # Track RGB only; labels, trace, event window, and generation configuration are not opened here.
            source_frames = [np.asarray(Image.open(p).convert("RGB")) for p in
                             sorted((pair / "private/source_frames" / source_class).glob("frame_*.png"))]
            track = track_video(source_frames, 30.0)
            obs = build_structured_observations(track, indices, 30.0)
            frame_hashes = [sha(p) for p in paths]
            for condition in CONDITIONS:
                request_id = hashlib.sha256(f"geometry-guided-v1|{pair_id}|{history_id}|{condition}".encode()).hexdigest()[:24]
                prompt = reasoning_prompt(condition, QUESTION, None if condition == "visual_only" else obs)
                model_input = {
                    "question": QUESTION,
                    "prompt": prompt,
                    "frame_sha256": frame_hashes if condition != "geometry_only" else [],
                    "structured_observations": obs if condition != "visual_only" else None,
                }
                # Identity/grouping fields stay outside `model_input` and outside the prompt.
                request_rows.append({
                    "request_id": request_id, "pair_id": pair_id, "history_id_local_only": history_id,
                    "condition": condition, "frame_indices": indices if condition != "geometry_only" else [],
                    "frame_paths_local_only": [p.relative_to(ROOT).as_posix() for p in paths] if condition != "geometry_only" else [],
                    "frame_sha256": frame_hashes if condition != "geometry_only" else [],
                    "question": QUESTION, "prompt": prompt,
                    "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                    "model": MODEL, "max_new_tokens": MODEL["max_new_tokens"],
                    "model_input": model_input,
                    "inference_status": "NOT_RUN — awaiting explicit approval of frozen manifest and cost",
                })
                scoring_key.append({"request_id": request_id, "gold_label": label, "pair_id": pair_id,
                                    "history_id": history_id, "condition": condition})
    if len(request_rows) != 24:
        raise AssertionError(f"pilot request cap violated: {len(request_rows)}")

    # Reuse is permitted only for identical model, revision, prompt hash, and ordered frame bytes.
    for row in request_rows:
        row["compatible_cached_response"] = False
        if row["condition"] == "geometry_only":
            continue
        expected = row["frame_sha256"]
        for cached in cached_rows:
            cached_hashes = cached.get("ordered_frame_sha256", [])
            # Historical prompts are not re-materialized byte-for-byte in the preserved run;
            # no reuse is claimed unless the stored prompt hash and every input match exactly.
            if (cached.get("model_id") == MODEL["model_id"] and cached.get("model_revision") == MODEL["revision"]
                    and cached.get("prompt_sha256") == row["prompt_sha256"] and cached_hashes == expected):
                row["compatible_cached_response"] = True
                row["cached_answer"] = cached.get("answer")
                break

    manifest = {
        "protocol": "geometry_augmented_reasoning_diagnostic_v1",
        "status": "FROZEN_PRE-INFERENCE; no model requests executed",
        "pair_selection": SELECTED_PAIRS,
        "selection_rule": "First four lexicographic expansion-stage pair IDs P005–P008; chosen without looking at pilot-condition outputs.",
        "prior_exposure": "All four pairs and both histories per pair were previously included in the expanded Qwen primary experiment, offline geometry-guided sampling analysis, and researcher inspection. This is a diagnostic repeat on exposed cases, not held-out evidence.",
        "clip_count": 8, "pair_count": 4, "conditions_per_clip": CONDITIONS,
        "request_count_max": 24, "compatible_cached_requests": sum(r["compatible_cached_response"] for r in request_rows),
        "shared_question": QUESTION,
        "answer_schema": {"answer": ["Yes", "No", "Insufficient Evidence"], "confidence": "number 0..1", "observed_evidence": "array[string]", "missing_evidence": "array[string]", "requested_observation": "string|null"},
        "frame_rule": "Use exactly the frozen geometry_guided_v1 16 frame indices for each history for Visual-only and Geometry-augmented; Geometry-only receives observations at these same timestamps and no image bytes.",
        "metrics": ["accuracy by condition", "macro F1", "parser-valid rate", "response distribution", "positive accuracy", "negative accuracy", "matched answer-transition table per clip (A→B, A→C, B→C)", "pair-wise both-clips-correct count", "no geometric certification or inferential significance claim"],
        "offline_references": {"geometry_only_classifier": "contact if min selected RGB surface gap <=8 px; use same selected frames; exploratory, not a certificate", "constant_no": "always answer No"},
        "offline_reference_results": {
            "geometry_only_classifier_correct": sum(x["geometry_classifier_prediction"] == x["gold_label"] for x in baseline_rows),
            "geometry_only_classifier_total": len(baseline_rows),
            "constant_no_correct": sum(x["gold_label"] == "no" for x in baseline_rows),
            "constant_no_total": len(baseline_rows),
            "positive_clips": sum(x["gold_label"] == "yes" for x in baseline_rows),
            "negative_clips": sum(x["gold_label"] == "no" for x in baseline_rows),
            "note": "Descriptive baselines on previously exposed pilot clips; not model outputs or held-out estimates."
        },
        "stopping_criteria": "Pilot ends after exactly these 24 condition/clip cells (or fewer only if exact compatible archived response reuse is proved before execution). No retries; invalid responses remain invalid. Do not extend or tune on these pairs.",
        "model": MODEL,
        "estimated_cost_usd": {"linear_from_prior_152_request_run": round(24 * 7.37428 / 152, 5), "planning_range_including_startup": [1.5, 2.0], "basis": "Historical H200 run metered delta $7.37428 for 152 requests (about $0.04852/request); linear estimate is not provider quote or enforced cap. Planning range adds likely startup overhead and must be checked against current Modal billing before any run."},
        "requests": request_rows,
    }
    manifest_path = OUT / "pilot_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    (OUT / "private_scoring_key.json").write_text(json.dumps({"warning": "Keep separate from all model inputs.", "rows": scoring_key}, indent=2) + "\n")
    (OUT / "offline_reference_results.json").write_text(json.dumps(manifest["offline_reference_results"], indent=2) + "\n")
    (OUT / "pilot_manifest.sha256").write_text(sha(manifest_path) + "  pilot_manifest.json\n")
    print(json.dumps({"manifest": str(manifest_path.relative_to(ROOT)), "request_count": len(request_rows),
                      "compatible_cached_requests": manifest["compatible_cached_requests"],
                      "sha256": sha(manifest_path), "sample_geometry": request_rows[1]["model_input"]["structured_observations"][0]}, indent=2))


if __name__ == "__main__":
    main()
