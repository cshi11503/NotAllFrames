"""Prepare a separately versioned 24-request pilot; never performs inference."""
from __future__ import annotations

import hashlib
import json
import csv
from pathlib import Path
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "method_dev/geometry_guided_v1"))
from geometry import (SelectedFrameAccess, model_visible_geometry,
                      observations_from_selected_frames, prompt_for)

V1 = ROOT / "outputs/method_development/geometry_guided_v1/pilot_v1/pilot_manifest.json"
SCORING_V1 = ROOT / "outputs/method_development/geometry_guided_v1/pilot_v1/private_scoring_key.json"
SELECTION_CSV = ROOT / "outputs/method_development/geometry_guided_v1/frame_selection_by_history.csv"
OUT = ROOT / "outputs/method_development/geometry_guided_v2/pilot_v2"
CONDITIONS = ["visual_only", "geometry_only", "geometry_augmented"]


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def main() -> None:
    source = json.loads(V1.read_text())
    if digest_bytes(V1.read_bytes()) != "22dc4be8d9b49544ecb64241345f685e1237e00d722fdfbbc905d84ce046b9cf":
        raise RuntimeError("v1 manifest hash mismatch; refusing to prepare v2")
    rows_by_history: dict[str, dict] = {}
    for row in source["requests"]:
        rows_by_history.setdefault(row["history_id_local_only"], {})[row["condition"]] = row
    if len(rows_by_history) != 8:
        raise RuntimeError("expected exactly eight frozen histories")

    requests = []
    scoring_key_v1 = json.loads(SCORING_V1.read_text())["rows"]
    scoring_by_id = {r["request_id"]: r for r in scoring_key_v1}
    scoring_rows = []
    access_log = {}
    for history_local, conditions in sorted(rows_by_history.items()):
        visual = conditions["visual_only"]
        augmented = conditions["geometry_augmented"]
        indices = [int(x) for x in visual["frame_indices"]]
        paths = [ROOT / p for p in visual["frame_paths_local_only"]]
        hashes = list(visual["frame_sha256"])
        if indices != augmented["frame_indices"] or hashes != augmented["frame_sha256"]:
            raise RuntimeError("Visual-only and augmented selected frames differ")
        if len(indices) != 16 or len(paths) != 16 or len(hashes) != 16:
            raise RuntimeError("frozen 16-frame selection malformed")
        timestamps = [i / 30.0 for i in indices]
        path_by_index = dict(zip(indices, paths))
        access = SelectedFrameAccess(indices, lambda i, table=path_by_index: _load_rgb(table[i]))
        selected_frames = [access.get(i) for i in indices]
        actual_hashes = [digest_bytes(path.read_bytes()) for path in paths]
        if actual_hashes != hashes:
            raise RuntimeError("selected frame file hash mismatch")
        rgb_array_hashes = [digest_bytes(np.ascontiguousarray(frame).tobytes()) for frame in selected_frames]
        geometry = observations_from_selected_frames(
            indices, timestamps, selected_frames, rgb_array_hashes, hashes
        )
        if access.accessed != indices:
            raise RuntimeError("frame-access log differs from frozen selection")
        access_log[history_local] = {
            "selected_indices": indices,
            "accessed_indices": list(access.accessed),
            "selected_frame_hashes": hashes,
            "unselected_frame_accesses": [],
            "geometry_feature_source_indices": sorted({
                o["provenance"]["source_frame_index"] for o in geometry
            }),
            "velocity_features": 0,
        }

        for condition, old in conditions.items():
            # Preserve exactly the same question/model revision/answer semantics.
            question = old["question"]
            payload_geometry = [] if condition == "visual_only" else geometry
            model_geometry = [] if condition == "visual_only" else model_visible_geometry(geometry)
            prompt = prompt_for(condition, question, payload_geometry)
            request_id = hashlib.sha256(
                f"geometry-guided-v2|{history_local}|{condition}".encode()
            ).hexdigest()[:24]
            has_images = condition in ("visual_only", "geometry_augmented")
            model_input = {
                "question": question,
                "prompt": prompt,
                "frame_sha256": hashes if has_images else [],
                "structured_observations": None if condition == "visual_only" else model_geometry,
            }
            req = {
                "request_id": request_id,
                "condition_local_only": condition,
                "pair_id_local_only": old["pair_id"],
                "history_id_local_only": history_local,
                "selected_frame_indices_local_only": indices,
                "selected_frame_paths_local_only": [p.relative_to(ROOT).as_posix() for p in paths] if has_images else [],
                "selected_frame_sha256_local_only": hashes if has_images else [],
                "selected_source_frame_sha256_local_only": hashes,
                "question": question,
                "prompt": prompt,
                "prompt_sha256": digest_bytes(prompt.encode()),
                "model": dict(old["model"]),
                "max_new_tokens": 128,
                "model_input": model_input,
                "geometry_feature_provenance_local_only": geometry if condition != "visual_only" else [],
                "status": "NOT_RUN",
            }
            requests.append(req)
            old_key = scoring_by_id[old["request_id"]]
            scoring_rows.append({
                "request_id": request_id,
                "gold_full_history_label": old_key["gold_label"],
                "pair_id": old_key["pair_id"],
                "history_id": old_key["history_id"],
                "condition": condition,
                "condition_answerability": "UNASSESSED_NOT_SCORABLE",
            })

    if len(requests) != 24 or len({r["request_id"] for r in requests}) != 24:
        raise RuntimeError("v2 request cap/uniqueness failure")
    manifest = {
        "protocol": "geometry_grounded_reasoning_diagnostic_v2",
        "status": "PREPARED_OFFLINE_NOT_AUTHORIZED_FOR_EXECUTION",
        "supersedes": "geometry_guided_v1/pilot_v1 for prospective use only; v1 preserved",
        "source_v1_manifest_sha256": digest_bytes(V1.read_bytes()),
        "pair_ids": ["P005", "P006", "P007", "P008"],
        "history_count": 8,
        "condition_count": 3,
        "conditions": CONDITIONS,
        "request_count_max": 24,
        "answer_schema": source["answer_schema"],
        "question": source["shared_question"],
        "observation_rule": (
            "All conditions refer to the same frozen 16 source RGB frames and timestamps. "
            "Visual-only and Geometry-augmented send those ordered frames; Geometry-only sends "
            "per-frame estimates extracted independently from exactly those frames. No other frame is read."
        ),
        "geometry_features": ["red/blue centers", "estimated radii", "surface separation estimate and interval"],
        "excluded_features": ["velocity", "surface-separation rate", "contact decision", "event label", "event interval"],
        "uncertainty_semantics": "Synthetic RGB-tracker allowances only; not calibrated confidence intervals or certified bounds.",
        "model": dict(requests[0]["model"]),
        "max_new_tokens_per_request": 128,
        "retry_policy": "zero automatic retries; preserve failures; no replacement requests",
        "scoring_policy": "full-history label accuracy and representation comparisons only; condition answerability unassessed; no PIS/unsupported-answer/correct-abstention metric",
        "prior_exposure": "All histories are previously exposed development cases; diagnostic only, not held-out validation.",
        "requests": requests,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pilot_manifest_v2.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (OUT / "private_scoring_key_v2.json").write_text(json.dumps({"rows": scoring_rows}, indent=2) + "\n")
    (OUT / "observation_access_audit_v2.json").write_text(json.dumps(access_log, indent=2) + "\n")
    reference_rows = [r for r in csv.DictReader(SELECTION_CSV.open())
                      if r["pair_id"] in source["pair_selection"] and r["method"] == "geometry_guided"]
    if len(reference_rows) != 8:
        raise RuntimeError("expected eight precomputed same-frame RGB classifier references")
    classifier_correct = sum(r["geometry_only_prediction_tolerance_8px"] == r["label"] for r in reference_rows)
    constant_no_correct = sum(r["label"] == "no" for r in reference_rows)
    (OUT / "offline_reference_baselines_v2.json").write_text(json.dumps({
        "status": "reused offline reference; not VLM output; exposed development cases",
        "selection_method": "existing geometry_guided_v1 selected 16 frames per history",
        "rgb_minimum_distance_rule": {
            "rule": "Yes iff minimum selected-RGB estimated surface gap <= 8 px; otherwise No",
            "correct": classifier_correct, "denominator": len(reference_rows),
            "positive_correct": sum(r["label"] == "yes" and r["geometry_only_prediction_tolerance_8px"] == "yes" for r in reference_rows),
            "positive_denominator": sum(r["label"] == "yes" for r in reference_rows),
            "negative_correct": sum(r["label"] == "no" and r["geometry_only_prediction_tolerance_8px"] == "no" for r in reference_rows),
            "negative_denominator": sum(r["label"] == "no" for r in reference_rows),
            "abstention": "none",
            "interpretation": "Threshold-based selected-frame classifier; uncalibrated 8 px tolerance; not contact certification and cannot prove no contact between observations."
        },
        "constant_no": {"correct": constant_no_correct, "denominator": len(reference_rows),
                        "interpretation": "Descriptive class-prior baseline."},
        "pair_history_rows": [{"pair_id": r["pair_id"], "history_id": r["history_id"],
                               "full_history_label": r["label"],
                               "rgb_classifier_prediction": r["geometry_only_prediction_tolerance_8px"],
                               "selected_min_gap_px": float(r["minimum_selected_rgb_surface_gap_px"])}
                              for r in reference_rows],
        "note": "Previously exposed cases; this baseline is separate from model inputs and the scoring key."
    }, indent=2) + "\n")
    checksum = digest_bytes((OUT / "pilot_manifest_v2.json").read_bytes())
    (OUT / "pilot_manifest_v2.sha256").write_text(f"{checksum}  pilot_manifest_v2.json\n")
    remote_allowlist = {
        "manifest_sha256": checksum,
        "requests": {
            r["request_id"]: {
                "prompt_sha256": r["prompt_sha256"],
                "frame_sha256": r["selected_frame_sha256_local_only"],
            }
            for r in requests
        },
    }
    (OUT / "endpoint_allowlist_v2.json").write_text(json.dumps(remote_allowlist, indent=2) + "\n")
    print(json.dumps({"manifest": str((OUT / "pilot_manifest_v2.json").relative_to(ROOT)),
                      "sha256": checksum, "request_count": len(requests),
                      "condition_counts": {c: sum(r["condition_local_only"] == c for r in requests) for c in CONDITIONS},
                      "access_log": str((OUT / "observation_access_audit_v2.json").relative_to(ROOT))}, indent=2))


def _load_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"), dtype=np.uint8)


if __name__ == "__main__":
    main()
