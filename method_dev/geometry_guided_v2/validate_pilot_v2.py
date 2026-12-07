"""Offline integrity, budget, leakage, provenance and pair-input audit."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/method_development/geometry_guided_v2/pilot_v2"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    manifest_path = OUT / "pilot_manifest_v2.json"
    manifest = json.loads(manifest_path.read_text())
    key = json.loads((OUT / "private_scoring_key_v2.json").read_text())["rows"]
    access = json.loads((OUT / "observation_access_audit_v2.json").read_text())
    allowlist = json.loads((OUT / "endpoint_allowlist_v2.json").read_text())
    offline_baselines = json.loads((OUT / "offline_reference_baselines_v2.json").read_text())
    manifest_sha = sha(manifest_path.read_bytes())
    assert manifest_sha == (OUT / "pilot_manifest_v2.sha256").read_text().split()[0]
    assert allowlist["manifest_sha256"] == manifest_sha
    assert len(manifest["requests"]) == 24
    assert len({r["request_id"] for r in manifest["requests"]}) == 24
    assert dict(Counter(r["condition_local_only"] for r in manifest["requests"])) == {
        "visual_only": 8, "geometry_only": 8, "geometry_augmented": 8
    }
    key_by_id = {r["request_id"]: r for r in key}
    groups = defaultdict(dict)
    by_history = defaultdict(dict)
    forbidden = ("gold_label", "ground_truth", "history_id", "pair_id", "answerability", "event_window", "contact_label")
    file_checks = 0
    geometry_rows = 0
    for history_id, row in access.items():
        assert row["accessed_indices"] == row["selected_indices"], history_id
        assert row["unselected_frame_accesses"] == [], history_id
        assert row["geometry_feature_source_indices"] == row["selected_indices"], history_id
        assert row["velocity_features"] == 0, history_id
    for req in manifest["requests"]:
        rid = req["request_id"]
        payload_text = json.dumps(req["model_input"], sort_keys=True).lower()
        for term in forbidden:
            assert term not in payload_text, (rid, term)
        assert req["max_new_tokens"] == 128
        assert req["model"]["revision"] == manifest["model"]["revision"]
        assert "gold_full_history_label" not in req and "private_event" not in req
        cond = req["condition_local_only"]
        ids = req["selected_frame_indices_local_only"]
        hashes = req["selected_frame_sha256_local_only"]
        source_hashes = req["selected_source_frame_sha256_local_only"]
        if cond in ("visual_only", "geometry_augmented"):
            assert len(ids) == len(hashes) == 16
            assert source_hashes == hashes
            for relative, expected in zip(req["selected_frame_paths_local_only"], hashes):
                assert sha((ROOT / relative).read_bytes()) == expected
                file_checks += 1
        else:
            assert req["selected_frame_paths_local_only"] == []
            assert req["model_input"]["frame_sha256"] == []
            assert len(ids) == len(source_hashes) == 16
        geometry = req["model_input"]["structured_observations"]
        if cond == "visual_only":
            assert geometry is None
        else:
            assert len(geometry) == 16
            assert [o["frame_index"] for o in geometry] == ids
            assert all("relative_motion" not in o for o in geometry)
            provenance_rows = req["geometry_feature_provenance_local_only"]
            assert len(provenance_rows) == 16
            for obs, provenance, idx, file_hash in zip(geometry, provenance_rows, ids, source_hashes):
                # Prompt geometry must not contain identity hashes or hidden labels.
                assert "provenance" not in obs
                assert "source_file_sha256" not in json.dumps(obs)
                assert "source_rgb_array_sha256" not in json.dumps(obs)
                assert provenance["provenance"]["source_frame_index"] == idx
                assert provenance["provenance"]["source_file_sha256"] == file_hash
                assert provenance["provenance"]["feature_scope"] == "single selected RGB frame"
                assert obs["frame_index"] == idx
                geometry_rows += 1
        assert set(allowlist["requests"][rid]) == {"prompt_sha256", "frame_sha256"}
        assert allowlist["requests"][rid]["prompt_sha256"] == req["prompt_sha256"]
        assert allowlist["requests"][rid]["frame_sha256"] == req["selected_frame_sha256_local_only"]
        groups[(key_by_id[rid]["pair_id"], cond)][key_by_id[rid]["gold_full_history_label"]] = req
        by_history[key_by_id[rid]["history_id"]][cond] = req

    for history_id, conditions in by_history.items():
        assert set(conditions) == {"visual_only", "geometry_only", "geometry_augmented"}, history_id
        reference_indices = conditions["visual_only"]["selected_frame_indices_local_only"]
        reference_hashes = conditions["visual_only"]["selected_source_frame_sha256_local_only"]
        for condition, req in conditions.items():
            assert req["selected_frame_indices_local_only"] == reference_indices, (history_id, condition)
            assert req["selected_source_frame_sha256_local_only"] == reference_hashes, (history_id, condition)
        assert conditions["visual_only"]["selected_frame_sha256_local_only"] == conditions["geometry_augmented"]["selected_frame_sha256_local_only"]
        assert all(req["model_input"]["question"] == conditions["visual_only"]["model_input"]["question"]
                   for req in conditions.values())
        assert conditions["geometry_only"]["model_input"]["frame_sha256"] == []

    assert offline_baselines["rgb_minimum_distance_rule"]["correct"] == 8
    assert offline_baselines["rgb_minimum_distance_rule"]["denominator"] == 8
    assert offline_baselines["constant_no"]["correct"] == 4
    assert offline_baselines["constant_no"]["denominator"] == 8

    pair_input_audit = []
    for (pair, condition), variants in sorted(groups.items()):
        exact = len(variants) == 2 and variants["yes"]["model_input"] == variants["no"]["model_input"]
        if condition in ("visual_only", "geometry_augmented"):
            exact = exact and variants["yes"]["selected_frame_sha256_local_only"] == variants["no"]["selected_frame_sha256_local_only"]
        pair_input_audit.append({"pair_id": pair, "condition": condition,
                                 "opposing_full_history_inputs_byte_identity": bool(exact),
                                 "answerability_status": "PAIRWISE_AMBIGUITY_WITNESS" if exact else "UNASSESSED"})

    report = {
        "manifest_sha256": manifest_sha,
        "requests": len(manifest["requests"]),
        "unique_request_ids": len({r["request_id"] for r in manifest["requests"]}),
        "requests_by_condition": dict(Counter(r["condition_local_only"] for r in manifest["requests"])),
        "selected_file_hash_checks": file_checks,
        "geometry_observation_rows": geometry_rows,
        "unselected_frame_accesses": sum(len(row["unselected_frame_accesses"]) for row in access.values()),
        "access_log_histories": len(access),
        "pair_input_equality": pair_input_audit,
        "answerability_note": "Only exact identical-input/opposing-label pairs support pair-level ambiguity. Distinct inputs remain unassessed; no global answerability is inferred.",
        "status": "PASS_INTEGRITY_AND_SELECTED_FRAME_PROVENANCE; ENDPOINT_NOT_LIVE_VALIDATED",
    }
    (OUT / "preflight_validation_v2.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
