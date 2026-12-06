"""Run FA2-only synthetic compatibility and benchmark-size memory smoke tests."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import modal

from src.course_engine.modal_app import (
    MODEL_REVISION,
    _png_solid_square,
    _smoke_prompt,
)
from src.course_engine.runner import parse_response

BASELINE = Path("outputs/modal_smoke/synthetic_smoke_20261205T014046Z.jsonl")
OUTPUT = Path("outputs/modal_smoke")


def payloads(count: int, width: int, height: int) -> list[bytes]:
    return [
        _png_solid_square(i % 2 == 0 or (count == 32 and i == 31), i, width, height)
        for i in range(count)
    ]


def main() -> int:
    baseline_rows = [json.loads(s) for s in BASELINE.read_text().splitlines() if s.strip()]
    baseline_by_hashes = {tuple(r["ordered_frame_sha256"]): r for r in baseline_rows}
    fa2 = modal.Cls.from_name(
        "seeing-enough-qwen25vl-e3-recovery-fa2", "Qwen25VLE3RecoveryFA2"
    )()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = OUTPUT / f"fa2_synthetic_compatibility_{stamp}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    cases = [(1, 96, 96), (16, 96, 96), (32, 96, 96), (32, 1280, 720)]
    with out.open("x", encoding="utf-8") as log:
        semantic_mismatches = []
        baseline_covered = 0
        for count, width, height in cases:
            frames = payloads(count, width, height)
            hashes = [hashlib.sha256(b).hexdigest() for b in frames]
            expected_yes = bool(count == 1 or count == 32)
            prompt = _smoke_prompt()
            started = time.perf_counter()
            fa2_result = fa2.smoke_infer.remote(prompt, frames, MODEL_REVISION)
            elapsed = time.perf_counter() - started
            if not fa2_result.get("ok"):
                row = {
                    "synthetic_smoke_only": True,
                    "not_course_empirical": True,
                    "case": f"{count}x{width}x{height}",
                    "status": "remote_error",
                    "remote_error": fa2_result.get("error"),
                    "runtime_diagnostics": fa2_result.get("runtime_diagnostics"),
                }
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                log.flush()
                print(json.dumps(row, ensure_ascii=False))
                raise SystemExit("FA2 synthetic smoke failed; stopping without E3 recovery")
            if fa2_result["received_frame_sha256"] != hashes:
                raise RuntimeError("FA2 smoke input bytes/order failed integrity check")
            if (fa2_result.get("resolved_text_attention") != "flash_attention_2"
                    or fa2_result.get("visual_attention_class") != "Qwen2_5_VLVisionFlashAttention2"
                    or fa2_result.get("parameter_dtype") != "torch.bfloat16"
                    or fa2_result.get("model_revision") != MODEL_REVISION
                    or not fa2_result.get("cuda_available")
                    or "L40S" not in str(fa2_result.get("gpu_name"))):
                raise RuntimeError("FA2/BF16/L40S runtime configuration failed closed")
            parsed = parse_response(fa2_result["raw_output"])
            if not parsed.valid:
                raise RuntimeError(f"FA2 smoke returned an invalid response: {parsed.parse_error}")
            # Reuse the historical SDPA output when the exact same synthetic
            # bytes and ordering exist. For the full-resolution 32-frame stress
            # case there is intentionally no SDPA comparison/run.
            baseline = baseline_by_hashes.get(tuple(hashes))
            baseline_answer = None
            answer_match = None
            raw_text_match = None
            if baseline is not None:
                baseline_covered += 1
                base_parsed = baseline["parsed_response"]
                baseline_answer = base_parsed["answer"]
                answer_match = parsed.answer == baseline_answer
                raw_text_match = fa2_result["raw_output"] == baseline["raw_output"]
                if not answer_match:
                    semantic_mismatches.append({
                        "case": f"{count}x{width}x{height}",
                        "sdpa_answer": baseline_answer,
                        "fa2_answer": parsed.answer,
                    })
            if count == 32 and width == 1280 and fa2_result["peak_reserved_gib"] > 40:
                raise RuntimeError("Full-resolution FA2 smoke exceeded the 40-GiB memory safety ceiling")
            row = {
                "status": "valid",
                "synthetic_smoke_only": True,
                "not_course_empirical": True,
                "case": f"{count}x{width}x{height}",
                "frame_count": count,
                "dimensions": [width, height],
                "expected_yes_local_only": expected_yes,
                "ordered_frame_sha256": hashes,
                "raw_output": fa2_result["raw_output"],
                "parsed_response": parsed.__dict__,
                "baseline_sdpa_answer": baseline_answer,
                "parsed_answer_matches_baseline": answer_match,
                "raw_text_matches_baseline": raw_text_match,
                "end_to_end_seconds": elapsed,
                **{k: v for k, v in fa2_result.items() if k != "raw_output"},
            }
            log.write(json.dumps(row, ensure_ascii=False) + "\n")
            log.flush()
            print(json.dumps({k: row[k] for k in (
                "case", "parsed_response", "baseline_sdpa_answer",
                "parsed_answer_matches_baseline", "raw_text_matches_baseline",
                "end_to_end_seconds", "gpu_name", "gpu_total_memory_gib",
                "cuda_available", "torch_version", "transformers_version",
                "flash_attn_version", "model_revision", "dtype",
                "resolved_attention_implementation", "visual_attention_class",
                "peak_allocated_gib", "peak_reserved_gib",
            )}, ensure_ascii=False))
    print(json.dumps({"smoke_log": str(out.resolve()), "cases": len(cases), "synthetic_only": True}))
    if baseline_covered != 3:
        raise SystemExit(f"Expected three matched SDPA synthetic baseline cases; found {baseline_covered}")
    if semantic_mismatches:
        print(json.dumps({"compatibility": "FAILED_SEMANTIC_DIFFERENCE", "differences": semantic_mismatches}))
        raise SystemExit("FA2 synthetic answers differ from SDPA baseline; stopping without E3 recovery")
    print(json.dumps({"compatibility": "PASS", "matched_baseline_cases": baseline_covered,
                      "raw_text_identity_required": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
