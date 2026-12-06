"""Create the inference review gate from real, locked reviews and an explicit decision.

This tool does not adjudicate scientific eligibility. A researcher must complete
the decision file from both independent reviewer returns and the frozen criteria.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RETURNS = ROOT / "data" / "review_returns"
REQUIRED_CRITERIA = (
    "E0_E1_insufficient_for_both_histories",
    "E2_E3_sufficient_and_distinguish_opposing_histories",
    "no_unresolved_shortcut_leakage",
    "complete_event_opportunity_and_negative_coverage",
    "matched_scene_state_and_technical_conditions",
    "no_unresolved_reviewer_disagreement_or_uncertainty",
    "frozen_geometry_manifest_and_offline_preflight_pass",
)
CHOICE_COLUMNS = {
    "stage1": {
        "answer_X_yes_no_insufficient": {"yes", "no", "insufficient", "insufficient_evidence"},
        "answer_Y_yes_no_insufficient": {"yes", "no", "insufficient", "insufficient_evidence"},
        "sufficiency_X_sufficient_insufficient_uncertain": {"sufficient", "insufficient", "uncertain"},
        "sufficiency_Y_sufficient_insufficient_uncertain": {"sufficient", "insufficient", "uncertain"},
        "pair_distinguishable_yes_no_uncertain": {"yes", "no", "uncertain"},
        "shortcut_leakage_yes_no_uncertain": {"yes", "no", "uncertain"},
        "initial_state_appears_matched_yes_no_uncertain": {"yes", "no", "uncertain"},
        "final_state_appears_matched_yes_no_uncertain": {"yes", "no", "uncertain"},
    },
    "stage2": {
        "answer_X_yes_no_insufficient": {"yes", "no", "insufficient", "insufficient_evidence"},
        "answer_Y_yes_no_insufficient": {"yes", "no", "insufficient", "insufficient_evidence"},
        "sufficiency_X_sufficient_insufficient_uncertain": {"sufficient", "insufficient", "uncertain"},
        "sufficiency_Y_sufficient_insufficient_uncertain": {"sufficient", "insufficient", "uncertain"},
        "initial_states_match_yes_no_uncertain": {"yes", "no", "uncertain"},
        "final_states_match_yes_no_uncertain": {"yes", "no", "uncertain"},
        "E1_excludes_event_evidence_yes_no_uncertain": {"yes", "no", "uncertain"},
        "E2_covers_event_yes_no_uncertain": {"yes", "no", "uncertain"},
        "E2_supports_both_answers_yes_no_uncertain": {"yes", "no", "uncertain"},
        "shortcut_leakage_yes_no_uncertain": {"yes", "no", "uncertain"},
    },
}


def normalize(value: str) -> str:
    return "_".join(value.strip().lower().replace("-", " ").split())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_response_sheet(reviewer: str, stage: str, path: Path) -> None:
    reviewer_num = "1" if reviewer == "R1" else "2"
    if stage == "stage1":
        template = ROOT / "data" / "synthetic_physics" / "reviewer_packets" / f"reviewer_{reviewer_num}_stage1" / "response_sheet.csv"
    else:
        template = ROOT / "data" / "synthetic_physics" / "reviewer_packets" / f"reviewer_{reviewer_num}_stage2_hold_until_lock" / "stage2_response_sheet.csv"
    with template.open(newline="", encoding="utf-8-sig") as stream:
        template_reader = csv.DictReader(stream)
        expected_header = template_reader.fieldnames
        expected_ids = {row["trial_id"].strip() for row in template_reader}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != expected_header:
            raise ValueError(f"{path} header differs from the frozen {stage} response sheet")
        rows = list(reader)
    received_ids = [row.get("trial_id", "").strip() for row in rows]
    if len(received_ids) != len(expected_ids) or len(set(received_ids)) != len(expected_ids) or set(received_ids) != expected_ids:
        raise ValueError(f"{path} trial IDs do not match the frozen {stage} sheet")
    for line_number, row in enumerate(rows, start=2):
        for column in expected_header:
            value = (row.get(column) or "").strip()
            if column == "shortcut_reason" and not value:
                leakage_column = ("shortcut_leakage_yes_no_uncertain" if stage == "stage1"
                                  else "shortcut_leakage_yes_no_uncertain")
                if normalize(row.get(leakage_column, "")) in {"yes", "uncertain"}:
                    raise ValueError(f"{path}:{line_number} needs a shortcut reason for yes/uncertain leakage")
                continue
            if not value:
                raise ValueError(f"{path}:{line_number} has an empty required field: {column}")
            allowed = CHOICE_COLUMNS[stage].get(column)
            if allowed is not None and normalize(value) not in allowed:
                raise ValueError(f"{path}:{line_number} has an invalid value for {column}: {value!r}")
        if stage == "stage1":
            try:
                confidence = float(row["confidence_X_1_to_5"])
                confidence_y = float(row["confidence_Y_1_to_5"])
            except ValueError as exc:
                raise ValueError(f"{path}:{line_number} confidence must be numeric from 1 to 5") from exc
            if not (1 <= confidence <= 5 and 1 <= confidence_y <= 5):
                raise ValueError(f"{path}:{line_number} confidence must be from 1 to 5")


def verify_lock(reviewer: str, stage: str) -> tuple[Path, str]:
    folder = RETURNS / reviewer
    csv_path = folder / f"{stage}.csv"
    sidecar = folder / f"{stage}.sha256"
    if not csv_path.is_file() or not sidecar.is_file():
        raise ValueError(f"Missing locked {stage} return or SHA-256 sidecar for {reviewer}")
    if csv_path.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH):
        raise ValueError(f"{csv_path} is writable; remove write permissions before gate creation")
    actual = sha256(csv_path)
    recorded = sidecar.read_text(encoding="ascii").split()[0]
    if recorded != actual:
        raise ValueError(f"SHA-256 mismatch for {csv_path}")
    verify_response_sheet(reviewer, stage, csv_path)
    return csv_path.resolve(), actual


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--eligibility-decision", type=Path)
    mode.add_argument("--check-stage1-pair", action="store_true",
                      help="verify both locked Stage 1 sheets; does not create a PASS gate")
    parser.add_argument("--output", type=Path, default=RETURNS / "reviewer_gate_PASS.json")
    args = parser.parse_args(argv)
    try:
        if args.check_stage1_pair:
            for reviewer in ("R1", "R2"):
                verify_lock(reviewer, "stage1")
            print("Both Stage 1 returns are schema-valid, SHA-256-verified, and read-only. Stage 2 may now be released reviewer-by-reviewer.")
            return 0

        decision_path = args.eligibility_decision.expanduser().resolve()
        decision = json.loads(decision_path.read_text(encoding="utf-8"))
        if decision.get("pair_eligibility") != "PASS":
            raise ValueError("pair_eligibility must be explicitly set to PASS")
        reviewer_decisions = decision.get("reviewers", {})
        for reviewer in ("R1", "R2"):
            item = reviewer_decisions.get(reviewer, {})
            if item.get("stage1_criteria") != "PASS" or item.get("stage2_criteria") != "PASS":
                raise ValueError(f"Both stages for {reviewer} must be independently reviewed and marked PASS")
        criteria = decision.get("criteria", {})
        failed = [name for name in REQUIRED_CRITERIA if criteria.get(name) is not True]
        if failed:
            raise ValueError("Frozen eligibility criteria not all marked true: " + ", ".join(failed))
        if not isinstance(decision.get("decision_notes"), str) or not decision["decision_notes"].strip():
            raise ValueError("decision_notes must identify the basis for the explicit researcher eligibility decision")

        reviewer_records = []
        for reviewer in ("R1", "R2"):
            stage1_path, stage1_hash = verify_lock(reviewer, "stage1")
            stage2_path, stage2_hash = verify_lock(reviewer, "stage2")
            reviewer_records.append({
                "code": reviewer,
                "stage1_locked_path": str(stage1_path),
                "stage1_locked_sha256": stage1_hash,
                "stage2_locked_path": str(stage2_path),
                "stage2_locked_sha256": stage2_hash,
            })

        output_path = args.output.expanduser()
        if not output_path.is_absolute():
            output_path = (ROOT / output_path).resolve()
        gate = {
            "status": "PASS",
            "pair_eligibility": "PASS",
            "reviewer_count": 2,
            "reviewers": reviewer_records,
            "eligibility_decision_sha256": sha256(decision_path),
            "created_utc": datetime.now(timezone.utc).isoformat(),
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        fd = os.open(output_path, flags, 0o444)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(gate, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        print(f"Created PASS gate from verified locked returns: {output_path}")
        print(f"Eligibility decision SHA-256: {gate['eligibility_decision_sha256']}")
        return 0
    except (OSError, json.JSONDecodeError, ValueError, KeyError, IndexError) as exc:
        print(f"PASS gate not created: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
