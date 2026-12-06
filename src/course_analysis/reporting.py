"""Tables, plots, diagnostics, and explicitly watermarked mock reports."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("\n", encoding="utf-8")
        return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def _dump_json(path: Path, value: Any, mock: bool) -> None:
    payload = {"data_status": "SYNTHETIC MOCK — NOT EMPIRICAL" if mock else "empirical", **value}
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _save_plot(path: Path, title: str, labels: list[str], values: list[float | None],
               ylabel: str, mock: bool, ylim: tuple[float, float] = (0, 1)) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.5))
    xs = list(range(len(labels)))
    vals = [float("nan") if v is None else v for v in values]
    ax.bar(xs, vals, color="#3178a8", width=0.65)
    ax.set_xticks(xs, labels)
    ax.set_ylim(*ylim)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(axis="y", alpha=0.25)
    if mock:
        fig.text(0.5, 0.5, "MOCK — NOT EMPIRICAL", ha="center", va="center", fontsize=22,
                 color="#b22222", alpha=0.20, rotation=22)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _qualitative_cards(diagnostics: list[dict[str, Any]], manifest: list[dict[str, Any]],
                       output: Path, mock: bool, maximum: int = 8) -> list[str]:
    """Render failure cards only when image paths are present in the manifest."""
    by_key = {(str(r.get("pair_id")), str(r.get("video_id")), str(r.get("condition"))): r for r in manifest}
    written = []
    n = 0
    for row in diagnostics:
        cats = [x for x in str(row.get("failure_categories", "")).split(";") if x]
        if not cats or "invalid_or_missing_response" in cats:
            continue
        src = by_key.get((str(row["pair_id"]), str(row["video_id"]), str(row["condition"])), {})
        rawpaths = src.get("frame_paths") or src.get("input_frame_paths") or ""
        if isinstance(rawpaths, list):
            paths = [Path(str(s)) for s in rawpaths]
        else:
            paths = [Path(s) for s in str(rawpaths).split(";") if s]
        if not paths:
            continue
        tiles = []
        for p in paths[:16]:
            try:
                im = Image.open(p).convert("RGB")
                im.thumbnail((240, 135))
                tile = Image.new("RGB", (240, 135), "white")
                tile.paste(im, ((240-im.width)//2, (135-im.height)//2))
                tiles.append(tile)
            except (OSError, ValueError):
                continue
        if not tiles:
            continue
        n += 1
        cols = min(4, len(tiles))
        nrows = math.ceil(len(tiles) / cols)
        card = Image.new("RGB", (cols*240, nrows*135+90), "white")
        draw = ImageDraw.Draw(card)
        headline = f"{row['pair_id']} / {row['video_id']} / {row['condition']}"
        draw.text((10, 8), headline, fill="black")
        draw.text((10, 34), f"answer={row.get('answer','')} | failure={', '.join(cats)}", fill=(120, 20, 20))
        if mock:
            draw.text((10, 60), "SYNTHETIC MOCK — NOT EMPIRICAL", fill=(180, 20, 20))
        for i, tile in enumerate(tiles):
            card.paste(tile, ((i % cols)*240, 90+(i//cols)*135))
        dest = output / "qualitative_cases" / f"case_{n:03d}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        card.save(dest)
        written.append(str(dest))
        if n >= maximum:
            break
    return written


def _paired_rows(manifest: list[dict], diagnostics: list[dict]) -> list[dict[str, Any]]:
    by_case = {(str(r["pair_id"]), str(r["video_id"]), str(r["condition"])): r for r in diagnostics}
    pairs = sorted({str(r["pair_id"]) for r in manifest})
    out = []
    for pair in pairs:
        videos = sorted({str(r["video_id"]) for r in manifest if str(r["pair_id"]) == pair})
        if len(videos) != 2:
            continue
        e2 = [by_case.get((pair, v, "E2")) for v in videos]
        if not all(e2):
            continue
        valid = all(r["response_status"] == "valid" for r in e2)
        row = {"pair_id": pair,
               "E2_both_correct": int(valid and all(r["answer"] == r["ground_truth_answer"] for r in e2)),
               "E2_answers_opposite": int(valid and {r["answer"] for r in e2} == {"yes", "no"}),
               "E2_opposite_and_both_correct": int(valid and {r["answer"] for r in e2} == {"yes", "no"}
                                                  and all(r["answer"] == r["ground_truth_answer"] for r in e2))}
        success = []
        for video in videos:
            e1, e2r = by_case.get((pair, video, "E1")), by_case.get((pair, video, "E2"))
            success.append(bool(e1 and e2r and e1["response_status"] == e2r["response_status"] == "valid"
                                and e1["answer"] == "insufficient_evidence"
                                and e2r["answer"] == e2r["ground_truth_answer"]))
        row["E1_abstain_E2_correct_both_histories"] = int(len(success) == 2 and all(success))
        out.append(row)
    return out


def write_analysis_outputs(manifest: list[dict[str, Any]], diagnostics: list[dict[str, Any]],
                           metrics: dict[str, Any], out_dir: Path, mock: bool,
                           sequential_metrics: dict[str, Any] | None = None,
                           sequential_diagnostics: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    status = ("SYNTHETIC MOCK — NOT EMPIRICAL" if mock else
              "EXPLORATORY EMPIRICAL — SINGLE SYNTHETIC PAIR; NOT HUMAN-VALIDATED")
    condition_rows = []
    for condition, values in metrics.get("condition_metrics", {}).items():
        condition_rows.append({"condition": condition, "data_status": status, **values})
    _write_csv(out_dir / "condition_metrics.csv", condition_rows)
    _write_csv(out_dir / "sample_diagnostics.csv", [{**r, "data_status": status} for r in diagnostics])
    paired = _paired_rows(manifest, diagnostics)
    pis = metrics.get("RQ2_paired_identifiability_success", {})
    pis_by_pair = {str(r.get("pair_id")): r for r in pis.get("pair_results", [])}
    for row in paired:
        row["PIS_success"] = int(bool(pis_by_pair.get(row["pair_id"], {}).get("PIS_success", False)))
        row["PIS_review_answerability_eligible"] = int(bool(
            pis_by_pair.get(row["pair_id"], {}).get("review_answerability_eligible", False)))
    _write_csv(out_dir / "paired_history_results.csv", [{**r, "data_status": status} for r in paired])
    _dump_json(out_dir / "metrics.json", metrics, mock)

    conditions = metrics.get("condition_metrics", {})
    labels = [c for c in ("E0", "E1", "E2", "E3") if c in conditions]
    _save_plot(out_dir / "plots/evidence_sufficiency_abstention.png", "Evidence sufficiency and abstention",
               labels, [conditions[c].get("correct_abstention_rate_insufficient") for c in labels],
               "Correct abstention rate (insufficient cases)", mock)
    _save_plot(out_dir / "plots/sufficient_condition_accuracy.png", "Accuracy when evidence is sufficient",
               labels, [conditions[c].get("sufficient_condition_accuracy") for c in labels],
               "Accuracy (sufficient cases)", mock)
    discr = metrics.get("RQ2_equal_budget_E1_E2", {})
    _save_plot(out_dir / "plots/equal_budget_discrimination.png", "Equal-budget E1/E2 discrimination",
               ["E1 abstain + E2 correct\nper history", "Both histories succeed\nper pair"],
               [discr.get("pair_weighted_discriminative_success_per_history"),
                discr.get("pair_weighted_discriminative_success_both_histories")],
               "Discrimination success", mock)
    recovery = metrics.get("RQ3_evidence_recovery", {})
    _save_plot(out_dir / "plots/evidence_recovery.png", "Evidence recovery",
               ["E2 sufficient accuracy", "E3 sufficient accuracy", "E1 abstain → E2 correct"],
               [recovery.get("pair_weighted_E2_sufficient_accuracy"),
                recovery.get("pair_weighted_E3_sufficient_accuracy"),
                recovery.get("recovery_from_E1_abstention_rate")], "Rate", mock)
    pair_metrics = metrics.get("paired_history", {})
    _save_plot(out_dir / "plots/paired_history_consistency.png", "Paired-history outcomes at E2",
               ["Answers are opposite", "Both histories correct"],
               [pair_metrics.get("paired_history_consistency_E2"),
                pair_metrics.get("complete_pairs_both_E2_histories_correct")],
               "Complete-pair rate", mock)
    _save_plot(out_dir / "plots/paired_identifiability_success.png", "Paired Identifiability Success (PIS)",
               ["Strict four-response PIS"], [pis.get("rate")],
               "Success among complete valid eligible pairs", mock)

    qual = _qualitative_cards(diagnostics, manifest, out_dir, mock)
    seqplot = None
    if sequential_metrics is not None:
        _dump_json(out_dir / "sequential_metrics.json", sequential_metrics, mock)
        if sequential_diagnostics is not None:
            _write_csv(out_dir / "sequential_sample_diagnostics.csv",
                       [{**r, "data_status": status} for r in sequential_diagnostics])
        rates = sequential_metrics.get("pair_weighted_rates", {})
        names = ["correct_revision_rate", "false_revision_rate", "abstention_to_answer_rate", "error_persistence_rate"]
        seqplot = out_dir / "plots/sequential_revision.png"
        _save_plot(seqplot, "Optional sequential E1→E2 revision", names, [rates.get(n) for n in names], "Rate", mock)
    summary = {
        "data_status": status,
        "evaluation_mode": metrics.get("evaluation_mode"),
        "pair_count_expected": metrics.get("pair_count_expected"),
        "case_count_expected": metrics.get("case_count_expected"),
        "mock_results_are_not_empirical": bool(mock),
        "qualitative_case_visualizations": qual,
        "sequential_plot": str(seqplot) if seqplot else None,
        "empirical_conclusions": "" if not mock else "NOT APPLICABLE — outputs are only a synthetic software demonstration.",
    }
    _dump_json(out_dir / "experiment_summary.json", summary, mock)
    heading = ("# SYNTHETIC MOCK DRY RUN — NOT EMPIRICAL" if mock else
               "# Exploratory synthetic-pilot analysis")
    body = ("These files validate the offline analysis pipeline only. Unsupported answers on insufficient observations are not counted as correct reasoning. Missing/invalid predictions are excluded from behavioral rates and shown in coverage counts.\n\nNo scientific conclusion is reported here.\n"
            if mock else
            "These outputs summarize real model responses from the authorized one-pair synthetic pilot. They are exploratory and do not establish generalization. The original human-review NO-PASS and the automated-validation amendment are reported separately; automated checks do not establish human answerability. Unsupported guesses under E0/E1 are not credited even when they match a hidden label. Invalid or missing responses remain in expected counts and coverage but are excluded from behavioral-rate denominators.\n")
    (out_dir / "summary.md").write_text(
        f"{heading}\n\nStatus: **{status}**\n\nExpected pairs: {summary['pair_count_expected']}  \nExpected cases: {summary['case_count_expected']}\n\n{body}",
        encoding="utf-8")
    if mock:
        (out_dir / "MOCK_ONLY.txt").write_text(
            "SYNTHETIC MOCK — NOT EMPIRICAL. This directory must not be cited as model results.\n", encoding="utf-8")
    else:
        (out_dir / "RUN_STATUS.txt").write_text(
            "REAL MODEL OUTPUT — EXPLORATORY SINGLE-PAIR SYNTHETIC PILOT; NOT HUMAN-VALIDATED.\n", encoding="utf-8")
    return summary
