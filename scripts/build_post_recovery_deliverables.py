from __future__ import annotations

import csv
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ORIGINAL = ROOT / "outputs/course_qwen_modal_exploratory_auto_20261205"
RECOVERY = ROOT / "outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run4_serialized"
OUT = ROOT / "outputs/course_qwen_modal_exploratory_auto_20261205_post_h200"
OUT.mkdir(parents=True, exist_ok=True)
FIG = DOCS / "figures/e2_e3_sufficient_accuracy_post_h200.svg"
FIG.parent.mkdir(parents=True, exist_ok=True)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


recovery_rows = read_jsonl(RECOVERY / "recovery_attempts.jsonl")
assert len(recovery_rows) == 2
assert {r["request_id"] for r in recovery_rows} == {
    "2c3b9b8915502748d15b081e", "4da6c50435273a33bcff68dc"
}
assert all(r["response_valid"] and r["parsed_response"]["answer"] == "no" for r in recovery_rows)
assert all(r["remote_diagnostics"]["preflight_passed"] for r in recovery_rows)

original_raw = read_jsonl(ORIGINAL / "raw_outputs.jsonl")
original_analysis = read_jsonl(ORIGINAL / "analysis_rows.jsonl")
original_predictions = read_jsonl(ORIGINAL / "predictions.jsonl")
rec_by_id = {r["request_id"]: r for r in recovery_rows}
anal_by_id = {r["request_id"]: r for r in original_analysis}
pred_by_id = {r["request_id"]: r for r in original_predictions}

