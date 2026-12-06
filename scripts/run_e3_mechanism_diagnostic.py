#!/usr/bin/env python3
"""Validate and run exactly the approved 48 E3-mechanism requests once each."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from course_engine.runner import make_prompt, parse_response  # noqa: E402

RUN = ROOT / "outputs/expanded_primary_h200_20261205"
MECH = RUN / "analysis_e3_failure_mechanism"
PUBLIC = MECH / "mechanism_diagnostic_public_manifest.json"
PRIVATE = MECH / "mechanism_diagnostic_private_key.json"
PRIMARY_RAW = RUN / "raw_outputs.jsonl"
ANALYSIS_KEY = ROOT / "data/synthetic_physics/expanded_contact_study_v1/private/analysis_key.json"
DESIGN = ROOT / "configs/expanded_contact_study_v1.json"
OUTPUT = MECH / "diagnostic_run"
ALLOWLIST = MECH / "e3_mechanism_allowlist.json"
APP_NAME = "seeing-enough-e3-mechanism-h200-sdpa"
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
OBSERVED_RATE_USD_PER_SECOND = 0.001849
PLANNING_BUDGET_USD = 5.0
RATE_MARGIN_BUDGET_USD = 4.65


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha(path: Path) -> str:
    return sha(path.read_bytes())


def canonical_sha(obj: Any) -> str:
    return sha(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode())


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        f.flush()


def load_inputs() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    return (json.loads(PUBLIC.read_text()), json.loads(PRIVATE.read_text()),
            json.loads(ANALYSIS_KEY.read_text()), read_jsonl(PRIMARY_RAW))


def validate_frozen_plan() -> dict[str, Any]:
    manifest, private_obj, analysis_key, primary = load_inputs()
    priv = private_obj["records"]
    if manifest.get("status") != "DESIGN_ONLY_NOT_AUTHORIZED_FOR_INFERENCE":
        raise ValueError("Unexpected mechanism manifest status")
    if manifest.get("new_request_count") != 48 or len(manifest.get("requests", [])) != 48 or len(priv) != 48:
        raise ValueError("Expected exactly 48 new requests and 48 private score rows")
    if canonical_sha(manifest["requests"]) != manifest.get("input_manifest_sha256"):
        raise ValueError("Diagnostic public manifest hash mismatch")
    req_by = {r["request_id"]: r for r in manifest["requests"]}
    key_by_id = {r["request_id"]: r for r in priv}
    if len(req_by) != 48 or set(req_by) != set(key_by_id):
        raise ValueError("Public/private request ID sets do not match uniquely")
    if manifest["new_requests_by_condition"] != {
        "E2_REPEAT_32": 8, "E2_PLUS_MATCHED_ENDPOINT_32": 8,
        "E3_SAME_SET_EVENT_FIRST_32": 8, "E3_SAME_SET_EVENT_LAST_32": 8,
        "E2_LOGICAL_NEGATION_16": 8, "E3_LOGICAL_NEGATION_32": 8,
    }:
        raise ValueError("Diagnostic condition inventory differs from the approved six-condition design")
    primary_by_id = {r["request_id"]: r for r in primary}
    analysis_by = {(r["pair_id"], r["history_id"], r["condition"]): r for r in analysis_key}
    reused = manifest["reused_existing_request_ids_not_rerun"]
    if len(reused) != 16 or not set(reused) <= set(primary_by_id):
        raise ValueError("The 16 E2/E3 reference rows are absent or altered")
    reused_by_condition = {condition: [primary_by_id[rid] for rid in reused
                                       if primary_by_id[rid].get("condition") == condition]
                           for condition in ("E2", "E3")}
    if len(reused_by_condition["E2"]) != 8 or len(reused_by_condition["E3"]) != 8:
        raise ValueError("Expected eight original E2 and eight original E3 reference rows")
    if any(not row.get("response_valid") for row in reused_by_condition["E2"]):
        raise ValueError("One or more reused E2 reference rows are unexpectedly invalid")
    # Preserve and reuse original E3 parser failures as failures; never repair or rerun them.

    histories_by_pair: dict[str, set[str]] = {}
    for row in priv:
        histories_by_pair.setdefault(row["pair_id"], set()).add(row["history_id"])
    if sorted(histories_by_pair) != ["P001", "P006", "P008", "P019"] or any(len(v) != 2 for v in histories_by_pair.values()):
        raise ValueError("Selected diagnostic pairs/histories differ from the frozen parameter-selected sample")

    allow = {}
    for rid, request in req_by.items():
        score = key_by_id[rid]
        condition = score["diagnostic_condition"]
        pair, history = score["pair_id"], score["history_id"]
        source_rows = {c: analysis_by[(pair, history, c)] for c in ("E0", "E2", "E3")}
        e0, e2, e3 = source_rows["E0"], source_rows["E2"], source_rows["E3"]
        pair_directory = e2["pair_directory"]

        def hashes(src: dict[str, Any]) -> list[str]:
            values = []
            for rel in src["relative_frames"]:
                p = (ROOT / src["pair_directory"] / rel).resolve()
                if ROOT.resolve() not in p.parents or not p.is_file():
                    raise ValueError(f"Unsafe/missing frozen image path: {p}")
                values.append(file_sha(p))
            return values

        e0_hashes, e2_hashes, e3_hashes = hashes(e0), hashes(e2), hashes(e3)
        if len(e0_hashes) != 1 or len(e2_hashes) != 16 or len(e3_hashes) != 32:
            raise ValueError(f"Unexpected frozen frame counts for {pair}/{history}")
        e3_event_indices = set(e2["source_frame_indices"])
        off_indices = [i for i, idx in enumerate(e3["source_frame_indices"]) if idx not in e3_event_indices]
        off_rows = [e3_hashes[i] for i in off_indices]
        expected_hashes = {
            "E2_REPEAT_32": e2_hashes + e2_hashes,
            "E2_PLUS_MATCHED_ENDPOINT_32": e2_hashes + [e0_hashes[0]] * 16,
            "E3_SAME_SET_EVENT_FIRST_32": e2_hashes + off_rows,
            "E3_SAME_SET_EVENT_LAST_32": off_rows + e2_hashes,
            "E2_LOGICAL_NEGATION_16": e2_hashes,
            "E3_LOGICAL_NEGATION_32": e3_hashes,
        }[condition]
        if request["ordered_frame_sha256"] != expected_hashes:
            raise ValueError(f"Frame order/hash mismatch in {condition}/{pair}/{history}")
        if len(request["ordered_frames"]) != len(expected_hashes):
            raise ValueError(f"Frame path count differs from hashes in {rid}")
        for frame, expected_hash in zip(request["ordered_frames"], expected_hashes):
            fpath = (ROOT / pair_directory / frame["source_relative_path"]).resolve()
            if not fpath.is_file() or file_sha(fpath) != expected_hash or frame["source_sha256"] != expected_hash:
                raise ValueError(f"Current file bytes differ from frozen diagnostic manifest: {fpath}")
        question = manifest["original_question"] if score["answer_mapping"] == "original_semantics" else manifest["logical_negation_question"]
        if request["question"] != question or request["prompt"] != make_prompt(question, "core"):
            raise ValueError(f"Question/prompt mismatch in {rid}")
        if sha(request["prompt"].encode()) != request["prompt_sha256"]:
            raise ValueError(f"Prompt hash mismatch in {rid}")
        rid_material = {"condition": condition, "history_id": history,
                        "frame_sha256": expected_hashes, "prompt_sha256": request["prompt_sha256"]}
        if hashlib.sha256(json.dumps(rid_material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:24] != rid:
            raise ValueError(f"Opaque request ID derivation mismatch for {rid}")
        original_answer = analysis_by[(pair, history, "E2")]["answer"]
        expected_answer = ({"yes": "no", "no": "yes"}[original_answer]
                           if score["answer_mapping"] == "negated_answer_mapping" else original_answer)
        if score["original_ground_truth"] != original_answer or score["scoring_ground_truth"] != expected_answer:
            raise ValueError(f"Ground-truth/reversed-label mapping mismatch in private key for {rid}")
        allow[rid] = {"frame_count": len(expected_hashes), "frame_sha256": expected_hashes}

    # Matched common endpoint check for selected pairs.
    for pair, histories in histories_by_pair.items():
        endpoints = [hashes(analysis_by[(pair, h, "E0")])[0] for h in sorted(histories)]
        if len(set(endpoints)) != 1:
            raise ValueError(f"Matched E0 endpoint hashes differ in {pair}")

    allowlist = {"study_id": manifest["study_id"], "request_count": 48, "requests": allow}
    ALLOWLIST.write_text(json.dumps(allowlist, indent=2) + "\n")
    return {
        "status": "PASS", "request_count": 48, "selected_pairs": sorted(histories_by_pair),
        "request_ids_unique": True, "all_source_file_hashes_verified": True,
        "matched_endpoint_hashes_verified": True, "frame_order_and_variant_rules_verified": True,
        "prompt_and_question_semantics_verified": True, "reversed_ground_truth_labels_verified": True,
        "reused_reference_count": 16, "model_input_excludes_labels_and_condition_metadata": True,
        "manifest_hash": manifest["input_manifest_sha256"], "allowlist_hash": file_sha(ALLOWLIST),
        "private_key_hash": file_sha(PRIVATE), "original_raw_output_hash": file_sha(PRIMARY_RAW),
    }


def modal_billing() -> dict[str, Any]:
    cli = ROOT / ".venv-modal/bin/modal"
    result = subprocess.run([str(cli), "billing", "summary", "--for", "this month", "--json"],
                            check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def deploy() -> None:
    cli = ROOT / ".venv-modal/bin/modal"
    subprocess.run([str(cli), "deploy", "src/course_engine/modal_app_e3_mechanism.py"],
                   cwd=ROOT, check=True)


def execute() -> None:
    import modal

    preflight = validate_frozen_plan()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    records_path = OUTPUT / "execution_records.jsonl"
    raw_path = OUTPUT / "raw_outputs.jsonl"
    status_path = OUTPUT / "execution_status.json"
    manifest = json.loads(PUBLIC.read_text())
    resuming = status_path.exists()
    if resuming:
        previous = json.loads(status_path.read_text())
        if previous.get("status") != "stopped_budget_guard" or not records_path.is_file() or not raw_path.is_file():
            raise FileExistsError(f"Refusing unexpected diagnostic resume state: {previous.get('status')}")
        baseline_path = OUTPUT / "billing_baseline.json"
        baseline = json.loads(baseline_path.read_text())
    else:
        baseline = modal_billing()
        (OUTPUT / "billing_baseline.json").write_text(json.dumps(baseline, indent=2) + "\n")
    baseline_metered = float(baseline["metered_cost"])
    estimate = manifest["resource_estimate_not_execution_authorization"]
    if estimate["planning_cost_range_usd"][1] > PLANNING_BUDGET_USD:
        raise RuntimeError("Frozen estimate exceeds the approved $5 planning budget")
    if resuming:
        status = previous
        status["status"] = "resuming_authorized_remaining_requests"
        status["resumed_utc"] = datetime.now(timezone.utc).isoformat()
        status["preflight_revalidated"] = preflight
        status["planning_budget_warning"] = True
        status["provider_enforced_cap"] = False
        status_path.write_text(json.dumps(status, indent=2) + "\n")
    else:
        status = {"status": "preflight_passed_deploying", "preflight": preflight,
                  "billing_baseline_metered_usd": baseline_metered,
                  "planning_budget_usd_not_enforced": PLANNING_BUDGET_USD,
                  "provider_enforced_cap": False, "config": manifest["frozen_model_and_runtime"],
                  "started_utc": datetime.now(timezone.utc).isoformat(), "attempted": 0, "completed": 0}
        status_path.write_text(json.dumps(status, indent=2) + "\n")
        deploy()
    cls = modal.Cls.from_name("seeing-enough-e3-mechanism-h200-sdpa", "E3MechanismDiagnostic")
    remote = cls()
    private = json.loads(PRIVATE.read_text())["records"]
    private_by_id = {r["request_id"]: r for r in private}
    analysis_key = json.loads(ANALYSIS_KEY.read_text())
    pair_dir_by_history = {(r["pair_id"], r["history_id"]): r["pair_directory"] for r in analysis_key}
    seen = set()
    started = time.monotonic()
    request_rows = manifest["requests"]
    prior_events = read_jsonl(records_path) if records_path.is_file() else []
    prior_started_list = [x["request_id"] for x in prior_events if x.get("event") == "attempt_started"]
    prior_started = set(prior_started_list)
    prior_completed = {x["request_id"] for x in prior_events if x.get("event") == "attempt_result"}
    if not prior_completed <= prior_started or len(prior_started_list) != len(prior_started):
        raise ValueError("Execution journal is inconsistent or contains duplicate starts")
    # A started request is never resent, even if its result was lost.
    attempted_ids = set(prior_started)
    completed_ids = set(prior_completed)
    if not attempted_ids <= set(private_by_id):
        raise ValueError("Execution journal includes IDs outside the frozen allowlist")
    estimate_sec_per_req = {"E2_REPEAT_32": 64.26250178518421,
                            "E2_PLUS_MATCHED_ENDPOINT_32": 64.26250178518421,
                            "E3_SAME_SET_EVENT_FIRST_32": 64.26250178518421,
                            "E3_SAME_SET_EVENT_LAST_32": 64.26250178518421,
                            "E2_LOGICAL_NEGATION_16": 16.7867842944737,
                            "E3_LOGICAL_NEGATION_32": 64.26250178518421}
    for index, request in enumerate(request_rows, 1):
        rid = request["request_id"]
        if rid in attempted_ids:
            continue
        if rid in seen:
            raise RuntimeError(f"Duplicate request would be attempted: {rid}")
        seen.add(rid)
        private_row = private_by_id[rid]
        pair_dir = pair_dir_by_history[(private_row["pair_id"], private_row["history_id"])]
        payloads = [(ROOT / pair_dir / frame["source_relative_path"]).read_bytes() for frame in request["ordered_frames"]]
        if [sha(x) for x in payloads] != request["ordered_frame_sha256"]:
            raise RuntimeError(f"Frame hashes changed after preflight for {rid}")
        absolute_attempt_index = len(attempted_ids) + 1
        append_jsonl(records_path, {"event": "attempt_started", "index": absolute_attempt_index, "request_id": rid,
                                    "started_utc": datetime.now(timezone.utc).isoformat(),
                                    "frame_count": len(payloads), "ordered_frame_sha256": request["ordered_frame_sha256"]})
        status["attempted"] = absolute_attempt_index
        status["status"] = "running"
        status["last_request_id"] = rid
        status["updated_utc"] = datetime.now(timezone.utc).isoformat()
        status_path.write_text(json.dumps(status, indent=2) + "\n")
        try:
            response_json = remote.infer.remote(rid, request["prompt"], payloads, request["ordered_frame_sha256"])
            response = json.loads(response_json)
            if response.get("ok") is not True:
                row = {"request_id": rid, "ok": False, "error": response.get("error"),
                       "diagnostics": response.get("diagnostics"), "mock_only": False}
            else:
                parsed = parse_response(response["raw_output"], "core")
                row = {"request_id": rid, "ok": True, "raw_output": response["raw_output"],
                       "parsed_response": parsed.__dict__, "response_valid": parsed.valid,
                       "semantic_answer_from_frozen_parser": parsed.answer,
                       "diagnostics": response["diagnostics"], "mock_only": False,
                       "completed_utc": datetime.now(timezone.utc).isoformat()}
        except BaseException as exc:
            # This attempt is not retried because remote completion may be ambiguous.
            row = {"request_id": rid, "ok": False,
                   "error": {"error_type": type(exc).__name__, "message": str(exc)},
                   "transport_failure_no_retry": True, "mock_only": False,
                   "completed_utc": datetime.now(timezone.utc).isoformat()}
        append_jsonl(raw_path, row)
        append_jsonl(records_path, {"event": "attempt_result", "request_id": rid,
                                    "ok": row["ok"], "response_valid": row.get("response_valid"),
                                    "completed_utc": row["completed_utc"]})
        completed_ids.add(rid)
        attempted_ids.add(rid)
        status["attempted"] = len(attempted_ids)
        status["completed"] = len(completed_ids)
        status["updated_utc"] = datetime.now(timezone.utc).isoformat()
        status["last_ok"] = row["ok"]
        elapsed = time.monotonic() - started
        status["elapsed_seconds"] = elapsed
        status_path.write_text(json.dumps(status, indent=2) + "\n")
        if len(attempted_ids) % 8 == 0 or len(attempted_ids) == 48:
            billing = modal_billing()
            delta = float(billing["metered_cost"]) - baseline_metered
            remaining = [x for x in request_rows if x["request_id"] not in attempted_ids]
            future_sec = sum(estimate_sec_per_req[private_by_id[x["request_id"]]["diagnostic_condition"]] for x in remaining)
            projected = delta + future_sec * OBSERVED_RATE_USD_PER_SECOND + 0.30
            print(json.dumps({"progress": index, "total": 48, "metered_delta_usd": delta,
                              "projected_total_usd_with_overhead": projected, "elapsed_seconds": elapsed}), flush=True)
            (OUTPUT / f"billing_checkpoint_{index:02d}.json").write_text(json.dumps(billing, indent=2) + "\n")
            status.update({"observed_metered_delta_usd": delta,
                           "projected_total_usd_with_overhead": projected,
                           "planning_budget_warning": projected > PLANNING_BUDGET_USD})
            status_path.write_text(json.dumps(status, indent=2) + "\n")

    status["status"] = "all_48_attempted" if len(attempted_ids) == 48 else "partial_no_retry"
    status["finished_utc"] = datetime.now(timezone.utc).isoformat()
    status["elapsed_seconds"] = time.monotonic() - started
    final_bill = modal_billing()
    status["billing_after"] = final_bill
    status["observed_incremental_metered_cost_usd"] = float(final_bill["metered_cost"]) - baseline_metered
    status_path.write_text(json.dumps(status, indent=2) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--preflight", action="store_true")
    group.add_argument("--execute", action="store_true")
    args = ap.parse_args()
    if args.preflight:
        result = validate_frozen_plan()
        print(json.dumps(result, indent=2))
        return
    execute()


if __name__ == "__main__":
    main()
