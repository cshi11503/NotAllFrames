"""Reconcile one-shot client attempts with durable Modal results; never resubmits."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "method_dev"))
from course_engine.runner import parse_response  # noqa: E402
from geometry_guided_v2.score_pilot_v2 import score  # noqa: E402

PILOT = ROOT / "outputs/method_development/geometry_guided_v2/pilot_v2"
RUN = PILOT / "formal_run_v2_2026-12-06"


def main() -> None:
    manifest_path = PILOT / "pilot_manifest_v2.json"
    manifest = json.loads(manifest_path.read_text())
    client_rows = [json.loads(line) for line in (RUN / "responses.jsonl").read_text().splitlines() if line.strip()]
    client_by_id = {row["request_id"]: row for row in client_rows}
    if len(client_by_id) != len(client_rows):
        raise ValueError("duplicate client request IDs")
    local_recovery = RUN / "recovery"
    remote_by_id = {}
    for path in local_recovery.glob("*.remote_result.json"):
        row = json.loads(path.read_text())
        remote_by_id[row["request_id"]] = row
    request_by_id = {r["request_id"]: r for r in manifest["requests"]}
    if set(remote_by_id) - set(request_by_id) or set(client_by_id) != set(request_by_id):
        raise ValueError("reconciliation IDs do not match the 24-request manifest/client ledger")

    statuses, effective = [], []
    for request_id in [r["request_id"] for r in manifest["requests"]]:
        request = request_by_id[request_id]
        client = client_by_id[request_id]
        remote = remote_by_id.get(request_id)
        if remote is not None:
            if not remote.get("ok"):
                raise ValueError(f"remote durable result is not successful: {request_id}")
            parsed = parse_response(remote.get("raw_output", ""), "core")
            rec = {**remote, "parser_valid": bool(parsed.valid),
                   "parsed_answer": parsed.answer,
                   "condition_local_only": request["condition_local_only"],
                   "pair_id_local_only": request["pair_id_local_only"],
                   "history_id_local_only": request["history_id_local_only"],
                   "recovered_from_remote_volume": True}
            effective.append(rec)
            status = "remote_generation_completed_and_recovered"
        elif client.get("ok"):
            parsed = parse_response(client.get("raw_output", ""), "core")
            rec = {**client, "parser_valid": bool(parsed.valid), "parsed_answer": parsed.answer,
                   "recovered_from_remote_volume": False}
            effective.append(rec)
            status = "client_response_received"
        else:
            status = "no_durable_remote_result; no retry"
        statuses.append({"request_id": request_id,
            "condition": request["condition_local_only"],
            "pair_id": request["pair_id_local_only"],
            "history_id": request["history_id_local_only"],
            "status": status,
            "client_attempt_ok": bool(client.get("ok")),
            "client_error": client.get("client_error"),
            "durable_remote_result": remote is not None,
            "parser_valid": (effective[-1]["parser_valid"] if remote is not None or client.get("ok") else None)})

    out = RUN / "reconciliation"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "effective_remote_successes.jsonl").open("x", encoding="utf-8") as f:
        for row in effective:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    summary = {
        "manifest_sha256": __import__("hashlib").sha256(manifest_path.read_bytes()).hexdigest(),
        "expected_unique_requests": 24,
        "client_attempt_rows": len(client_rows),
        "remote_durable_results": len(remote_by_id),
        "effective_success_responses": len(effective),
        "valid_parsed_successes": sum(r["parser_valid"] for r in effective),
        "invalid_parsed_successes": sum(not r["parser_valid"] for r in effective),
        "no_durable_remote_result": sum(r["status"].startswith("no_durable") for r in statuses),
        "automatic_retries": 0,
        "statuses": statuses,
        "interpretation": "The 24-ID client ledger records one submission attempt per ID. Only IDs with a durable result are counted as generated model responses; missing durable results are not treated as model answers and were not retried.",
    }
    (out / "request_status_reconciliation.json").write_text(json.dumps(summary, indent=2) + "\n")
    key = json.loads((PILOT / "private_scoring_key_v2.json").read_text())["rows"]
    partial = score(key, effective)
    (out / "partial_scoring.json").write_text(json.dumps(partial, indent=2) + "\n")
    print(json.dumps({k: summary[k] for k in ("expected_unique_requests", "client_attempt_rows",
          "remote_durable_results", "effective_success_responses", "valid_parsed_successes",
          "no_durable_remote_result")}, indent=2))


if __name__ == "__main__":
    main()
