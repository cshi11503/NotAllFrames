#!/usr/bin/env python3
"""Build a read-only, condition-level audit of the frozen 48-call diagnostic.

This script never edits raw outputs or the frozen parser decisions. It emits
derived CSV/Markdown files into a new dated audit directory.
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs/expanded_primary_h200_20261205/analysis_e3_failure_mechanism/diagnostic_analysis"
OUT = ROOT / "outputs/expanded_primary_h200_20261205/diagnostic_condition_audit_2026-12-06"
CONDITIONS = [
    "E2_REPEAT_32",
    "E2_PLUS_MATCHED_ENDPOINT_32",
    "E3_SAME_SET_EVENT_FIRST_32",
    "E3_SAME_SET_EVENT_LAST_32",
    "E2_LOGICAL_NEGATION_16",
    "E3_LOGICAL_NEGATION_32",
]
DISPLAY = {
    "E2_REPEAT_32": "Repeat32",
    "E2_PLUS_MATCHED_ENDPOINT_32": "Endpoint32",
    "E3_SAME_SET_EVENT_FIRST_32": "Event First",
    "E3_SAME_SET_EVENT_LAST_32": "Event Last",
    "E2_LOGICAL_NEGATION_16": "Reverse Question E2",
    "E3_LOGICAL_NEGATION_32": "Reverse Question E3",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def answer_state(row: dict[str, str]) -> str:
    return row["answer"] if row["valid_parser_response"] == "True" else "INVALID"


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    requests = read_csv(SOURCE / "request_level_diagnostic_results.csv")
    refs = read_csv(SOURCE / "matched_reference_responses.csv")
    ref_index = {(r["pair_id"], r["history_id"], r["condition"]): r for r in refs}

    condition_rows: list[dict[str, object]] = []
    transition_rows: list[dict[str, object]] = []
    for condition in CONDITIONS:
        rows = [r for r in requests if r["condition"] == condition]
        n = len(rows)
        valid = [r for r in rows if r["valid_parser_response"] == "True"]
        invalid = [r for r in rows if r["valid_parser_response"] != "True"]
        gt_contact = [r for r in rows if r["original_ground_truth"] == "yes"]
        gt_nearmiss = [r for r in rows if r["original_ground_truth"] == "no"]
        raw = Counter(r["raw_text_answer_sensitivity_only"] or "no_explicit_answer_found" for r in rows)
        parsed = Counter(r["answer"] for r in valid)
        parse_errors = Counter(r["parse_error"] or "unspecified" for r in invalid)
        terms = Counter(r["termination"] for r in rows)

        def n_correct(items: list[dict[str, str]]) -> int:
            return sum(r["correct"] == "True" for r in items)

        condition_rows.append({
            "condition": DISPLAY[condition],
            "expected_n": n,
            "valid_n": len(valid),
            "invalid_n": len(invalid),
            "parsed_yes": parsed.get("yes", 0),
            "parsed_no": parsed.get("no", 0),
            "parsed_insufficient": parsed.get("insufficient_evidence", 0) + parsed.get("insufficient evidence", 0),
            "raw_extracted_no_all_outputs_sensitivity_only": raw.get("no", 0),
            "invalid_with_raw_no_sensitivity_only": sum(
                r["raw_text_answer_sensitivity_only"] == "no" for r in invalid
            ),
            "invalid_without_extractable_answer": sum(
                r["raw_text_answer_sensitivity_only"] in ("", "no_explicit_answer_found") for r in invalid
            ),
            "invalid_parse_categories": json.dumps(parse_errors, ensure_ascii=False, sort_keys=True),
            "semantic_accuracy_full_denominator": f"{n_correct(rows)}/{n}",
            "semantic_accuracy_valid_only": f"{n_correct(valid)}/{len(valid)}" if valid else "NA",
            "contact_success": f"{n_correct(gt_contact)}/{len(gt_contact)}",
            "contact_valid": sum(r["valid_parser_response"] == "True" for r in gt_contact),
            "near_miss_success": f"{n_correct(gt_nearmiss)}/{len(gt_nearmiss)}",
            "near_miss_valid": sum(r["valid_parser_response"] == "True" for r in gt_nearmiss),
            "frames": rows[0]["frames"] if rows else "",
            "mean_input_tokens": f"{sum(int(r['input_tokens']) for r in rows)/n:.3f}" if n else "NA",
            "visual_tokens_each": rows[0]["vision_tokens_architecture_derived"] if rows else "",
            "pixel_values_shape": rows[0]["pixel_values_shape"] if rows else "",
            "input_ids_shape": rows[0]["input_ids_shape"] if rows else "",
            "attention_mask_shape": rows[0]["attention_mask_shape"] if rows else "",
            "source_resolution": rows[0]["source_resolution"] if rows else "",
            "mean_generated_tokens": f"{sum(int(r['generated_tokens']) for r in rows)/n:.3f}" if n else "NA",
            "termination_counts": json.dumps(terms, sort_keys=True),
            "mean_runtime_s": f"{sum(float(r['runtime_s']) for r in rows)/n:.3f}" if n else "NA",
            "max_peak_allocated_gib": f"{max(float(r['peak_allocated_gib']) for r in rows):.3f}" if n else "NA",
            "max_peak_reserved_gib": f"{max(float(r['peak_reserved_gib']) for r in rows):.3f}" if n else "NA",
            "frame_count_matches_manifest_all": all(r["frame_count_matches_manifest"] == "True" for r in rows),
            "ordered_frame_hashes_match_manifest_all": all(r["ordered_hashes_match_manifest"] == "True" for r in rows),
            "all_unique_pixel_tensor_hashes_recorded": all(bool(r["pixel_values_sha256"]) for r in rows),
            "model_revision": rows[0]["model_revision"] if rows else "",
            "gpu": rows[0]["gpu"] if rows else "",
        })

        # Match each intervention to both original-prompt reference conditions
        # by the same pair and history. For negated questions, these are raw
        # output transitions only: proposition semantics changed.
        for ref_condition in ("E2", "E3"):
            counts: Counter[tuple[str, str, str]] = Counter()
            for row in rows:
                ref = ref_index.get((row["pair_id"], row["history_id"], ref_condition))
                if not ref:
                    continue
                ref_state = ref["answer"] if ref["valid"] == "True" else "INVALID"
                output_state = answer_state(row)
                physical_label = "contact" if row["original_ground_truth"] == "yes" else "near_miss"
                counts[(physical_label, ref_state, output_state)] += 1
            for (label, old, new), count in sorted(counts.items()):
                transition_rows.append({
                    "condition": DISPLAY[condition],
                    "reference": ref_condition,
                    "physical_history": label,
                    "reference_state": old,
                    "diagnostic_state": new,
                    "count": count,
                    "question_semantics_changed": condition in ("E2_LOGICAL_NEGATION_16", "E3_LOGICAL_NEGATION_32"),
                })

    write_csv(OUT / "condition_level_results.csv", condition_rows)
    write_csv(OUT / "matched_transition_counts.csv", transition_rows)
    (OUT / "source_inventory.json").write_text(json.dumps({
        "source_request_csv": str(SOURCE / "request_level_diagnostic_results.csv"),
        "source_reference_csv": str(SOURCE / "matched_reference_responses.csv"),
        "request_rows": len(requests),
        "reference_rows": len(refs),
        "raw_outputs_preserved": True,
        "frozen_parser_decisions_preserved": True,
        "derived_from_frozen_rows_only": True,
    }, indent=2) + "\n", encoding="utf-8")

    paragraphs = [
        "# Condition-Level Audit of the Frozen 48-Request Diagnostic",
        "",
        "**Status:** post-hoc offline audit; no new model calls. Raw response records and frozen parser labels were read only. Invalid parser outputs remain invalid in primary metrics. The raw-text column is a sensitivity-only signal, not a recoding.",
        "",
        "## Frozen source and input integrity",
        "",
        f"The audit reads {len(requests)} diagnostic rows and {len(refs)} matched E2/E3 reference rows from the existing frozen analysis. Every request row reports frame count and ordered source-frame hashes matching its manifest. The processed `pixel_values` SHA-256, tensor shapes, input token length, attention-mask dimensions, model revision, hardware, output termination, generated-token count, runtime, and allocated/reserved-memory fields were already captured. No source frame, prompt, parser outcome, or model output was edited.",
        "",
        "## Per-condition results",
        "",
        "Accuracy is semantic answer correctness over the frozen scoring labels. Full-denominator task success counts invalid outputs as failures; valid-only accuracy is a sensitivity denominator. Contact/near-miss label refers to the original physical history; reverse-question scoring flips the proposition, as intended.",
        "",
        "| Condition | Expected | Valid / invalid | Parsed answers | Raw explicit answer across all outputs (sensitivity only) | Invalid: raw No / no answer | Accuracy full / valid-only | Contact success | Near-miss success | Frames; input tokens; visual tokens | Mean output tokens / runtime | Max allocated / reserved GiB |",
        "|---|---:|---:|---|---|---|---|---:|---:|---|---|---|",
    ]
    for r in condition_rows:
        parsed = f"Y {r['parsed_yes']}, N {r['parsed_no']}, IE {r['parsed_insufficient']}"
        raw_all = f"No {r['raw_extracted_no_all_outputs_sensitivity_only']}"
        invalid_sens = f"raw No {r['invalid_with_raw_no_sensitivity_only']}; no answer {r['invalid_without_extractable_answer']}"
        paragraphs.append(
            f"| {r['condition']} | {r['expected_n']} | {r['valid_n']} / {r['invalid_n']} | {parsed} | {raw_all} | {invalid_sens} | {r['semantic_accuracy_full_denominator']} / {r['semantic_accuracy_valid_only']} | {r['contact_success']} | {r['near_miss_success']} | {r['frames']}; {r['mean_input_tokens']}; {r['visual_tokens_each']} | {r['mean_generated_tokens']} / {r['mean_runtime_s']} s | {r['max_peak_allocated_gib']} / {r['max_peak_reserved_gib']} |"
        )
    paragraphs.extend([
        "",
        "All parser-valid responses in these six conditions were `No`. Across all 48 raw responses, 40 contained an explicit `No` under the sensitivity extractor and eight had no extractable answer; the frozen parser still marks 13 invalid. Repeat32 had four invalid outputs, each with raw explicit `No`. Event First had two invalid outputs: one raw explicit `No`, one with no extractable answer. Reverse Question E3 had seven invalid outputs with no extractable answer. All remaining outputs were parser-valid `No`; none was `Yes` or `Insufficient Evidence`.",
        "",
        "The original prompt was: `During its pass around the blue bumper, does the red puck touch it?` The logically reversed prompt was: `During its pass around the blue bumper, does the red puck avoid making contact with the blue bumper?` The frozen setup used Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, SDPA, NVIDIA H200, and `max_new_tokens=128`. All 13 invalid rows carry the frozen parse error `No unambiguous supported answer value`. The sensitivity extractor found an explicit raw `No` in five of those invalid responses and no extractable answer in eight. This is not a parser recode.",
        "",
        "All inputs were 1280×720 source images. Sixteen-frame conditions had `pixel_values` shape `[76544, 1176]`, 19,136 architecture-derived vision tokens, input IDs and attention mask `[1, 19314]`. Thirty-two-frame conditions had `pixel_values` shape `[153088, 1176]`, 38,272 derived vision tokens, and input IDs/mask `[1, 38477]`; the longer reversed E3 prompt yielded `[1, 38482]`. Per-call pixel tensor hashes are present in the source CSV. Thirty-two-frame condition means were roughly 63.3–66.3 seconds, with request peak allocation up to 85.30 GiB and peak reservation up to 89.68 GiB. The worker reset CUDA peak-memory statistics before each inference, but recorded peak reserved memory was identically 89.68 GiB in every request; treat it as a run/allocator high-water figure rather than a condition-specific memory contrast. These measurements establish an execution-cost difference in this run, not its behavioral cause.",
        "",
        "## Matched transitions against both references",
        "",
        "The downloadable `matched_transition_counts.csv` joins every diagnostic history to its same-history E2 and E3 reference and stratifies by contact/near-miss. For the four same-question interventions: Repeat32, Endpoint32, Event First, Event Last. Endpoint32 and Event Last are four `Yes→No` transitions against E2 on contact histories and four `No→No` on near-misses. Event First has two `Yes→No`, two `Yes→invalid` on contact histories and four `No→No` on near-misses. Repeat32 has two `Yes→No`, two `Yes→invalid` on contacts and two `No→No`, two `No→invalid` on near-misses. Against E3, endpoint/last have five `No→No` and three `invalid→No`; first has three `No→No`, three `invalid→No`, two `No→invalid`; repeat has three `No→No`, one `invalid→No`, two `No→invalid`, two `invalid→invalid`. The CSV provides per-class exact counts.",
        "",
        "Reverse Question E2 and Reverse Question E3 change the logical proposition, so raw output changes relative to the original wording are not condition-only treatment effects. Under the reversed proposition, E2 was still eight `No` answers (four correct contact-history answers, zero correct near-miss answers); reversed E3 produced one valid `No` and seven invalid outputs, with zero task successes. The raw transition table is retained, but those comparisons are marked `question_semantics_changed=true`.",
        "",
        "## Hypothesis status",
        "",
        "- **Length alone explains invalidity — weakened.** Repeat32 and Endpoint32 had identical frame count, source resolution, input-token count, pixel shape and derived visual-token count, but parser validity was 4/8 versus 8/8. Same length did not guarantee the same validity.",
        "- **Adding endpoint/non-event content is beneficial — not supported as an answer-accuracy claim.** Endpoint32 had 8/8 valid and 4/8 correct, but still returned `No` for every case. No corresponding 16-frame forced-choice framing can turn that into evidence of improved evidence awareness.",
        "- **Evidence order changes response correctness — weakened.** Event First and Event Last both had 4/8 full-denominator successes and all valid answers were `No`; validity differed (6/8 vs 8/8). The small 8-request conditions, repetition/order confounds, and absence of counterbalanced repetitions prevent a causal ordering conclusion.",
        "- **Question polarity explains the No-only pattern — unresolved / partly weakened.** E2 logical reversal left the answer distribution No-only and scored 4/8; reversed E3 had 7/8 invalid. Negation phrasing, output validity, and changed proposition are confounded.",
        "- **Failures are only formatting failures — weakened.** Five invalid outputs had a raw `No` token, while eight had no extractable answer. Parser failure is consequential, and raw sensitivity extraction cannot be substituted for the frozen parser.",
        "- **A physical-reasoning-specific mechanism, attention dilution, or recency effect — unresolved.** These data do not identify those mechanisms; the non-event/repetition interventions are not a fully orthogonal causal design.",
        "- **Longer input uses more resources — supported as a run-specific engineering observation.** 32-frame mean runtimes were about 3.6–3.8× the 16-frame reversal-E2 mean, with larger peak allocated memory. This is not evidence for why answers changed.",
        "",
        "## Artifacts and reproducibility",
        "",
        "- `condition_level_results.csv`: exact per-condition denominators, response/accuracy counts and recorded input/runtime metadata.",
        "- `matched_transition_counts.csv`: same-history transitions against both E2 and E3, stratified by physical-history label.",
        "- `source_inventory.json`: frozen input record paths and row counts.",
        "- Frozen raw data remains under `../analysis_e3_failure_mechanism/diagnostic_run/` and its existing `diagnostic_analysis/`; this audit does not replace those records.",
        "- Rebuild with: `python3 scripts/build_diagnostic_condition_audit.py`.",
    ])
    (OUT / "CONDITION_LEVEL_DIAGNOSTIC_AUDIT.md").write_text("\n".join(paragraphs) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}: {len(condition_rows)} condition rows, {len(transition_rows)} transition rows.")


if __name__ == "__main__":
    main()
