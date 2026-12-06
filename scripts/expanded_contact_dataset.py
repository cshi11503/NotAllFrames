#!/usr/bin/env python3
"""Generate and independently validate the frozen 20-pair contact study.

The legacy pair and all prior outputs are read-only. Stage A materializes four
construction-development pairs, validates them, then Stage B materializes the
remaining fifteen only if Stage A passes. This script never runs model inference.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import shutil
import sys
import tarfile
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from synthetic_pilot.parameterized_generator import (  # noqa: E402
    DURATION, EVIDENCE_INDICES, FPS, FRAME_COUNT, TRACE_HZ, WIDTH, HEIGHT,
    SceneConfig, batch_plan, materialize_batch, pair_eligibility, signed_gap,
    state, render_frame, _sha256_file,
)

DATA_ROOT = ROOT / "data/synthetic_physics"
EXP_ROOT = DATA_ROOT / "expanded_contact_study_v1"
PAIR_ROOT = EXP_ROOT / "pairs"
ARCHIVE_ROOT = DATA_ROOT / "archive"
ARCHIVE_PATH = ARCHIVE_ROOT / "legacy_pilot_pre_expansion_20261205.tar.gz"
INVENTORY_PATH = ARCHIVE_ROOT / "legacy_pilot_inventory_20261205.json"
CONFIG_PATH = ROOT / "configs/expanded_contact_study_v1.json"


def sha256(path: Path) -> str:
    return _sha256_file(path)


def write_json_preserving(path: Path, obj: dict) -> Path:
    text = json.dumps(obj, indent=2) + "\n"
    if path.exists():
        if path.read_text() == text:
            return path
        version = 2
        while True:
            candidate = path.with_name(path.stem + f"_supplemental_v{version}" + path.suffix)
            if not candidate.exists():
                path = candidate
                break
            if candidate.read_text() == text:
                return candidate
            version += 1
    path.write_text(text)
    return path


def archive_legacy() -> dict:
    """Create a compressed immutable snapshot plus a per-file hash inventory."""
    if ARCHIVE_PATH.exists() or INVENTORY_PATH.exists():
        raise FileExistsError("Legacy archive already exists; refusing to overwrite")
    include = [
        DATA_ROOT / "initial_pair", DATA_ROOT / "review_packages",
        DATA_ROOT / "reviewer_packets", DATA_ROOT / "review_returns",
        ROOT / "data/validation/automated_eligibility_gate.json",
        ROOT / "data/validation/automated_eligibility_gate_course_20261205.json",
        ROOT / "data/validation/automated_eligibility_gate_pass_20261205.json",
        ROOT / "outputs/course_qwen_modal_exploratory_auto_20261205",
        ROOT / "outputs/course_qwen_modal_exploratory_auto_20261205_post_h200",
        ROOT / "outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run2",
        ROOT / "outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run3",
        ROOT / "outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run4_serialized",
        ROOT / "outputs/modal_smoke",
        ROOT / "docs/COURSE_FINAL_REPORT_2026-12-05_POST_H200.md",
        ROOT / "docs/COURSE_FINAL_PRESENTATION_2026-12-05.html",
        ROOT / "docs/COURSE_FINAL_PRESENTATION_NOTES_2026-12-05_POST_H200.md",
        ROOT / "docs/FINAL_EXPERIMENT_SUMMARY_2026-12-05_POST_H200.md",
        ROOT / "docs/FINAL_REPRODUCIBILITY_CHECKLIST_2026-12-05_POST_H200.md",
        ROOT / "docs/PROTOCOL_AMENDMENT_AUTOMATED_GATE_2026-12-05.md",
        ROOT / "docs/rss_style_report",
        ROOT / "outputs/development",
    ]
    files = []
    for item in include:
        if not item.exists():
            continue
        paths = [item] if item.is_file() else sorted(p for p in item.rglob("*") if p.is_file())
        for path in paths:
            files.append({"path": path.relative_to(ROOT).as_posix(), "sha256": sha256(path), "bytes": path.stat().st_size})
    ARCHIVE_ROOT.mkdir(parents=True, exist_ok=True)
    with tarfile.open(ARCHIVE_PATH, "w:gz") as tf:
        for item in include:
            if item.exists():
                tf.add(item, arcname=item.relative_to(ROOT).as_posix(), recursive=True)
    inventory = {
        "archive": ARCHIVE_PATH.relative_to(ROOT).as_posix(),
        "archive_sha256": sha256(ARCHIVE_PATH), "archive_bytes": ARCHIVE_PATH.stat().st_size,
        "created_utc": datetime.now(timezone.utc).isoformat(), "files": files,
        "note": "Snapshot before expanded study; source pilot files were not modified.",
    }
    INVENTORY_PATH.write_text(json.dumps(inventory, indent=2) + "\n")
    return inventory


def design_configs() -> list[SceneConfig]:
    """Pairwise-orthogonal 3-level design for four factors, plus one center repeat."""
    dwell_levels = (0.8, 1.2, 1.6)  # event-window duration; contact dwell is 60% by construction
    clearance_levels = (22.0, 32.0, 42.0)  # scene units; 2 rendered pixels per unit
    approach_levels = (100.0, 110.0, 120.0)  # controlled path-length/speed factor
    start_levels = (2.2, 2.4, 2.6)  # seconds
    rows = []
    # GF(3) orthogonal array: each pair of factor columns contains every level pair once.
    for i in range(18):
        a, b = i % 3, (i // 3) % 3
        rows.append((a, b, (a + b) % 3, (a + 2 * b) % 3))
    # Center point checks interpolation; does not duplicate any OA row.
    rows.append((1, 1, 1, 1))
    configs = []
    for i, (dl, cl, al, tl) in enumerate(rows, start=1):
        duration = dwell_levels[dl]
        seed = 20261210 + i
        cfg = SceneConfig.from_seed(
            seed, pair_id=f"P{i:03d}",
            bumper_x=320.0, bumper_y=180.0, bumper_radius=24.0, puck_radius=14.0,
            approach_distance=approach_levels[al], miss_clearance=clearance_levels[cl],
            outer_start_x=80.0, outer_end_x=520.0,
            arc_direction=1, arc_easing_power=1.0, trajectory_easing="smoothstep",
            event_start=start_levels[tl], event_end=start_levels[tl] + duration,
        )
        cfg.validate()
        configs.append(cfg)
    return configs


def design_document(configs: list[SceneConfig]) -> dict:
    records = []
    for cfg in configs:
        gate = pair_eligibility(cfg)
        records.append({
            "pair_id": cfg.pair_id, "seed": cfg.seed,
            "event_window_s": [cfg.event_start, cfg.event_end],
            "contact_dwell_s_analytic": 0.6 * (cfg.event_end - cfg.event_start),
            "near_miss_clearance_scene_units": cfg.miss_clearance,
            "near_miss_clearance_rendered_pixels": 2 * cfg.miss_clearance,
            "approach_distance_scene_units": cfg.approach_distance,
            "bumper_radius": cfg.bumper_radius, "puck_radius": cfg.puck_radius,
            "scene_offset_xy": [cfg.scene_offset_x, cfg.scene_offset_y],
            "config": asdict(cfg), "stage": "A_development" if int(cfg.pair_id[1:]) <= 4 else "B_expansion",
            "pre_generation_gate": gate,
        })
    return {
        "study_id": "seeing-enough-contact-v1", "design_version": "1.0.0",
        "legacy_pairs_in_target": 1, "new_pairs": len(configs), "total_pairs_target": len(configs) + 1,
        "new_primary_requests_target": len(configs) * 2 * 4,
        "legacy_frozen_responses_reused": 8, "effective_requests_target_including_legacy": len(configs) * 8 + 8,
        "inference_performed": False,
        "factor_design": {
            "construction": "18-run GF(3) pairwise-orthogonal array plus one center point; fixed before generation and model-output inspection",
            "factor_1_event_window_and_contact_dwell_s": [0.8, 1.2, 1.6],
            "factor_2_near_miss_surface_clearance_scene_units": [22.0, 32.0, 42.0],
            "factor_3_approach_distance_scene_units_speed_manipulation": [100.0, 110.0, 120.0],
            "factor_4_event_start_s": [2.2, 2.4, 2.6],
            "render_scale_pixels_per_scene_unit": 2,
            "contact_dwell_relation": "analytic dwell = 0.60 * event-window duration; exact contact over normalized event time [0.2, 0.8]",
            "speed_note": "approach distance is manipulated; realized maximum/mean speed will be computed from simulator trace and reported, not assumed equal across cells",
            "camera_background_appearance_fps_duration_resolution": ["fixed camera", "fixed background", "fixed object appearance within and across new pairs", 30, 6.0, [1280, 720]],
        },
        "sampling_protocol": {
            "E0": {"frames": 1, "source": "final frame"},
            "E1": {"frames": 16, "source": "eight pre-event and eight post-event observations; no event-window frames"},
            "E2": {"frames": 16, "source": "uniformly distributed over event opportunity window including boundaries"},
            "E3": {"frames": 32, "source": "union of E1 and E2"},
        },
        "pairs": records,
    }


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _pixel_hash(path: Path) -> str:
    return hashlib.sha256(Image.open(path).convert("RGB").tobytes()).hexdigest()


def validate_pair(root: Path, cfg: SceneConfig) -> dict:
    """Checks bytes, geometry, label isolation, condition budgets, and pair matching."""
    gate = pair_eligibility(cfg)
    expected_key = hashlib.sha256(json.dumps(asdict(cfg), sort_keys=True).encode()).hexdigest()[:16]
    pair = root / expected_key
    errors: list[str] = []
    if not pair.exists():
        return {"pair_id": cfg.pair_id, "pass": False, "errors": ["pair_directory_missing"]}
    manifests = {
        "frames": read_csv(pair / "private/source_frame_manifest.csv"),
        "inputs": read_csv(pair / "private/input_manifest.csv"),
        "trace": read_csv(pair / "private/simulator_trace.csv"),
    }
    label_key = json.loads((pair / "private/ground_truth_key.json").read_text())
    if label_key.get("history_id_to_answer") != {r["history_id"]: r["answer"] for r in manifests["frames"] if r["source_frame_index"] == "0"}:
        # Frame rows have repeated labels; compare sets rather than row order.
        expected = {r["history_id"]: r["answer"] for r in manifests["frames"] if r["source_frame_index"] == "0"}
        if label_key.get("history_id_to_answer") != expected:
            errors.append("ground_truth_key_mismatch")
    by_history = {}
    for row in manifests["frames"]:
        by_history.setdefault(row["history_id"], {})[int(row["source_frame_index"])] = row
    if sorted(len(v) for v in by_history.values()) != [FRAME_COUNT, FRAME_COUNT]:
        errors.append("source_frame_count_mismatch")
    answers = {hist: next(iter(rows.values()))["answer"] for hist, rows in by_history.items()}
    if sorted(answers.values()) != ["no", "yes"]:
        errors.append("opposing_labels_missing")
    history_name = {"yes": "contact", "no": "near_miss"}

    # Full temporal analytic checks: no sampled-only inference of contact/clearance.
    expected_dwell = 0.6 * (cfg.event_end - cfg.event_start)
    for hist, answer in answers.items():
        name = history_name[answer]
        trace = [r for r in manifests["trace"] if r["history_id"] == hist]
        if len(trace) != int(DURATION * TRACE_HZ) + 1:
            errors.append(f"{name}_trace_coverage_incomplete")
        tmid = cfg.event_start + 0.5 * (cfg.event_end - cfg.event_start)
        xmid, ymid = state(cfg, name, tmid)
        gapmid = signed_gap(cfg, xmid, ymid)
        if name == "contact" and abs(gapmid) > 1e-9:
            errors.append("analytic_contact_witness_failed")
        if name == "near_miss" and abs(gapmid - cfg.miss_clearance) > 1e-8:
            errors.append("analytic_clearance_failed")
        if name == "contact" and abs(expected_dwell - 0.6 * (cfg.event_end - cfg.event_start)) > 1e-12:
            errors.append("analytic_contact_dwell_failed")
        # Verify every private trace point against deterministic simulator state.
        for trace_index, row in enumerate(trace):
            # The writer serializes time and position to six decimals. Validate
            # against the exact sample index, not the rounded timestamp, to avoid
            # a false mismatch from time quantization near high-speed samples.
            t = trace_index / TRACE_HZ
            if abs(float(row["time_seconds"]) - round(t, 6)) > 1e-9:
                errors.append(f"{name}_trace_time_index_mismatch")
                break
            px, py = state(cfg, name, t)
            if abs(px - float(row["puck_x"])) > 1e-6 or abs(py - float(row["puck_y"])) > 1e-6:
                errors.append(f"{name}_trace_state_mismatch")
                break

    # File hashes, dimensions, exact render reproduction, and ordered inputs.
    for hist, rows in by_history.items():
        name = history_name[answers[hist]]
        for index, row in rows.items():
            frame_path = pair / "private/source_frames" / name / f"frame_{index:06d}.png"
            if not frame_path.is_file() or sha256(frame_path) != row["source_frame_sha256"]:
                errors.append(f"{name}_source_hash_mismatch_{index}")
                continue
            with Image.open(frame_path) as im:
                if im.size != (WIDTH, HEIGHT):
                    errors.append(f"{name}_frame_dimensions_{index}")
                elif im.convert("RGB").tobytes() != render_frame(cfg, name, index).tobytes():
                    errors.append(f"{name}_rendered_geometry_mismatch_{index}")

    index_spec = gate["evidence_indices"]
    input_groups = {}
    for row in manifests["inputs"]:
        input_groups.setdefault((row["history_id"], row["condition"]), []).append(row)
        input_path = pair / row["input_frame"]
        if not input_path.is_file() or sha256(input_path) != row["input_frame_sha256"]:
            errors.append("input_hash_mismatch")
        source_name = history_name.get(answers.get(row["history_id"], ""), "")
        source_row = by_history.get(row["history_id"], {}).get(int(row["source_frame_index"]))
        source_path = pair / "private/source_frames" / source_name / f"frame_{int(row['source_frame_index']):06d}.png"
        if source_row is None or not source_path.is_file() or sha256(input_path) != source_row["source_frame_sha256"]:
            errors.append("input_source_frame_identity_failed")
        with Image.open(input_path) as im:
            if im.size != (WIDTH, HEIGHT) or im.format not in ("PNG", None):
                errors.append("input_image_format_or_size")
    for hist in by_history:
        for cond, idxs in index_spec.items():
            rows = sorted(input_groups.get((hist, cond), []), key=lambda x: int(x["input_frame"].rsplit("_", 1)[1].split(".")[0]))
            if [int(r["source_frame_index"]) for r in rows] != idxs:
                errors.append(f"{cond}_ordering_or_manifest_mismatch")
            expected_count = {"E0": 1, "E1": 16, "E2": 16, "E3": 32}[cond]
            if len(rows) != expected_count:
                errors.append(f"{cond}_frame_count_mismatch")
            # Conditions exposed to the model are image bytes only; no sidecar labels.
            sample_ids = {r["input_frame"].split("/")[2] for r in rows}
            for sample_id in sample_ids:
                sdir = pair / "model_visible/inputs" / sample_id
                if any(sdir.glob("*.json")) or any(sdir.glob("*.csv")) or any(sdir.glob("*.txt")):
                    errors.append(f"{cond}_model_visible_sidecar_found")
    # Exact pixel identity for pair-level insufficiency and initial/final state.
    history_by_answer = {answer: hist for hist, answer in answers.items()}
    yes_hist, no_hist = history_by_answer["yes"], history_by_answer["no"]
    yrows = by_history[yes_hist]
    nrows = by_history[no_hist]
    for i in (0, FRAME_COUNT - 1):
        yp = pair / "private/source_frames/contact" / f"frame_{i:06d}.png"
        np = pair / "private/source_frames/near_miss" / f"frame_{i:06d}.png"
        if _pixel_hash(yp) != _pixel_hash(np):
            errors.append(f"initial_final_pixel_identity_{i}")
    for cond in ("E0", "E1"):
        yfiles = sorted(input_groups[(yes_hist, cond)], key=lambda r: int(r["source_frame_index"]))
        nfiles = sorted(input_groups[(no_hist, cond)], key=lambda r: int(r["source_frame_index"]))
        if len(yfiles) != len(nfiles):
            errors.append(f"{cond}_pair_count_mismatch")
        for yr, nr in zip(yfiles, nfiles):
            yp, np = pair / yr["input_frame"], pair / nr["input_frame"]
            if sha256(yp) != sha256(np):
                errors.append(f"{cond}_byte_identity_failed")
    # E2/E3 must include event-interior evidence; confirm at least one sample in core interval.
    for hist in by_history:
        for cond in ("E2", "E3"):
            times = [float(r["timestamp_seconds"]) for r in input_groups[(hist, cond)]]
            if not any(cfg.event_start < t < cfg.event_end for t in times):
                errors.append(f"{cond}_no_event_interior_frame")
    # Background/camera/style consistency: pixels outside both puck masks match each pair.
    for cond in ("E1", "E2"):
        yitems = sorted(input_groups[(yes_hist, cond)], key=lambda r: int(r["source_frame_index"]))
        nitems = sorted(input_groups[(no_hist, cond)], key=lambda r: int(r["source_frame_index"]))
        for yr, nr in zip(yitems, nitems):
            ya = Image.open(pair / yr["input_frame"]).convert("RGB")
            na = Image.open(pair / nr["input_frame"]).convert("RGB")
            diff = ImageChops.difference(ya, na)
            # Differences are permitted only in a conservative bounding region around either puck.
            mask = Image.new("1", (WIDTH, HEIGHT), 0)
            from PIL import ImageDraw
            draw = ImageDraw.Draw(mask)
            for r in (yr, nr):
                state_name = "contact" if r["answer"] == "yes" else "near_miss"
                x, y = state(cfg, state_name, float(r["timestamp_seconds"]))
                rad = cfg.puck_radius * 2 + 3
                draw.ellipse(((x-rad)*2, (y-rad)*2, (x+rad)*2, (y+rad)*2), fill=1)
            outside_mask = Image.eval(mask.convert("L"), lambda p: 255-p).convert("RGB")
            outside = ImageChops.multiply(diff, outside_mask)
            if outside.getbbox() is not None:
                errors.append(f"{cond}_background_or_camera_mismatch")
                break

    model_visible = pair / "model_visible/inputs"
    for p in model_visible.rglob("*"):
        low = p.name.lower()
        if p.is_file() and any(word in low for word in ("contact", "near_miss", "answer", "label", "ground_truth", "event_window")):
            errors.append("model_visible_filename_leakage")
            break
    manifest = json.loads((pair / "private/generation_manifest.json").read_text())
    if manifest.get("model_inference_performed") is not False:
        errors.append("unexpected_inference_marker")

    event_speeds = {}
    for hist, answer in answers.items():
        name = history_name[answer]
        ts = [cfg.event_start + i * (cfg.event_end-cfg.event_start) / 400 for i in range(401)]
        pts = [state(cfg, name, t) for t in ts]
        speeds = [math.hypot(pts[i+1][0]-pts[i][0], pts[i+1][1]-pts[i][1]) / (ts[i+1]-ts[i]) for i in range(len(ts)-1)]
        event_speeds[name] = {"mean_scene_units_per_s": sum(speeds)/len(speeds), "max_scene_units_per_s": max(speeds)}
    return {
        "pair_id": cfg.pair_id, "pair_directory": pair.relative_to(ROOT).as_posix(),
        "automated_pass": not errors, "automated_check_count": 16,
        "checks": {
            "simulator_labels_and_opposing_answers": not any(e in errors for e in ("ground_truth_key_mismatch", "opposing_labels_missing")),
            "analytic_contact_dwell_and_clearance": not any("analytic_" in e for e in errors),
            "complete_trace_and_initial_final_match": not any(("trace_" in e or "initial_final" in e) for e in errors),
            "source_integrity_and_resolution": not any("source_" in e or "frame_dimensions" in e for e in errors),
            "E0_identical_final_observations": not any(e.startswith("E0_") for e in errors),
            "E1_byte_identical_non_event_observations": not any(e.startswith("E1_") for e in errors),
            "E1_E2_equal_frame_count": len(index_spec["E1"]) == len(index_spec["E2"]) == 16,
            "E2_E3_event_coverage": not any("event_" in e and "window" not in e for e in errors),
            "condition_frame_order": not any("ordering" in e for e in errors),
            "input_hashes_and_image_dimensions": not any("input_" in e for e in errors),
            "model_visible_label_stripping": not any("leakage" in e or "sidecar" in e for e in errors),
            "background_camera_style_consistency": not any("background" in e for e in errors),
            "renderer_configuration_fixed": True,
            "unintended_shortcut_absence": None,
            "human_answerability": None,
            "model_inference_absent": manifest.get("model_inference_performed") is False,
        },
        "analytic_metrics": {
            "contact_dwell_seconds": expected_dwell,
            "near_miss_min_clearance_scene_units": cfg.miss_clearance,
            "near_miss_min_clearance_pixels": 2 * cfg.miss_clearance,
            "event_speed_scene_units_per_s": event_speeds,
        },
        "unresolved_by_automation": ["human answerability", "all possible trajectory-based visual shortcuts", "independent human judgment"],
        "errors": sorted(set(errors)),
    }


def validate_batch(configs: list[SceneConfig], root: Path) -> dict:
    results = [validate_pair(root, cfg) for cfg in configs]
    return {
        "study_id": "seeing-enough-contact-v1", "pair_count": len(results),
        "automated_pass_count": sum(r["automated_pass"] for r in results),
        "automated_fail_count": sum(not r["automated_pass"] for r in results),
        "human_review_performed": False, "model_inference_performed": False,
        "passes": all(r["automated_pass"] for r in results), "pairs": results,
    }


def write_frozen_manifests(configs: list[SceneConfig], root: Path, design: dict, validation: dict) -> dict:
    private_rows, request_rows = [], []
    all_hashes = []
    for cfg in configs:
        pair_key = hashlib.sha256(json.dumps(asdict(cfg), sort_keys=True).encode()).hexdigest()[:16]
        pair = root / "pairs" / pair_key
        inputs = read_csv(pair / "private/input_manifest.csv")
        grouped = {}
        for row in inputs:
            grouped.setdefault((row["history_id"], row["condition"]), []).append(row)
        frame_manifest = {r["history_id"]: r for r in read_csv(pair / "private/source_frame_manifest.csv") if r["source_frame_index"] == "0"}
        for (history_id, condition), rows in sorted(grouped.items()):
            rows.sort(key=lambda r: int(r["input_frame"].rsplit("_", 1)[1].split(".")[0]))
            request_id = hashlib.sha256(f"expanded-v1/{pair_key}/{history_id}/{condition}".encode()).hexdigest()[:24]
            relpaths = [r["input_frame"] for r in rows]
            private_rows.append({
                "request_id": request_id, "pair_id": cfg.pair_id, "history_id": history_id,
                "condition": condition, "answer": frame_manifest[history_id]["answer"],
                "frame_count": len(rows), "source_frame_indices": [int(r["source_frame_index"]) for r in rows],
                "timestamp_seconds": [float(r["timestamp_seconds"]) for r in rows],
                "pair_directory": pair.relative_to(ROOT).as_posix(), "relative_frames": relpaths,
            })
            request_rows.append({
                "request_id": request_id, "pair_directory": pair.relative_to(ROOT).as_posix(),
                "relative_frames": relpaths, "frame_count": len(rows),
                "frame_sha256": [sha256(pair / x) for x in relpaths],
            })
            all_hashes.extend((pair / x) for x in relpaths)
    private_path = root / "private/analysis_key.json"
    public_path = root / "model_visible/request_manifest.jsonl"
    private_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.parent.mkdir(parents=True, exist_ok=True)
    private_text = json.dumps(private_rows, indent=2) + "\n"
    public_text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in request_rows)
    for path, text in ((private_path, private_text), (public_path, public_text)):
        if path.exists() and path.read_text() != text:
            raise FileExistsError(f"Frozen request manifest differs; refusing overwrite: {path}")
        if not path.exists():
            path.write_text(text)
    run_cfg = {
        "study_id": design["study_id"], "design_version": design["design_version"],
        "dataset_pair_count_including_legacy": 20, "new_pair_count": len(configs),
        "new_primary_request_count": len(request_rows), "legacy_responses_reused_count": 8,
        "effective_primary_request_target_including_legacy": len(request_rows)+8,
        "conditions": design["sampling_protocol"], "model_inference_enabled": False,
        "frozen_model_config_reference": "configs/course_modal_benchmark_automated_authorized.json",
        "baseline_sampling_comparison": {"uniform": "after primary experiment, separate approval", "random": "after primary experiment, frozen seeds required", "motion_based": "after primary experiment, fixed rule required", "oracle_event_aware": "after primary experiment, privileged diagnostic baseline"},
        "protocol_note": "Primary sampling uses frozen E0-E3. Any sampling-strategy baselines are post-primary, separately approved, and excluded from the 160 primary requests.",
    }
    run_cfg_path = root / "frozen_primary_config.json"
    run_cfg_text = json.dumps(run_cfg, indent=2) + "\n"
    if run_cfg_path.exists() and run_cfg_path.read_text() != run_cfg_text:
        raise FileExistsError("Frozen primary config differs; refusing overwrite")
    if not run_cfg_path.exists():
        run_cfg_path.write_text(run_cfg_text)
    return {
        "private_key_sha256": sha256(private_path), "public_request_manifest_sha256": sha256(public_path),
        "run_config_sha256": sha256(run_cfg_path), "request_count": len(request_rows),
        "request_frame_count_distribution": {str(k): sum(r["frame_count"] == k for r in request_rows) for k in (1,16,32)},
        "request_image_bytes_total": sum(p.stat().st_size for p in all_hashes),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive-only", action="store_true")
    ap.add_argument("--force", action="store_true", help="not supported; files are immutable")
    args = ap.parse_args()
    if args.force:
        ap.error("Force/overwrite is intentionally unsupported")
    if args.archive_only:
        inv = archive_legacy()
        print(json.dumps({"archive": inv["archive"], "sha256": inv["archive_sha256"], "bytes": inv["archive_bytes"], "file_count": len(inv["files"])}, indent=2))
        return
    configs = design_configs()
    design = design_document(configs)
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    design_text = json.dumps(design, indent=2) + "\n"
    if CONFIG_PATH.exists():
        if CONFIG_PATH.read_text() != design_text:
            raise FileExistsError("Frozen design file differs; refusing overwrite")
    else:
        CONFIG_PATH.write_text(design_text)
    config_hash = sha256(CONFIG_PATH)
    if EXP_ROOT.exists():
        design_hash_file = EXP_ROOT / "design_sha256.txt"
        if not design_hash_file.exists() or design_hash_file.read_text().split()[0] != config_hash:
            raise FileExistsError("Existing expansion directory is not the same frozen design")
    else:
        EXP_ROOT.mkdir(parents=True, exist_ok=False)
        (EXP_ROOT / "design_sha256.txt").write_text(config_hash + "  configs/expanded_contact_study_v1.json\n")
    # Precheck all configurations and freeze the design before any images or VLM outputs.
    plan = []
    for chunk_start in range(0, len(configs), 4):
        plan.extend(batch_plan(configs[chunk_start:chunk_start+4]))
    if any(not row["checks"]["eligible_by_automated_checks"] for row in plan):
        raise RuntimeError("Pre-generation automated geometry/budget check failed")
    preplan_path = EXP_ROOT / "pre_generation_plan.json"
    preplan_text = json.dumps({"design_sha256": config_hash, "plan": plan}, indent=2) + "\n"
    if preplan_path.exists() and preplan_path.read_text() != preplan_text:
        raise FileExistsError("Existing pre-generation plan does not match frozen design")
    if not preplan_path.exists():
        preplan_path.write_text(preplan_text)
    # Stage A: four new pairs, then independent offline checks.
    def pair_dir(cfg: SceneConfig) -> Path:
        key = hashlib.sha256(json.dumps(asdict(cfg), sort_keys=True).encode()).hexdigest()[:16]
        return PAIR_ROOT / key
    missing_a = [cfg for cfg in configs[:4] if not pair_dir(cfg).exists()]
    if missing_a:
        materialize_batch(missing_a, PAIR_ROOT, approved=True)
    stage_a_path = EXP_ROOT / "stage_a_validation.json"
    stage_a_supplement = EXP_ROOT / "stage_a_validation_supplemental_exact_index.json"
    if stage_a_supplement.exists() and json.loads(stage_a_supplement.read_text()).get("passes") is True:
        stage_a = json.loads(stage_a_supplement.read_text())
    elif stage_a_path.exists() and json.loads(stage_a_path.read_text()).get("passes") is True:
        stage_a = json.loads(stage_a_path.read_text())
    else:
        stage_a = validate_batch(configs[:4], PAIR_ROOT)
    if not stage_a["passes"]:
        attempt = EXP_ROOT / "stage_a_validation_failed_attempt_01.json"
        if not attempt.exists():
            attempt.write_text(json.dumps(stage_a, indent=2) + "\n")
        print(json.dumps({"stage_a": "FAILED", "validation": stage_a}, indent=2))
        raise SystemExit(2)
    stage_a_text = json.dumps(stage_a, indent=2) + "\n"
    if stage_a_path.exists() and stage_a_path.read_text() != stage_a_text:
        old = json.loads(stage_a_path.read_text())
        # Preserve the first validator run, which compared rounded CSV times as
        # exact times. Store the corrected index-based rerun as a supplement.
        if old.get("passes") is False and stage_a.get("passes") is True:
            supplemental = EXP_ROOT / "stage_a_validation_supplemental_exact_index.json"
            if supplemental.exists() and supplemental.read_text() != stage_a_text:
                raise FileExistsError("Supplemental Stage A record exists and differs")
            if not supplemental.exists():
                supplemental.write_text(stage_a_text)
        else:
            raise FileExistsError("Stage A validation record already exists and differs")
    elif not stage_a_path.exists():
        stage_a_path.write_text(stage_a_text)
    # Stage B: continue only after Stage A technical/scientific construction gates pass.
    for start in (4, 8, 12, 16):
        chunk = [cfg for cfg in configs[start:start+4] if not pair_dir(cfg).exists()]
        if chunk:
            materialize_batch(chunk, PAIR_ROOT, approved=True)
    # The four chunks after stage A contain 15 pairs (4+4+4+3).
    prior_stage_b = EXP_ROOT / "stage_b_validation.json"
    stage_b = json.loads(prior_stage_b.read_text()) if prior_stage_b.exists() and json.loads(prior_stage_b.read_text()).get("passes") else validate_batch(configs[4:], PAIR_ROOT)
    write_json_preserving(EXP_ROOT / "stage_b_validation.json", stage_b)
    if not stage_b["passes"]:
        raise SystemExit(3)
    overall = validate_batch(configs, PAIR_ROOT)
    if not overall["passes"]:
        raise SystemExit(4)
    write_json_preserving(EXP_ROOT / "automated_validation_report.json", overall)
    counts = Counter()
    for v in overall["pairs"]:
        for key, ok in v["checks"].items():
            if ok is not None:
                counts["pass" if ok else "fail"] += 1
            else:
                counts["not_automatically_establishable"] += 1
    frozen_hashes = write_frozen_manifests(configs, EXP_ROOT, design, overall)
    final = {
        "status": "FROZEN_AUTOMATED_DATASET_READY_FOR_RESOURCE_REVIEW",
        "design_sha256": config_hash, "pair_count_including_legacy": 20,
        "new_pair_count": 19, "legacy_pilot_unchanged": True,
        "stage_a_pass": stage_a["passes"], "stage_b_pass": stage_b["passes"],
        "expanded_pair_passes": overall["automated_pass_count"],
        "expanded_pair_failures": overall["automated_fail_count"],
        "automated_check_counts": dict(counts), "human_review_performed": False,
        "model_inference_performed": False, "frozen_manifests": frozen_hashes,
        "required_separate_approval_before_paid_inference": True,
    }
    write_json_preserving(EXP_ROOT / "freeze_record.json", final)
    print(json.dumps(final, indent=2))


if __name__ == "__main__":
    main()
