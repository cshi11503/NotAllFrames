#!/usr/bin/env python3
"""Prepare (but do not execute) a bounded E3 mechanism-isolation manifest."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from course_engine.runner import make_prompt  # noqa: E402

RUN = ROOT / "outputs/expanded_primary_h200_20261205"
KEY = ROOT / "data/synthetic_physics/expanded_contact_study_v1/private/analysis_key.json"
DESIGN = ROOT / "configs/expanded_contact_study_v1.json"
OUT = RUN / "analysis_e3_failure_mechanism"
SELECTED = ["P001", "P006", "P008", "P019"]
ORIGINAL_Q = "During its pass around the blue bumper, does the red puck touch it?"
REVERSED_Q = "During its pass around the blue bumper, does the red puck avoid making contact with the blue bumper?"


def canonical_hash(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def image_hash(source: dict[str, Any], index: int) -> str:
    return hashlib.sha256((ROOT / source["pair_directory"] / source["relative_frames"][index]).read_bytes()).hexdigest()


def main() -> None:
    rows = json.loads(KEY.read_text())
    design = json.loads(DESIGN.read_text())
    design_by_pair = {x["pair_id"]: x for x in design["pairs"]}
    rows_by = {(x["pair_id"], x["history_id"], x["condition"]): x for x in rows}
    public_requests: list[dict[str, Any]] = []
    private_key: list[dict[str, Any]] = []
    selection_rationale = []

    # Deliberate parameter coverage rule independent of model outputs:
    # low clearance/short dwell/early event; medium clearance/long dwell/mid;
    # high clearance/mid dwell/late; plus the frozen center point.
    expected = {
        "P001": (0.48, 22.0, 2.2),
        "P006": (0.96, 32.0, 2.4),
        "P008": (0.72, 42.0, 2.6),
        "P019": (0.72, 32.0, 2.4),
    }
    for pair_id in SELECTED:
        item = design_by_pair[pair_id]
        got = (round(item["contact_dwell_s_analytic"], 2),
               float(item["near_miss_clearance_scene_units"]), round(item["event_window_s"][0], 1))
        if got != expected[pair_id]:
            raise ValueError(f"Frozen factor value changed for {pair_id}: {got} != {expected[pair_id]}")
        selection_rationale.append({"pair_id": pair_id, "contact_dwell_s": got[0],
                                    "clearance_scene_units": got[1], "event_start_s": got[2],
                                    "selection_basis": "predeclared physical-parameter coverage; no model-output selection"})
        pair_histories = sorted({r["history_id"] for r in rows if r["pair_id"] == pair_id})
        if len(pair_histories) != 2:
            raise ValueError(f"Expected two matched histories for {pair_id}")
        endpoint_hashes = []
        for hist in pair_histories:
            e0_row = next(r for r in rows if r["pair_id"] == pair_id and r["history_id"] == hist and r["condition"] == "E0")
            endpoint_hashes.append(image_hash(e0_row, 0))
        if len(set(endpoint_hashes)) != 1:
            raise ValueError(f"Selected pair {pair_id} does not have byte-identical matched E0 endpoint frames")

    condition_counts: dict[str, int] = {}
    all_histories = sorted({r["history_id"] for r in rows if r["pair_id"] in SELECTED})
    for pair_id in SELECTED:
        for history in sorted({r["history_id"] for r in rows if r["pair_id"] == pair_id}):
            e0 = rows_by[(pair_id, history, "E0")]
            e2 = rows_by[(pair_id, history, "E2")]
            e3 = rows_by[(pair_id, history, "E3")]
            event_hashes = [image_hash(e2, i) for i in range(e2["frame_count"])]
            e3_hashes = [image_hash(e3, i) for i in range(e3["frame_count"])]
            e2_source_indices = set(e2["source_frame_indices"])
            off_event = [i for i, source_index in enumerate(e3["source_frame_indices"])
                         if source_index not in e2_source_indices]
            if len(event_hashes) != 16 or len(off_event) != 16:
                raise ValueError(f"Expected 16 E2 frames + 16 E3 off-event frames for {pair_id}/{history}")

            def frame_rows(source: dict[str, Any], indices: list[int]) -> list[dict[str, Any]]:
                return [{"source_relative_path": source["relative_frames"][i],
                         "source_frame_index": source["source_frame_indices"][i],
                         "source_timestamp_seconds": source["timestamp_seconds"][i],
                         "source_sha256": image_hash(source, i),
                         "repeat_of_prior": False} for i in indices]

            event_rows = frame_rows(e2, list(range(16)))
            off_rows = frame_rows(e3, off_event)
            endpoint_row = frame_rows(e0, [0])[0]
            endpoint_row["repeat_of_prior"] = True

            variants = [
                ("E2_REPEAT_32", ORIGINAL_Q, event_rows + [dict(x, repeat_of_prior=True) for x in event_rows], "original_semantics"),
                ("E2_PLUS_MATCHED_ENDPOINT_32", ORIGINAL_Q, event_rows + [dict(endpoint_row) for _ in range(16)], "original_semantics"),
                ("E3_SAME_SET_EVENT_FIRST_32", ORIGINAL_Q, event_rows + off_rows, "original_semantics"),
                ("E3_SAME_SET_EVENT_LAST_32", ORIGINAL_Q, off_rows + event_rows, "original_semantics"),
                ("E2_LOGICAL_NEGATION_16", REVERSED_Q, event_rows, "negated_answer_mapping"),
                ("E3_LOGICAL_NEGATION_32", REVERSED_Q, frame_rows(e3, list(range(32))), "negated_answer_mapping"),
            ]
            for condition, question, frames, answer_map in variants:
                prompt = make_prompt(question, "core")
                hashes = [x["source_sha256"] for x in frames]
                rid_material = {"condition": condition, "history_id": history,
                                "frame_sha256": hashes,
                                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()}
                request_id = hashlib.sha256(json.dumps(rid_material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:24]
                public_requests.append({
                    "request_id": request_id,
                    "question": question,
                    "prompt": prompt,
                    "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                    "ordered_frames": frames,
                    "frame_count": len(frames),
                    "ordered_frame_sha256": hashes,
                    "input_images_are_existing_frozen_pngs_or_references": True,
                    "model_visible_payload_fields": ["prompt", "ordered image bytes"],
                })
                gold = rows_by[(pair_id, history, "E2")]["answer"]
                mapped = ({"yes": "no", "no": "yes"}[gold] if answer_map == "negated_answer_mapping" else gold)
                private_key.append({"request_id": request_id, "pair_id": pair_id, "history_id": history,
                                    "diagnostic_condition": condition, "original_ground_truth": gold,
                                    "scoring_ground_truth": mapped, "answer_mapping": answer_map})
                condition_counts[condition] = condition_counts.get(condition, 0) + 1

    if len({r["request_id"] for r in public_requests}) != 48 or set(condition_counts.values()) != {8}:
        raise ValueError("Diagnostic manifest request IDs/counts are not the frozen 48-request design")

    # These conditions are existing frozen outputs, so reuse them for the eight
    # selected histories. No requests are scheduled for them.
    reused = []
    for pair_id in SELECTED:
        for history in sorted({r["history_id"] for r in rows if r["pair_id"] == pair_id}):
            reused.extend([rows_by[(pair_id, history, "E2")]["request_id"],
                           rows_by[(pair_id, history, "E3")]["request_id"]])

    payload = {
        "study_id": "e3-mechanism-isolation-exploratory-v1",
        "status": "DESIGN_ONLY_NOT_AUTHORIZED_FOR_INFERENCE",
        "frozen_model_and_runtime": {
            "model_id": "Qwen/Qwen2.5-VL-7B-Instruct",
            "model_revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5",
            "gpu": "H200", "precision": "BF16", "attention": "SDPA",
            "max_new_tokens": 128, "prompt_mode": "core",
            "preprocessing": "frozen Qwen2.5-VL processor plus qwen-vl-utils process_vision_info; ordered RGB frames at source resolution",
            "retry_limit": 0, "worker_count": 1,
            "generation_config_note": "Use the same frozen inference call; log exact generated token count, EOS/max-token finish status, input_ids length, attention-mask dimensions, image_grid_thw, pixel_values shapes/dtype, and received hashes in the new run.",
        },
        "selection_rule": "four pairs selected only from frozen physical parameter design; no outputs used for selection",
        "selected_pairs_and_rationale": selection_rationale,
        "reused_existing_request_ids_not_rerun": reused,
        "new_request_count": len(public_requests),
        "new_requests_by_condition": condition_counts,
        "additional_frame_count_distribution": {"16": 8, "32": 40},
        "resource_estimate_not_execution_authorization": {
            "h200_inference_seconds_estimate": 32 * 64.26250178518421 + 8 * 16.7867842944737,
            "h200_inference_minutes_estimate": (32 * 64.26250178518421 + 8 * 16.7867842944737) / 60,
            "planning_cost_range_usd": [3.3, 4.9],
            "recommended_planning_budget_usd_not_provider_enforced": 5.0,
            "basis": "frozen primary run observed per-request E3/E2 inference means; range adds measured metering-rate and session-overhead uncertainty",
        },
        "original_question": ORIGINAL_Q,
        "logical_negation_question": REVERSED_Q,
        "input_manifest_sha256": canonical_hash(public_requests),
        "requests": public_requests,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "mechanism_diagnostic_public_manifest.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    (OUT / "mechanism_diagnostic_private_key.json").write_text(json.dumps({
        "warning": "Scoring labels only; never pass to model/runtime input.",
        "records": private_key,
    }, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"path": str(OUT), "selected_pairs": SELECTED, "new_requests": len(public_requests),
                      "by_condition": condition_counts, "reused_existing_requests": len(reused),
                      "manifest_sha256": payload["input_manifest_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
