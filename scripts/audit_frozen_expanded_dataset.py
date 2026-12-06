#!/usr/bin/env python3
"""Read-only independent rerun of the frozen 19-pair automated audit.

The script writes only a new, versioned report under outputs/. It never changes
the dataset, frozen configuration, manifests, or prior validation reports.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from expanded_contact_dataset import (  # noqa: E402
    EXP_ROOT, PAIR_ROOT, design_configs, validate_batch,
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    design_path = ROOT / "configs/expanded_contact_study_v1.json"
    manifest_path = EXP_ROOT / "model_visible/request_manifest.jsonl"
    key_path = EXP_ROOT / "private/analysis_key.json"
    frozen_config = EXP_ROOT / "frozen_primary_config.json"
    report = validate_batch(design_configs(), PAIR_ROOT)
    request_rows = [json.loads(x) for x in manifest_path.read_text().splitlines() if x.strip()]
    key_rows = json.loads(key_path.read_text())
    expected_pairs = {f"P{i:03d}" for i in range(1, 20)}
    observed_pairs = {x["pair_id"] for x in key_rows}
    extra_checks = {
        "new_pair_ids_exactly_P001_to_P019": observed_pairs == expected_pairs,
        "request_count_exactly_152": len(request_rows) == 152,
        "analysis_key_count_exactly_152": len(key_rows) == 152,
        "public_manifest_has_no_labels": all(not ({"answer", "condition", "pair_id", "history_id"} & set(x)) for x in request_rows),
        "private_and_public_request_ids_match": {x["request_id"] for x in key_rows} == {x["request_id"] for x in request_rows},
        "frozen_config_reports_inference_disabled": json.loads(frozen_config.read_text()).get("model_inference_enabled") is False,
        "all_manifest_images_exist_and_hash_match": all(
            len(row["relative_frames"]) == row["frame_count"]
            and len(row["frame_sha256"]) == row["frame_count"]
            and all((ROOT / row["pair_directory"] / rel).is_file()
                    and sha256(ROOT / row["pair_directory"] / rel) == digest
                    for rel, digest in zip(row["relative_frames"], row["frame_sha256"]))
            for row in request_rows
        ),
    }
    report["additional_frozen_manifest_checks"] = extra_checks
    report["passes"] = report["passes"] and all(extra_checks.values())
    report["audit_metadata"] = {
        "audit_type": "read_only_full_rerun",
        "audited_utc": datetime.now(timezone.utc).isoformat(),
        "design_sha256": sha256(design_path),
        "public_manifest_sha256": sha256(manifest_path),
        "private_analysis_key_sha256": sha256(key_path),
        "frozen_primary_config_sha256": sha256(frozen_config),
        "prior_reports_modified": False,
        "dataset_modified": False,
        "human_review_performed": False,
        "model_inference_performed": False,
    }
    report["unresolved_human_properties"] = [
        "human answerability under E0/E1 and E2/E3 observations",
        "all possible trajectory-based visual shortcuts",
        "independent blinded reviewer judgments",
    ]
    out_dir = ROOT / "outputs/dataset_validation"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "expanded_contact_study_v1_readonly_audit_20261205.json"
    if out_path.exists():
        raise FileExistsError(f"Refusing to overwrite {out_path}")
    out_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({
        "report": str(out_path),
        "passes": report["passes"],
        "pair_count": report["pair_count"],
        "automated_pass_count": report["automated_pass_count"],
        "automated_fail_count": report["automated_fail_count"],
        "additional_frozen_manifest_checks": extra_checks,
        "per_pair_failures": {p["pair_id"]: p["errors"] for p in report["pairs"] if p["errors"]},
    }, indent=2))
    return 0 if report["passes"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
