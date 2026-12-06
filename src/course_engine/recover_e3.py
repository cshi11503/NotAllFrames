"""One-shot, fail-closed recovery driver for exactly the two frozen E3 OOMs."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.course_engine.runner import (
    _assert_adapter_input_is_blind,
    canonical_config_bytes,
    file_sha256,
    load_requests,
    make_prompt,
    parse_response,
    validate_real_run_gates,
)

ALLOWED = {
    "2c3b9b8915502748d15b081e",
    "4da6c50435273a33bcff68dc",
}
FROZEN_MANIFEST_SHA256 = "69802ba24cc23ceced4dae250232a92f7cc733ead48473fdd85872b8182e3b8f"
FROZEN_PROMPT = "During its pass around the blue bumper, does the red puck touch it?"
FROZEN_MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--automated-validation-gate", type=Path, required=True)
    ap.add_argument("--authorize-e3-recovery", action="store_true",
                    help="Required explicit authorization for paid real inference")
    args = ap.parse_args()
    if not args.authorize_e3_recovery:
        raise SystemExit("Blocked: recovery inference requires --authorize-e3-recovery")
    cfg_path = args.config.resolve()
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if cfg.get("execution_authorized") is not True:
        raise SystemExit("Blocked: set execution_authorized=true only after explicit execution approval")
    if cfg.get("model_revision") != FROZEN_MODEL_REVISION:
        raise SystemExit("Blocked: checkpoint revision differs from frozen experiment")
    if cfg.get("question") != FROZEN_PROMPT or cfg.get("prompt_mode") != "core":
        raise SystemExit("Blocked: frozen question/prompt mode mismatch")
    if cfg.get("max_new_tokens", 128) != 128:
        raise SystemExit("Blocked: generation setting must remain max_new_tokens=128")
    if cfg.get("attention_implementation") != "flash_attention_2":
        raise SystemExit("Blocked: this recovery driver is only for the declared FA2 amendment")
    validate_real_run_gates(
        cfg, True, None,
        automated_validation_gate_file=args.automated_validation_gate,
        require_local_weights=False,
    )
    root = Path(cfg["data_root"]).resolve()
    manifest = Path(cfg["input_manifest"])
    if not manifest.is_absolute():
        manifest = (Path.cwd() / manifest).resolve()
    if file_sha256(manifest) != FROZEN_MANIFEST_SHA256:
        raise SystemExit("Blocked: frozen input manifest SHA-256 mismatch")

    # Verify both prior failures are still the frozen OOM attempts. Never touch
    # or re-emit the six successful records.
    prior_path = Path(cfg["original_output_dir"]) / "raw_outputs.jsonl"
    if not prior_path.is_absolute():
        prior_path = (Path.cwd() / prior_path).resolve()
    prior = [json.loads(s) for s in prior_path.read_text(encoding="utf-8").splitlines() if s.strip()]
    prior_by_id = {r.get("request_id"): r for r in prior}
    if len(prior) != 8 or any(rid not in prior_by_id or not prior_by_id[rid].get("error")
                              or prior_by_id[rid].get("raw_output") for rid in ALLOWED):
        raise SystemExit("Blocked: original eight records do not show exactly the preserved failed E3 attempts")
    if any(r.get("error") for r in prior if r.get("request_id") not in ALLOWED):
        raise SystemExit("Blocked: prior run status differs from the accepted six-valid/two-failed record")
    frozen_run = json.loads((prior_path.parent / "run_config.json").read_text(encoding="utf-8"))
    frozen_config_path = Path("configs/course_modal_benchmark_automated_authorized.json")
    frozen_config = json.loads(frozen_config_path.read_text(encoding="utf-8"))
    frozen_config_sha = hashlib.sha256(canonical_config_bytes(frozen_config)).hexdigest()
    if frozen_run.get("config_sha256") != frozen_config_sha:
        raise SystemExit("Blocked: original frozen experiment config hash mismatch")
    for rid in ALLOWED:
        prior_row = prior_by_id[rid]
        if (prior_row.get("config_sha256") != frozen_config_sha
                or prior_row.get("prompt_sha256") != hashlib.sha256(
                    make_prompt(FROZEN_PROMPT, "core").encode()
                ).hexdigest()
                or prior_row.get("input_frame_count") != 32):
            raise SystemExit(f"Blocked: original failed request settings mismatch for {rid}")

    requests, join = load_requests(root, manifest, cfg["question"], "core")
    by_id = {r.request_id: r for r in requests}
    join_by_id = {r["request_id"]: r for r in join}
    if set(ALLOWED) - by_id.keys():
        raise SystemExit("Blocked: one or more frozen recovery IDs are absent")
    selected = [by_id[rid] for rid in sorted(ALLOWED)]
    for req in selected:
        _assert_adapter_input_is_blind(req)
        j = join_by_id[req.request_id]
        if j["condition"] != "E3" or j["frame_count"] != 32:
            raise SystemExit("Blocked: allowlisted request is not a 32-frame E3")
        if req.prompt != make_prompt(FROZEN_PROMPT, "core"):
            raise SystemExit("Blocked: prompt bytes differ from frozen core prompt")
        if [file_sha256(Path(p)) for p in req.ordered_frame_paths] != [
                row["input_frame_sha256"] for row in sorted(
                    [r for r in csv.DictReader(manifest.open(newline="", encoding="utf-8"))
                     if r["sample_id"] == j["sample_id"] and r["condition"] == "E3"],
                    key=lambda r: int(r["source_frame_index"]))]:
            raise SystemExit("Blocked: original E3 frame order or bytes differ")

    out = Path(cfg["output_dir"])
    if not out.is_absolute():
        out = (Path.cwd() / out).resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit("Blocked: recovery output directory is not empty; refusing overwrite")
    out.mkdir(parents=True, exist_ok=True)
    config_hash = hashlib.sha256(canonical_config_bytes(cfg)).hexdigest()
    (out / "recovery_config.json").write_text(json.dumps({
        "config_sha256": config_hash,
        "mock_only": False,
        "recovery_only": True,
        "allowed_request_ids": sorted(ALLOWED),
        "attention_implementation": "flash_attention_2",
        "frozen_original_config_sha256": frozen_config_sha,
        "frozen_input_manifest_sha256": FROZEN_MANIFEST_SHA256,
        "original_run_directory": str(Path(cfg["original_output_dir"]).resolve()),
        "created_utc": datetime.now(timezone.utc).isoformat(),
    }, indent=2) + "\n", encoding="utf-8")

    import modal
    remote_cls = modal.Cls.from_name(cfg["modal_app_name"], cfg["modal_class_name"])
    remote = remote_cls()
    raw_path = out / "recovery_attempts.jsonl"
    failures: list[str] = []
    for req in selected:
        diagnostics = None
        try:
            payloads = [Path(p).read_bytes() for p in req.ordered_frame_paths]
            result = remote.infer.remote(
                req.prompt, payloads, req.request_id, cfg["model_revision"]
            )
            diagnostics = {k: v for k, v in result.items() if k != "raw_output"}
            if result.get("ok") is not True:
                remote_error = result.get("error", {})
                raw = ""
                from src.course_engine.runner import ParsedResponse
                parsed = ParsedResponse("invalid_response", None, (), (), None, False,
                                        remote_error.get("message", "remote recovery error"))
                error = remote_error.get("message", "remote recovery error")
            else:
                raw, error = result["raw_output"], None
                parsed = parse_response(raw, "core")
                error = parsed.parse_error
        except Exception as exc:  # One attempt per ID; no automatic retries.
            raw = ""
            from src.course_engine.runner import ParsedResponse
            parsed = ParsedResponse("invalid_response", None, (), (), None, False, str(exc))
            error = str(exc)
        record = {
            "request_id": req.request_id,
            "config_sha256": config_hash,
            "model_id": cfg["model_id"],
            "model_revision": cfg["model_revision"],
            "prompt_version": req.prompt_version,
            "prompt_sha256": hashlib.sha256(req.prompt.encode()).hexdigest(),
            "input_frame_count": len(req.ordered_frame_paths),
            "ordered_frame_sha256": [file_sha256(Path(p)) for p in req.ordered_frame_paths],
            "raw_output": raw,
            "parsed_response": parsed.__dict__,
            "response_valid": parsed.valid,
            "error": error,
            "attention_implementation": "flash_attention_2",
            "remote_diagnostics": diagnostics,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "mock_only": False,
        }
        with raw_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
        if error:
            failures.append(req.request_id)
    print(json.dumps({
        "attempted_request_ids": sorted(ALLOWED),
        "failed_request_ids": failures,
        "output_dir": str(out),
        "mock_only": False,
    }, indent=2))
    return 2 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
