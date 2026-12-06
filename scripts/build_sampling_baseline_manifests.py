#!/usr/bin/env python3
"""Freeze offline equal-budget sampling manifests; performs no inference."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/synthetic_physics/expanded_contact_study_v1"
PAIR_CFG_PATH = ROOT / "configs/expanded_contact_study_v1.json"
SAMPLE_CFG_PATH = ROOT / "configs/sampling_baselines_v1.json"
ANALYSIS_KEY_PATH = DATA / "private/analysis_key.json"
REQ_MANIFEST_PATH = DATA / "model_visible/request_manifest.jsonl"
OUT = ROOT / "outputs/expanded_primary_h200_20261205/sampling_baselines_v1"
BUDGET = 16
FRAME_COUNT = 180


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(p: Path) -> str:
    return sha_bytes(p.read_bytes())


def hash_id(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:24]


def uniform_indices():
    # Frozen config: round(k*179/15), including first and final frames.
    return [int(round(k * (FRAME_COUNT - 1) / (BUDGET - 1))) for k in range(BUDGET)]


def random_indices(seed: int):
    return sorted(int(i) for i in np.random.default_rng(seed).choice(FRAME_COUNT, BUDGET, replace=False))


def motion_indices(frame_paths: list[Path]):
    """Score each frame by its largest incident adjacent-frame grayscale MAD.

    This is a deterministic operationalization of the frozen phrase
    “frames associated with the highest adjacent-frame differences”: the score
    for frame j is max(MAD(j-1,j), MAD(j,j+1)); ties rank by lower index.
    It uses rendered pixels only, no labels, event times, or simulator traces.
    """
    grays = [np.asarray(Image.open(p).convert("L"), dtype=np.int16) for p in frame_paths]
    diffs = [float(np.abs(a - b).mean()) for a, b in zip(grays, grays[1:])]
    scores = [diffs[0]]
    scores.extend(max(diffs[i - 1], diffs[i]) for i in range(1, FRAME_COUNT - 1))
    scores.append(diffs[-1])
    chosen = sorted(sorted(range(FRAME_COUNT), key=lambda i: (-scores[i], i))[:BUDGET])
    return chosen, scores


def main():
    started = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(PAIR_CFG_PATH.read_text())
    sample_cfg = json.loads(SAMPLE_CFG_PATH.read_text())
    analysis_key = json.loads(ANALYSIS_KEY_PATH.read_text())
    base_manifest = [json.loads(x) for x in REQ_MANIFEST_PATH.read_text().splitlines() if x.strip()]
    pair_by_id = {p["pair_id"]: p for p in cfg["pairs"]}
    key_by = {(x["pair_id"], x["history_id"], x["condition"]): x for x in analysis_key}
    request_manifest_by_id = {r["request_id"]: r for r in base_manifest}
    groups = {}
    for row in analysis_key:
        if row["condition"] in ("E0", "E1", "E2", "E3"):
            groups.setdefault((row["pair_id"], row["history_id"]), {})[row["condition"]] = row
    pairs = sorted(cfg["pairs"], key=lambda x: x["pair_id"])
    public_rows, private_rows = [], []
    coverage_rows = []
    motion_score_digest = hashlib.sha256()

    for pair_index, p in enumerate(pairs):
        pair_id = p["pair_id"]
        histories = sorted([h for h in groups if h[0] == pair_id], key=lambda h: h[1])
        if len(histories) != 2:
            raise ValueError(f"Expected two histories for {pair_id}, found {len(histories)}")
        shared_uniform = uniform_indices()
        random_seed = 20261231 + pair_index
        shared_random = random_indices(random_seed)
        per_pair_methods = {"uniform": {}, "random": {}}
        for hid in histories:
            e2 = groups[hid]["E2"]
            e2_indices = e2["source_frame_indices"]
            e2_req = request_manifest_by_id[e2["request_id"]]
            event_start_index = math.floor(p["event_window_s"][0] * 30)
            event_end_index = math.ceil(p["event_window_s"][1] * 30)
            expected_e2 = [int(round(event_start_index + k * (event_end_index - event_start_index) / 15))
                           for k in range(16)]
            if e2_indices != expected_e2:
                raise ValueError(f"Frozen E2 indices do not match event-uniform rule for {pair_id}/{hid[1]}")
            per_pair_methods["uniform"][hid[1]] = shared_uniform
            per_pair_methods["random"][hid[1]] = shared_random
            pair_dir = ROOT / e2["pair_directory"]
            # Label is used solely to resolve the private local source path. It is
            # not serialized to the public manifest and never sent to the model.
            hidden_answer = e2["answer"]
            subdir = "contact" if hidden_answer == "yes" else "near_miss"
            source_paths = [pair_dir / "private/source_frames" / subdir / f"frame_{i:06d}.png" for i in range(FRAME_COUNT)]
            if not all(q.is_file() for q in source_paths):
                raise FileNotFoundError(f"Incomplete source sequence for {pair_id}/{hid[1]}")
            with (pair_dir / "private/source_frame_manifest.csv").open(newline="") as f:
                source_rows = list(csv.DictReader(f))
            source_hashes = {int(x["source_frame_index"]): x["source_frame_sha256"]
                             for x in source_rows if x["history_id"] == hid[1]}
            if len(source_hashes) != FRAME_COUNT:
                raise ValueError(f"Source hash manifest incomplete for {pair_id}/{hid[1]}")
            if any(sha_file(source_paths[i]) != source_hashes[i] for i in range(FRAME_COUNT)):
                raise ValueError(f"Source frame bytes disagree with frozen source manifest for {pair_id}/{hid[1]}")
            if [source_hashes[i] for i in e2_indices] != e2_req["frame_sha256"]:
                raise ValueError(f"E2 oracle candidate is not byte-identical to frozen E2 for {pair_id}/{hid[1]}")
            motion, scores = motion_indices(source_paths)
            for i, score in enumerate(scores):
                motion_score_digest.update(f"{pair_id}|{hid[1]}|{i}|{score:.12f}\n".encode())
            selections = {
                "uniform": (shared_uniform, None),
                "random": (shared_random, random_seed),
                "motion_based": (motion, None),
                "oracle_event_aware": (e2_indices, None),
            }
            lo, hi = p["event_window_s"]
            for strategy, (indices, seed) in selections.items():
                if len(indices) != BUDGET or len(set(indices)) != BUDGET:
                    raise ValueError(f"Bad frame budget in {pair_id}/{hid[1]}/{strategy}")
                ordered = sorted(indices)
                fps = 30
                frames = []
                for i in ordered:
                    path = source_paths[i]
                    raw = path.read_bytes()
                    frames.append({
                        "source_frame_index": i,
                        "timestamp_seconds": round(i / fps, 6),
                        "sha256": sha_bytes(raw),
                        "relative_source_path": str(path.relative_to(ROOT)),
                    })
                # Baseline Oracle exactly reuses its E2 response; all other
                # strategies receive new opaque request IDs.
                if strategy == "oracle_event_aware":
                    request_id, request_kind = e2["request_id"], "reuse_primary_E2"
                else:
                    request_id, request_kind = hash_id("sampling-baseline-v1", strategy, pair_id, hid[1]), "new_inference"
                public_rows.append({
                    "request_id": request_id,
                    "pair_id": pair_id,
                    "history_id": hid[1],
                    "strategy": strategy,
                    "frame_count": BUDGET,
                    "ordered_frame_sha256": [f["sha256"] for f in frames],
                    "request_kind": request_kind,
                    "reused_primary_e2_request_id": e2["request_id"] if strategy == "oracle_event_aware" else None,
                })
                private_rows.append({
                    "request_id": request_id,
                    "pair_id": pair_id,
                    "history_id": hid[1],
                    "strategy": strategy,
                    "seed": seed,
                    "source_frame_indices": ordered,
                    "source_timestamps_seconds": [f["timestamp_seconds"] for f in frames],
                    "ordered_frame_sha256": [f["sha256"] for f in frames],
                    "relative_source_paths": [f["relative_source_path"] for f in frames],
                    "source_frame_paths_are_private_and_not_model_inputs": True,
                })
                coverage_rows.append({
                    "pair_id": pair_id, "history_id": hid[1], "strategy": strategy,
                    "event_window_seconds": [lo, hi],
                    "selected_frames_inside_event_window": sum(lo <= i / fps <= hi for i in ordered),
                    "any_frame_inside_event_window": any(lo <= i / fps <= hi for i in ordered),
                    "frame_count": BUDGET,
                })
        if per_pair_methods["uniform"][histories[0][1]] != per_pair_methods["uniform"][histories[1][1]]:
            raise AssertionError("Uniform pair selections must match")
        if per_pair_methods["random"][histories[0][1]] != per_pair_methods["random"][histories[1][1]]:
            raise AssertionError("Random pair selections must match")

    # Public manifest excludes ground-truth labels, contact/near-miss paths,
    # event windows, simulator values, and answer annotations.
    public_rows.sort(key=lambda r: (r["strategy"], r["pair_id"], r["history_id"]))
    private_rows.sort(key=lambda r: (r["strategy"], r["pair_id"], r["history_id"]))
    for name, rows in (("sampling_request_manifest_public.jsonl", public_rows),
                       ("sampling_frame_map_private.jsonl", private_rows),
                       ("event_coverage_audit_private.jsonl", coverage_rows)):
        (OUT / name).write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))

    strategies = sorted({r["strategy"] for r in public_rows})
    new_rows = [r for r in public_rows if r["request_kind"] == "new_inference"]
    reused = [r for r in public_rows if r["request_kind"] == "reuse_primary_E2"]
    report = {
        "study_id": "sampling-baselines-v1",
        "status": "FROZEN_MANIFESTS_GENERATED_NO_INFERENCE",
        "source_sampling_config_sha256": sha_file(SAMPLE_CFG_PATH),
        "expanded_pair_config_sha256": sha_file(PAIR_CFG_PATH),
        "primary_analysis_key_sha256": sha_file(ANALYSIS_KEY_PATH),
        "primary_request_manifest_sha256": sha_file(REQ_MANIFEST_PATH),
        "public_request_count_including_reused_oracle_rows": len(public_rows),
        "new_request_count": len(new_rows),
        "primary_e2_reused_oracle_count": len(reused),
        "expected_new_requests": 114,
        "strategies": strategies,
        "frames_per_history_per_strategy": BUDGET,
        "pair_count": len(pairs),
        "history_count": len(groups),
        "unique_new_request_ids": len({r["request_id"] for r in new_rows}) == 114,
        "all_selection_manifests_label_free": all(not any(k in r for k in ("answer", "ground_truth", "label", "event_window_seconds")) for r in public_rows),
        "all_source_hashes_validated": True,
        "oracle_exact_e2_index_reuse_verified_all_histories": len(reused) == 38,
        "uniform_and_random_pair_matched": True,
        "motion_selection": "max incident adjacent-frame grayscale mean absolute difference per source frame; descending score, tie by lower index; return chronological; independently computed per history",
        "motion_score_digest_sha256": motion_score_digest.hexdigest(),
        "manifest_build_and_full_source_hash_validation_seconds": round(time.perf_counter() - started, 3),
        "no_inference_performed": True,
        "event_coverage_audit_is_private_and_post_selection_only": True,
        "public_manifest_sha256": sha_file(OUT / "sampling_request_manifest_public.jsonl"),
        "private_frame_map_sha256": sha_file(OUT / "sampling_frame_map_private.jsonl"),
    }
    if report["public_request_count_including_reused_oracle_rows"] != 152 or report["new_request_count"] != 114:
        raise AssertionError("Unexpected request totals")
    (OUT / "sampling_manifest_audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