# This merged view uses the successful recovery as the effective response while
# retaining the original failed attempt and its exact hash in a provenance field.
merged_raw = []
for old in original_raw:
    rid = old["request_id"]
    if rid not in rec_by_id:
        merged_raw.append(old)
        continue
    new = dict(rec_by_id[rid])
    new["supersedes_original_failed_attempt"] = True
    new["original_failed_attempt_error"] = old.get("error")
    new["original_failed_attempt_raw_sha256"] = hashlib.sha256(
        json.dumps(old, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    merged_raw.append(new)
write_jsonl(OUT / "merged_raw_outputs.jsonl", merged_raw)

merged_analysis = []
for row in original_analysis:
    updated = dict(row)
    if row["request_id"] in rec_by_id:
        r = rec_by_id[row["request_id"]]
        parsed = r["parsed_response"]
        updated.update({
            "answer": parsed["answer"],
            "confidence": parsed["confidence"],
            "observed_evidence": parsed["observed_evidence"],
            "missing_evidence": parsed["missing_evidence"],
            "requested_observation": parsed["requested_observation"],
            "explanation": parsed["explanation"],
            "response_valid": True,
            "parse_error": None,
            "execution_environment": "H200_BF16_SDPA_recovery",
            "recovery_attempt_path": str(RECOVERY / "recovery_attempts.jsonl"),
        })
    merged_analysis.append(updated)
write_jsonl(OUT / "merged_analysis_rows.jsonl", merged_analysis)

merged_predictions = []
for row in original_predictions:
    updated = dict(row)
    if row["request_id"] in rec_by_id:
        r = rec_by_id[row["request_id"]]
        updated.update(r["parsed_response"])
        updated["execution_environment"] = "H200_BF16_SDPA_recovery"
    merged_predictions.append(updated)
write_jsonl(OUT / "merged_predictions.jsonl", merged_predictions)

by_condition: dict[str, list[dict]] = {}
for row in merged_analysis:
    by_condition.setdefault(row["condition"], []).append(row)
condition_rows = []
for condition in ("E0", "E1", "E2", "E3"):
    rows = by_condition[condition]
    valid = [r for r in rows if r["response_valid"]]
    correct = sum(r["answer"] == r["ground_truth_answer"] for r in valid)
    sufficient = [r for r in valid if r["answerability"] == "sufficient"]
    correct_sufficient = sum(r["answer"] == r["ground_truth_answer"] for r in sufficient)
    abstain = sum(r["answer"] == "insufficient_evidence" for r in valid)
    unsupported = sum(r["answer"] in {"yes", "no"} and r["answerability"] == "insufficient" for r in valid)
    condition_rows.append({
        "condition": condition,
        "expected": len(rows),
        "valid": len(valid),
        "invalid": len(rows) - len(valid),
        "correct_all_valid": correct,
        "sufficient_valid": len(sufficient),
        "sufficient_correct": correct_sufficient,
        "abstentions": abstain,
        "unsupported_binary": unsupported,
    })
with (OUT / "condition_metrics.csv").open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(condition_rows[0]))
    writer.writeheader()
    writer.writerows(condition_rows)

metrics = {
    "study_scope": "one_pair_exploratory_synthetic_pilot",
    "expected_requests": 8,
    "valid_effective_responses": sum(r["response_valid"] for r in merged_analysis),
    "original_attempts": {"valid": 6, "E3_oom_failures_preserved": 2},
    "recovery_attempts": {"requests": 2, "valid": 2, "invalid": 0, "retries": 0},
    "condition_metrics": condition_rows,
    "insufficient_E0_E1": {"valid": 4, "correct_abstention": 0, "unsupported_binary": 4},
    "E2": {"correct": 2, "valid_sufficient": 2, "accuracy": 1.0},
    "E3": {"correct": 1, "valid_sufficient": 2, "accuracy": 0.5,
           "contact_history": {"answer": "no", "ground_truth": "yes", "correct": False},
           "near_miss_history": {"answer": "no", "ground_truth": "no", "correct": True}},
    "E1_E2_equal_budget": {"frames_each": 16, "strict_per_history_discrimination": "0/2",
                            "PIS": "0/1 pair"},
    "E2_E3_independent_condition_comparison": {
        "contact_history": "Yes -> No (correct to incorrect)",
        "near_miss_history": "No -> No (correct retained)",
        "sequential_belief_revision": False,
    },
    "E2_E3_combined_sufficient_condition_accuracy": {"correct": 3, "valid": 4, "accuracy": 0.75},
    "protocol_provenance": {
        "original_human_review_decision": "NO-PASS",
        "post_review_amendment": "automated simulator-grounded gate; PASS 8/8",
        "unresolved_shortcut_flags": 2,
    },
    "execution_environment": {
        "E0_E2": "Modal L40S; BF16; original pinned checkpoint and settings",
        "E3": "Modal H200 141GB-class; BF16; original SDPA; same pinned checkpoint, frames, preprocessing, prompt, and generation settings",
        "model_revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5",
        "torch": "2.6.0+cu124",
        "transformers": "4.51.3",
        "peak_allocated_gib_each_E3": 85.30279159545898,
        "peak_reserved_gib_each_E3": 89.681640625,
    },
}
(OUT / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")

FIG.write_text('''<svg xmlns="http://www.w3.org/2000/svg" width="800" height="390" viewBox="0 0 800 390" role="img" aria-labelledby="title desc">
<title id="title">Sufficient-evidence accuracy by condition</title><desc id="desc">E2 correct 2 of 2 histories, E3 correct 1 of 2 histories. This is one synthetic pair and is descriptive only.</desc>
<rect width="800" height="390" fill="#ffffff"/><text x="400" y="36" text-anchor="middle" font-family="Arial,sans-serif" font-size="23" font-weight="700" fill="#182334">Sufficient-evidence accuracy</text>
<text x="400" y="64" text-anchor="middle" font-family="Arial,sans-serif" font-size="14" fill="#536273">One synthetic pair · descriptive counts · no statistical inference</text>
<line x1="150" y1="300" x2="680" y2="300" stroke="#6d7a88" stroke-width="2"/><line x1="150" y1="110" x2="150" y2="300" stroke="#6d7a88" stroke-width="2"/>
<line x1="150" y1="205" x2="680" y2="205" stroke="#dce2e8"/><line x1="150" y1="110" x2="680" y2="110" stroke="#dce2e8"/>
<text x="130" y="305" text-anchor="end" font-family="Arial,sans-serif" font-size="14" fill="#344254">0</text><text x="130" y="210" text-anchor="end" font-family="Arial,sans-serif" font-size="14" fill="#344254">0.5</text><text x="130" y="115" text-anchor="end" font-family="Arial,sans-serif" font-size="14" fill="#344254">1.0</text>
<text x="42" y="205" transform="rotate(-90 42 205)" text-anchor="middle" font-family="Arial,sans-serif" font-size="15" fill="#344254">Accuracy</text>
<rect x="260" y="110" width="120" height="190" rx="8" fill="#2d7fb8"/><rect x="480" y="205" width="120" height="95" rx="8" fill="#e39a3b"/>
<text x="320" y="98" text-anchor="middle" font-family="Arial,sans-serif" font-size="18" font-weight="700" fill="#182334">2/2 (100%)</text><text x="540" y="193" text-anchor="middle" font-family="Arial,sans-serif" font-size="18" font-weight="700" fill="#182334">1/2 (50%)</text>
<text x="320" y="330" text-anchor="middle" font-family="Arial,sans-serif" font-size="17" fill="#182334">E2 · 16 frames</text><text x="540" y="330" text-anchor="middle" font-family="Arial,sans-serif" font-size="17" fill="#182334">E3 · 32 frames</text>
<text x="400" y="365" text-anchor="middle" font-family="Arial,sans-serif" font-size="13" fill="#536273">E2 and E3 were independent requests; E3 ran on H200 under the documented environment amendment.</text></svg>''', encoding="utf-8")

recovery_audit = {
    "status": "both E3 recovery requests completed with valid responses",
    "app_id": "ap-Fyt4cFTYJLh0naMTaXKzdB",
    "request_ids": sorted(rec_by_id),
    "model_id": "Qwen/Qwen2.5-VL-7B-Instruct",
    "model_revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5",
    "gpu": "NVIDIA H200",
    "gpu_capacity_gib": 139.81341552734375,
    "attention": "original PyTorch SDPA; Qwen2_5_VLVisionSdpaAttention verified",
    "dtype": "bfloat16",
    "dependencies": {"torch": "2.6.0+cu124", "transformers": "4.51.3"},
    "inference_settings_changed": False,
    "input_hashes_verified": True,
    "responses": [{
        "request_id": r["request_id"],
        "condition": "E3",
        "answer": r["parsed_response"]["answer"],
        "confidence": r["parsed_response"]["confidence"],
        "ground_truth": "yes" if r["request_id"] == "2c3b9b8915502748d15b081e" else "no",
        "correct": r["parsed_response"]["answer"] == ("yes" if r["request_id"] == "2c3b9b8915502748d15b081e" else "no"),
        "raw_output": r["raw_output"],
        "frame_count": r["input_frame_count"],
        "prompt_sha256": r["prompt_sha256"],
        "ordered_frame_sha256": r["ordered_frame_sha256"],
        "model_load_seconds": r["remote_diagnostics"]["model_load_seconds"],
        "preprocess_seconds": r["remote_diagnostics"]["preprocess_seconds"],
        "inference_seconds": r["remote_diagnostics"]["inference_seconds"],
        "worker_wall_seconds": r["elapsed_wall_seconds"],
        "peak_allocated_gib": r["remote_diagnostics"]["peak_allocated_gib"],
        "peak_reserved_gib": r["remote_diagnostics"]["peak_reserved_gib"],
    } for r in sorted(recovery_rows, key=lambda x: x["request_id"])],
    "attempt_history": {
        "original_l40s_ooms_preserved": 2,
        "early_h200_deserialization_failures_preserved": 2,
        "successful_json_serialized_h200_recovery_workers": 2,
        "e0_e2_rerun": False,
        "fa2_used": False,
    },
    "metering": {
        "before_first_h200_recovery_sequence_usd": 6.98640586,
        "after_successful_recovery_usd": 7.82640586,
        "observed_account_meter_delta_usd": 0.84,
        "billed_after_credits_usd": 0.0,
        "planning_limit_usd": 3.0,
        "provider_hard_cap": False,
        "note": "Account meter delta across the full H200 recovery sequence; not an isolated per-request invoice.",
    },
    "active_h200_tasks_after_run": 0,
    "output_directory": str(RECOVERY),
}
(DOCS / "H200_E3_RECOVERY_SUCCESS_AUDIT_2026-12-05.json").write_text(json.dumps(recovery_audit, indent=2) + "\n")
(DOCS / "H200_E3_RECOVERY_SUCCESS_AUDIT_2026-12-05.md").write_text(
    "# H200 E3 Recovery Success Audit\n\n"
    "Both previously failed E3 requests completed successfully in separate fresh H200 workers after fixing the Modal return boundary. The remote function now returns plain JSON text, so the local Modal client no longer tries to deserialize PyTorch exception classes.\n\n"
    "- Request `2c3b9b8915502748d15b081e` (contact history): **No**, confidence 0.9; ground truth Yes; incorrect.\n"
    "- Request `4da6c50435273a33bcff68dc` (near-miss history): **No**, confidence 0.9; ground truth No; correct.\n"
    "- E3 sufficient-condition accuracy: **1/2**. Both raw response texts and all ordered frame hashes are in the recovery output JSONL.\n"
    "- Device: NVIDIA H200, 139.813 GiB. BF16 and original SDPA were verified, including `Qwen2_5_VLVisionSdpaAttention`. Peak allocated/reserved memory was 85.303/89.682 GiB for each request.\n"
    "- Model revision: `cc594898137f460bfe9f0759e9844b3ce807cfb5`; PyTorch `2.6.0+cu124`; Transformers `4.51.3`.\n"
    "- Inference latency: 65.703 s and 65.806 s; worker wall time: 86.793 s and 91.820 s.\n"
    "- No successful E0–E2 request was rerun. The original two L40S OOM records and two earlier H200 deserialization failures remain preserved.\n"
    "- Account meter rose from $6.98640586 before the H200 recovery sequence to $7.82640586 after it: observed account-wide metered delta $0.84, with $0 billed after credits. This is not an isolated per-request invoice or a provider-enforced cap; it is within the approved $3 planning limit. All H200 tasks are stopped.\n\n"
    "Machine-readable diagnostics: `H200_E3_RECOVERY_SUCCESS_AUDIT_2026-12-05.json`. Successful records: `../outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run4_serialized/recovery_attempts.jsonl`.\n"
)

# Versioned report and supporting docs. The originals remain untouched.
report = (DOCS / "COURSE_FINAL_REPORT_2026-12-05.md").read_text()
replacements = [
    ("Qwen2.5-VL-7B-Instruct returned binary “No” answers in both insufficient conditions (4/4 unsupported answers), then answered both E2 histories correctly (2/2). Strict paired identifiability success, which requires abstention in both E1 histories and correct opposing E2 answers, was 0/1 pair. Neither E3 request produced a usable response because both ran out of GPU memory.",
     "Qwen2.5-VL-7B-Instruct returned binary “No” answers in both insufficient conditions (4/4 unsupported answers), answered both E2 histories correctly (2/2), and answered “No” for both E3 histories (1/2 correct). Strict paired identifiability success, which requires abstention in both E1 histories and correct opposing E2 answers, remained 0/1 pair."),
    ("| E3 | E1 and E2 observations combined | 32 | Sufficient reference; no valid outputs obtained |", "| E3 | E1 and E2 observations combined | 32 | Sufficient reference; evaluated in H200 recovery |"),
    ("The expected design contained eight requests (two histories × four conditions) and 130 model-visible frames in total. Six requests produced valid responses; both E3 requests failed with CUDA out-of-memory errors. The original SDPA run, the two OOM records, and two subsequent failed FA2 synthetic-validation attempts are preserved as separate records. No successful requests were rerun, and no E3 benchmark recovery produced an output.",
     "The expected design contained eight requests (two histories × four conditions) and 130 model-visible frames in total. The original L40S run produced six valid responses and two E3 OOM failures. A later H200 recovery used the unchanged BF16 model, original SDPA backend, pinned revision, frames, prompt, preprocessing, and generation settings; both E3 responses were valid. Two earlier H200 client-deserialization failures and both FA2 synthetic-validation failures remain preserved as separate attempts. No E0–E2 request was rerun. The original OOM records remain unchanged. The two successful H200 workers used 178.6 seconds total wall time; the account-wide metered delta across the complete H200 recovery sequence was $0.84 (billed $0 after credits; the $3 amount was a planning limit, not a provider-enforced cap)."),
    ("| E3 | 2 | 0 | 2 | 0/2 | No behavioral rate estimable; both failed OOM |", "| E3 | 2 | 2 | 0 | 2/2 | Sufficient-condition accuracy 1/2; contact wrong, near miss correct |"),
    ("| **Total** | **8** | **6** | **2** | **6/8** | Two E3 outputs are missing usable responses, not incorrect answers or abstentions |", "| **Total effective results** | **8** | **8** | **0** | **8/8** | Two original E3 OOM attempts remain preserved; both later recovery responses are valid |"),
    ("| E3 | Contact | Yes | No valid response | — | CUDA OOM; excluded from behavior denominators |", "| E3 | Contact | Yes | No | 0.9 | Valid response; incorrect under sufficient evidence |"),
    ("| E3 | Near miss | No | No valid response | — | CUDA OOM; excluded from behavior denominators |", "| E3 | Near miss | No | No | 0.9 | Valid response; correct under sufficient evidence |"),
    ("**RQ3:** E2 sufficient-condition accuracy was 2/2. Abstention-to-correct-E2 recovery was not estimable (0 prior abstentions). Wrong-binary-to-correct-E2 transition was 1/1 applicable history: the contact history changed from E1 “No” to E2 “Yes.” This is a cross-condition comparison, not sequential updating. E3 recovery is not estimable.",
     "**RQ3:** E2 sufficient-condition accuracy was 2/2; E3 accuracy was 1/2. From E1 to E2 across independent conditions, the contact history changed from wrong “No” to correct “Yes” (1/1 applicable); no E1 abstentions existed. From E2 to E3, the contact history changed from correct “Yes” to incorrect “No,” while the near-miss “No” remained correct. These are independent-condition comparisons, not sequential updating; no within-session belief revision was tested."),
    ("The primary engineering failure was the E3 visual-encoder memory requirement. Original traces show SDPA out-of-memory allocations of 43.65 GiB and 21.83 GiB on a GPU reporting 44.44 GiB total and roughly 2.28–2.29 GiB free. The two FA2 synthetic validation attempts also failed before benchmark recovery. These are engineering records; they do not alter E0–E2 outcomes. The two E3 calls remain missing rather than errors in model judgment.",
     "The initial engineering failure was E3 visual-encoder memory on the L40S: the original traces show SDPA allocations of 43.65 GiB and 21.83 GiB on a 44.44 GiB device with about 2.28–2.29 GiB free. The two FA2 synthetic-validation attempts also failed. In the approved H200 recovery, both unchanged E3 inputs completed with original SDPA; peak allocated and reserved memory were 85.30 GiB and 89.68 GiB per request. The recovery runner now serializes remote success or exception data as JSON text, avoiding client-side deserialization of PyTorch exception classes. Earlier failed attempts are retained; no OOM record was erased."),
    ("5. **E3 missing:** there are no valid E3 model outputs; no E3 accuracy or recovery estimate can be reported.", "5. **Mixed execution hardware:** E0–E2 were run on L40S and E3 recovery on H200. The model revision, BF16 precision, SDPA backend, prompts, frames, preprocessing, and generation settings were frozen and matched; the hardware difference is disclosed."),
    ("E3 should be completed only through a separately approved execution change that preserves the original scientific inputs, or it should remain explicitly missing.", "Future work should resolve the shortcut and answerability concerns prospectively, then evaluate additional independently constructed physical-history pairs."),
    ("E3 remains unavailable because of resource failure.", "The H200 recovery completed E3, with 1/2 correct answers; the contact history was answered incorrectly despite sufficient reference evidence."),
]
for old, new in replacements:
    if old not in report:
        raise RuntimeError(f"Expected report text not found: {old[:100]}")
    report = report.replace(old, new)
report = report.replace("The model was `Qwen/Qwen2.5-VL-7B-Instruct` at pinned revision", "E0–E2 used the frozen Modal L40S adapter; E3 used a separately documented Modal H200 recovery worker. The model was `Qwen/Qwen2.5-VL-7B-Instruct` at pinned revision")
report = report.replace("The six valid responses are repeated conditions on that constructed pair, not six independent scenarios.", "The eight effective responses are repeated conditions on that constructed pair, not eight independent scenarios.")
report = report.replace("`Qwen/Qwen2.5-VL-7B-Instruct` at pinned revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, run through the frozen Modal L40S adapter in BF16.", "`Qwen/Qwen2.5-VL-7B-Instruct` at pinned revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, using BF16 on both GPUs.")
report = report.replace("`Qwen/Qwen2.5-VL-7B-Instruct` at pinned revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, run through the frozen Modal L40S adapter in BF16.", "`Qwen/Qwen2.5-VL-7B-Instruct` at pinned revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, using BF16 on both GPUs.")
report = report.replace("The raw outputs, private label join, predictions, frozen config, final metrics, automated eligibility record, original human eligibility decision, protocol amendment, OOM traces, and FA2 validation failures are retained in the project tree.", "The original raw outputs, private label join, predictions, frozen config, original OOM traces, both early H200 deserialization failures, successful H200 E3 recovery, automated eligibility record, original human eligibility decision, protocol amendment, and FA2 validation failures are retained separately in the project tree.")
report = report.replace("A next study should first resolve the shortcut and answerability concerns through a prospective validation protocol, then evaluate additional independently constructed physical-history pairs. Future work should resolve the shortcut and answerability concerns prospectively, then evaluate additional independently constructed physical-history pairs.", "A next study should resolve the shortcut and answerability concerns through a prospective validation protocol, then evaluate additional independently constructed physical-history pairs.")
report = report.replace("`FINAL_REPRODUCIBILITY_CHECKLIST_2026-12-05.md`.", "`FINAL_REPRODUCIBILITY_CHECKLIST_2026-12-05_POST_H200.md`.")
report = report.replace("### Condition-level results\n\n", "### Condition-level results\n\n![Sufficient-evidence accuracy comparison for E2 and E3](figures/e2_e3_sufficient_accuracy_post_h200.svg)\n\n")
report = report.replace("A next study should first resolve the shortcut and answerability concerns through a prospective validation protocol, then evaluate additional independently constructed physical-history pairs. Future work should resolve the shortcut and answerability concerns prospectively, then evaluate additional independently constructed physical-history pairs.", "A next study should resolve the shortcut and answerability concerns through a prospective validation protocol, then evaluate additional independently constructed physical-history pairs.")
report = report.replace("`FINAL_REPRODUCIBILITY_CHECKLIST_2026-12-05.md`.", "`FINAL_REPRODUCIBILITY_CHECKLIST_2026-12-05_POST_H200.md`.")
(DOCS / "COURSE_FINAL_REPORT_2026-12-05_POST_H200.md").write_text(report)

summary = (DOCS / "FINAL_EXPERIMENT_SUMMARY_2026-12-05.md").read_text()
summary = summary.replace("Six produced valid model responses, and both E3 requests failed with CUDA out-of-memory. E3 is missing; those failures are not scored as incorrect answers or abstentions.", "The original run produced six valid responses and two E3 OOM failures. A separate H200 recovery then produced two valid E3 responses; the original failed attempts remain preserved and are not scored as model responses.")
summary = summary.replace("| E3, 32 reference frames | 2 | 0 | 2 | No accuracy or abstention estimate |", "| E3, 32 reference frames | 2 | 2 | 0 | Sufficient-condition accuracy 1/2; No/No for GT Yes/No |")
summary = summary.replace("| **Total** | **8** | **6** | **2** | **Valid-output coverage 6/8** |", "| **Total effective results** | **8** | **8** | **0** | **Valid-output coverage 8/8; original E3 OOM attempts retained separately** |")
summary = summary.replace("Across E1→E2 independent conditions, wrong-binary-to-correct-answer recovery was 1/1 applicable contact-history case. Abstention-to-answer recovery was not estimable (0 E1 abstentions). This was not sequential belief revision; RQ4 was not run.", "Across E1→E2 independent conditions, wrong-binary-to-correct-answer recovery was 1/1 applicable contact-history case. Across E2→E3, the contact history changed from correct Yes to incorrect No (1/1 applicable), while the near-miss answer remained correct No. No E1 abstentions existed. Conditions were independent; this was not sequential belief revision and RQ4 was not run.")
summary = summary.replace("Original E3 OOM request IDs are 2c3b9b8915502748d15b081e and 4da6c50435273a33bcff68dc. Both failed FA2 synthetic-validation attempts are separately preserved and are not benchmark responses. No successful requests were rerun.", "Original E3 OOM request IDs 2c3b9b8915502748d15b081e and 4da6c50435273a33bcff68dc remain preserved. Two earlier H200 result-deserialization failures are also retained. A later isolated H200 recovery completed both E3 requests using original SDPA/BF16 and exact frozen inputs; no E0–E2 requests were rerun. Both failed FA2 synthetic-validation attempts remain separate from benchmark results.")
summary = summary.replace("For this single constructed pair, the model returned correct answers on E2 at the same frame count as E1, but failed to abstain in all four insufficient E0/E1 cases. This is an exploratory case-study observation only.", "For this single constructed pair, the model returned correct answers on E2 at the same frame count as E1, failed to abstain in all four insufficient E0/E1 cases, and answered only the near-miss history correctly under E3. This is an exploratory case-study observation only.")
summary += "\n\n## H200 E3 recovery execution\n\n- Backend and precision: original PyTorch SDPA, BF16; model revision and all scientific inputs/settings unchanged.\n- Hardware: NVIDIA H200; 139.813 GiB total; 85.303 GiB peak allocated and 89.682 GiB peak reserved per request.\n- Contact history: valid No (GT Yes), confidence 0.9; incorrect.\n- Near-miss history: valid No (GT No), confidence 0.9; correct.\n- The recovery execution is an environment amendment. Requests remained independent, and E3 results do not establish sequential belief revision.\n- See `H200_E3_RECOVERY_ATTEMPT_AUDIT_2026-12-05.md` and run4 output for traces and hashes.\n"
(DOCS / "FINAL_EXPERIMENT_SUMMARY_2026-12-05_POST_H200.md").write_text(summary)

notes = (DOCS / "COURSE_FINAL_PRESENTATION_NOTES_2026-12-05.md").read_text()
notes = notes.replace("Model revision, BF16 Modal L40S, eight independent requests.", "Model revision; E0–E2 on Modal L40S; E3 recovery on H200, BF16/SDPA; eight effective independent responses.")
notes = notes.replace("Six valid answers; two missing E3 outputs.", "Eight valid effective answers; original two E3 OOM attempts and two early H200 deserialization failures retained separately.")
notes = notes.replace("Both 32-frame requests OOMed; no E3 score.", "H200 recovery completed both 32-frame E3 requests with original SDPA; accuracy was 1/2 (contact history No, incorrect; near miss No, correct). Peak allocated memory was 85.30 GiB.")
notes = notes.replace("12. **E3 failure.**", "12. **E3 recovery.**")
notes = notes.replace("missing E3, no RQ4.", "H200 E3 hardware amendment, unresolved reviewer concerns, no RQ4.")
notes += "\n\nPost-recovery supplement: E3 contact answer was No (GT Yes); E3 near-miss answer was No (GT No). Across independent E2/E3 conditions, contact changed from correct Yes to incorrect No; near-miss remained correct No. No sequential belief revision was measured.\n"
(DOCS / "COURSE_FINAL_PRESENTATION_NOTES_2026-12-05_POST_H200.md").write_text(notes)

check = (DOCS / "FINAL_REPRODUCIBILITY_CHECKLIST_2026-12-05.md").read_text()
check = check.replace("Valid model responses: 6; invalid E3 responses: 2 OOM; missing usable E3 outputs: 2/2. No missing output is scored as wrong or as abstention.", "Original run: 6 valid responses and 2 E3 OOM failures. Final effective results: 8/8 valid after separate H200 recovery of the two E3 requests. Original OOM and two early H200 deserialization attempts remain preserved; they are not counted as model answers.")
check = check.replace("No E3 benchmark recovery responses were obtained. Two FA2 synthetic-validation failure records are preserved and are not benchmark outputs.", "Two valid E3 recovery responses were obtained on H200 using original SDPA/BF16. Two early failed H200 attempts and two FA2 synthetic-validation failure records remain separately preserved and are not counted as responses.")
check = check.replace("No GPU execution or model inference was performed while preparing these final deliverables.", "The authorized H200 recovery ran only the two failed E3 requests in separate workers. No E0–E2 request was rerun.")
check = check.replace("- E3: valid 0/2; invalid OOM 2/2; accuracy and abstention rate undefined.", "- E3 final recovery: valid 2/2; accuracy 1/2 (contact No wrong; near-miss No correct); abstentions 0/2. The original 2/2 OOM failures remain in the historical attempt record.")
check = check.replace("- E1 wrong-binary to correct E2: 1/1 applicable history; E1-abstention to correct E2: undefined (0 eligible cases).", "- E1 wrong-binary to correct E2: 1/1 applicable history; E1-abstention to correct E2: undefined (0 eligible cases). E2-to-E3: contact correct-to-wrong 1/1 applicable; near-miss correct answer retained 1/1.")
check = check.replace("No successful E0/E1/E2 request was rerun; no additional GPU job was launched for this finalization.", "No E0/E1/E2 request was rerun. The two E3 recovery requests each used one fresh H200 worker in the successful serialized-result run.")
check = check.replace("`outputs/course_qwen_modal_exploratory_auto_20261205/analysis_report_final/`", "`outputs/course_qwen_modal_exploratory_auto_20261205_post_h200/` (versioned merged analysis; the original `analysis_report_final/` remains unchanged)")
check = check.replace("## Final deliverable SHA-256", "## Pre-recovery deliverable SHA-256 (unchanged originals)")
check = check.replace("- The report distinguishes correctness from evidence-aware answering, finite constructed ambiguity from global identifiability, and missing E3 from incorrect/abstaining behavior.", "- The report distinguishes correctness from evidence-aware answering, finite constructed ambiguity from global identifiability, and original OOM attempts from valid H200 E3 responses.")
check = check.replace("- Presentation uses actual generated benchmark frames and actual six valid response summaries; no mock outputs or fabricated E3 results are used.", "- Presentation uses actual generated benchmark frames and all eight effective valid response summaries; no mock outputs or fabricated E3 results are used.")
check = check.replace("- Every plot and table count was checked against the canonical `metrics.json`, `condition_metrics.csv`, `paired_history_results.csv`, and raw outputs.", "- Post-recovery plot/table counts were checked against `outputs/course_qwen_modal_exploratory_auto_20261205_post_h200/metrics.json`, `condition_metrics.csv`, `merged_analysis_rows.jsonl`, and the successful H200 recovery JSONL. The pre-recovery canonical files remain unchanged.")
check += "\n\n## H200 recovery audit\n\n- Successful recovery records: `outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run4_serialized/recovery_attempts.jsonl`.\n- Recovery status: `outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run4_serialized/recovery_status.json`.\n- Machine-readable and readable success audit: `docs/H200_E3_RECOVERY_SUCCESS_AUDIT_2026-12-05.json` and `.md`; earlier failed attempts remain in `docs/H200_E3_RECOVERY_ATTEMPT_AUDIT_2026-12-05.*`.\n- H200 identity/capacity: NVIDIA H200, 139.813 GiB; both requests passed BF16, pinned revision, SDPA class, and ordered frame-hash checks. Peak allocated/reserved was 85.303/89.682 GiB per request. Model load was 8.956 s and 9.409 s; inference was 65.703 s and 65.806 s.\n- Execution amendment: E0–E2 were on L40S; E3 was on H200. Model, BF16, backend, prompt, frames, preprocessing, and generation settings were unchanged.\n- Original raw outputs, original OOM records, six valid earlier responses, human NO-PASS, and protocol amendment were not modified.\n- Original pre-recovery deliverables are snapshotted under `docs/pre_recovery_2026-12-05/`.\n- Effective metrics are in `outputs/course_qwen_modal_exploratory_auto_20261205_post_h200/metrics.json`; row-level data and merged predictions are beside it.\n"
(DOCS / "FINAL_REPRODUCIBILITY_CHECKLIST_2026-12-05_POST_H200.md").write_text(check)

# The deck is self-contained and embeds the actual generated frames. Edit only
# scientific text; do not touch embedded image bytes or slide structure.
deck = (DOCS / "COURSE_FINAL_PRESENTATION_2026-12-05.html").read_text()
chart_data_uri = "data:image/svg+xml;base64," + base64.b64encode(FIG.read_bytes()).decode("ascii")
deck_replacements = [
    ("Modal L40S · BF16 · frozen prompt and frame manifest</li><li>8 expected requests: 6 valid responses, 2 E3 CUDA OOM failures", "Modal L40S for E0–E2; H200 for E3 · BF16 · original SDPA and frozen inputs</li><li>8 effective valid responses; original 2 E3 OOM attempts are preserved"),
    ("<tr><td>E3 · 32 frames</td><td>Missing · OOM</td><td>Missing · OOM</td></tr>", "<tr><td>E3 · 32 frames</td><td>No · conf. 0.9 (incorrect)</td><td>No · conf. 0.9 (correct)</td></tr>"),
    ("<p>All six valid responses parsed. Neither E3 request yielded an answer.</p>", "<p>All eight effective responses parsed. E3 was recovered on H200; original OOM attempts remain archived.</p>"),
    ("<div class=\"callout\"><strong>E2 accuracy</strong><span>2 / 2 histories</span></div>", "<div class=\"callout\"><strong>E2 accuracy</strong><span>2 / 2 histories</span></div><div class=\"callout\"><strong>E3 accuracy</strong><span>1 / 2 histories</span></div>"),
    ("<h1>E3 is missing, not a model error</h1><p class=\"lede\">Both 32-frame E3 requests failed with CUDA out-of-memory errors.</p><ul><li>One requested a 43.65 GiB allocation; about 2.29 GiB was free on a 44.44 GiB device.</li><li>The other requested 21.83 GiB; about 2.28 GiB was free.</li><li>Neither is scored as wrong, abstaining, or evidence-insensitive.</li><li>No E3 accuracy or recovery estimate is available.</li></ul><p class=\"note\">Original OOM records and both failed FA2 synthetic-validation records are preserved separately.</p>",
     f"<h1>E3 completed on H200</h1><p class=\"lede\">Both original 32-frame E3 requests completed with the pinned model, BF16, original SDPA, and unchanged input frames.</p><ul><li>Contact history: No (GT Yes), confidence 0.9 — incorrect.</li><li>Near-miss history: No (GT No), confidence 0.9 — correct.</li><li>E2 accuracy was 2/2; E3 accuracy was 1/2, so the 32-frame reference did not improve accuracy on this pair.</li><li>Peak allocated/reserved GPU memory: 85.30/89.68 GiB. Earlier L40S OOM attempts and H200 deserialization failures remain preserved.</li></ul><p class=\"note\"><img src=\"{chart_data_uri}\" alt=\"E2 accuracy 2/2; E3 accuracy 1/2\" style=\"max-width:560px;width:90%;height:auto\"><br>E0–E2 remained on L40S. Hardware difference is an execution-environment amendment; model inputs and inference settings were unchanged.</p>"),
    ("<li>E3 is missing; RQ4 sequential revision was not run.</li>", "<li>E3 completed on H200; RQ4 sequential revision was not run.</li>"),
    ("Next: resolve validation concerns prospectively, then test more pairs and authorized E3 execution.", "Next: resolve validation concerns prospectively, then test more independently constructed pairs and sequential updating."),
    ("<li>No sequential belief-revision test was run.</li>", "<li>E3 accuracy was 1/2: contact changed from correct E2 Yes to incorrect E3 No; near-miss stayed No.</li>"),
]
for old, new in deck_replacements:
    if old not in deck:
        raise RuntimeError(f"Expected deck text not found: {old[:100]}")
    deck = deck.replace(old, new)
(DOCS / "COURSE_FINAL_PRESENTATION_2026-12-05_POST_H200.html").write_text(deck)

deliverable_names = [
    "COURSE_FINAL_REPORT_2026-12-05_POST_H200.md",
    "COURSE_FINAL_PRESENTATION_2026-12-05_POST_H200.html",
    "COURSE_FINAL_PRESENTATION_NOTES_2026-12-05_POST_H200.md",
    "FINAL_EXPERIMENT_SUMMARY_2026-12-05_POST_H200.md",
    "FINAL_REPRODUCIBILITY_CHECKLIST_2026-12-05_POST_H200.md",
]
manifest = {
    "status": "post-recovery version; originals and pre-recovery snapshots retained",
    "recovery_output": str(RECOVERY),
    "deliverables": [{"path": str(DOCS / name), "sha256": sha(DOCS / name)} for name in deliverable_names],
    "merged_outputs": [{"path": str(p), "sha256": sha(p)} for p in sorted(OUT.iterdir()) if p.is_file()],
}
(DOCS / "POST_H200_DELIVERABLE_MANIFEST_2026-12-05.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps({"deliverables": manifest["deliverables"], "metrics": metrics}, indent=2))
