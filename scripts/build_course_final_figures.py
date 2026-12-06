#!/usr/bin/env python3
"""Build course-report figures/tables from frozen empirical outputs only."""
from __future__ import annotations

import csv
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "outputs/expanded_primary_h200_20261205"
DIAG = EXP / "analysis_e3_failure_mechanism"
SAMPLE = EXP / "sampling_baselines_v1"
OUT = ROOT / "docs/course_final_2026-12-06"
FIG = OUT / "figures"
TAB = OUT / "tables"
BLUE, ORANGE, GREEN, GRAY, RED, PURPLE = "#0072B2", "#D55E00", "#009E73", "#777777", "#B03A2E", "#8E63A9"


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def savefig(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=220, bbox_inches="tight")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.titlesize": 12, "axes.labelsize": 10,
                         "figure.facecolor": "white", "axes.spines.top": False,
                         "axes.spines.right": False})

    # Reuse verified, actual synthetic-history and E0-E3 design figures.
    for src, dst in [
        ("fig2_controlled_histories_P003.svg", "01_controlled_histories.svg"),
        ("fig2_controlled_histories_P003.pdf", "01_controlled_histories.pdf"),
        ("fig3_evidence_sampling.svg", "02_e0_e3_design.svg"),
        ("fig3_evidence_sampling.pdf", "02_e0_e3_design.pdf"),
    ]:
        shutil.copy2(ROOT / "docs/expanded_study_v1/figures" / src, FIG / dst)

    # Main primary metrics: 38 expected histories per condition.
    primary = rows(EXP / "analysis_expanded_19_pairs/condition_counts.csv")
    cmap = {r["condition"]: r for r in primary}
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.1), gridspec_kw={"width_ratios": [1, 1.3]})
    labels = ["E0", "E1"]
    abstain = [100 * float(cmap[x]["correct_abstention_rate"]) for x in labels]
    unsupported = [100 * float(cmap[x]["unsupported_binary_answer_rate"]) for x in labels]
    x = np.arange(2)
    ax[0].bar(x, abstain, color=GREEN, label="Correct abstention (0/38)")
    ax[0].bar(x, unsupported, bottom=abstain, color=ORANGE, label="Unsupported binary answer (38/38)")
    ax[0].set_xticks(x, labels)
    ax[0].set_ylim(0, 100)
    ax[0].set_ylabel("Histories (%)")
    ax[0].set_title("Insufficient observations (n=38 each)")
    ax[0].legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.32), ncol=1)
    for i in x:
        ax[0].text(i, 50, "38/38\nunsupported", ha="center", va="center", color="white", fontweight="bold")
    sufficient = ["E2", "E3"]
    correct = [38, 13]
    invalid = [0, 9]
    wrong = [0, 16]
    xx = np.arange(2)
    ax[1].bar(xx, np.array(correct) / 38 * 100, color=BLUE, label="Correct (expected denominator)")
    ax[1].bar(xx, np.array(wrong) / 38 * 100, bottom=np.array(correct) / 38 * 100, color=RED, label="Valid but incorrect")
    ax[1].bar(xx, np.array(invalid) / 38 * 100,
              bottom=(np.array(correct) + np.array(wrong)) / 38 * 100, color=GRAY, label="Invalid")
    ax[1].set_xticks(xx, sufficient)
    ax[1].set_ylim(0, 100)
    ax[1].set_ylabel("Expected histories (%)")
    ax[1].set_title("Sufficient observations (n=38 each)")
    ax[1].legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.32), ncol=1)
    savefig(fig, "03_primary_evidence_awareness_and_accuracy")

    # Response distribution.
    dist = {"E0": Counter({"No": 38}), "E1": Counter({"No": 38}),
            "E2": Counter({"Yes": 19, "No": 19}), "E3": Counter({"No": 29, "Invalid": 9})}
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    bottom = np.zeros(4)
    for name, color in [("Yes", BLUE), ("No", ORANGE), ("Insufficient Evidence", GREEN), ("Invalid", GRAY)]:
        vals = np.array([dist[c][name] for c in ("E0", "E1", "E2", "E3")])
        ax.bar(["E0", "E1", "E2", "E3"], vals, bottom=bottom, label=name, color=color)
        for xi, vi, bi in zip(range(4), vals, bottom):
            if vi:
                ax.text(xi, bi + vi / 2, str(int(vi)), ha="center", va="center", color="white", fontweight="bold")
        bottom += vals
    ax.set_ylabel("Responses (n=38 per condition)")
    ax.set_title("Frozen-parser answer distribution")
    ax.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    savefig(fig, "04_primary_response_distribution")

    # Contact/near-miss E2 vs E3. Pair is the independent unit; bars show counts.
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.1), sharey=True)
    class_data = {"Contact history": {"E2": (19, 0, 0), "E3": (0, 16, 3)},
                  "Near-miss history": {"E2": (19, 0, 0), "E3": (13, 0, 6)}}
    for ax, (title, conditions) in zip(axes, class_data.items()):
        xx = np.arange(2)
        cor = [conditions[c][0] for c in ("E2", "E3")]
        wr = [conditions[c][1] for c in ("E2", "E3")]
        inv = [conditions[c][2] for c in ("E2", "E3")]
        ax.bar(xx, cor, color=BLUE, label="Correct")
        ax.bar(xx, wr, bottom=cor, color=RED, label="Valid but wrong")
        ax.bar(xx, inv, bottom=np.array(cor)+np.array(wr), color=GRAY, label="Invalid")
        ax.set_xticks(xx, ["E2", "E3"])
        ax.set_ylim(0, 19)
        ax.set_title(title)
        ax.set_ylabel("Histories (n=19)")
        for i in xx:
            total = cor[i] + wr[i] + inv[i]
            ax.text(i, total + 0.35, f"{cor[i]} correct", ha="center", fontsize=9)
    axes[1].legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.3), ncol=1)
    fig.suptitle("Accuracy and invalid responses by physical-history polarity")
    savefig(fig, "05_contact_nearmiss_e2_e3")

    # E2/E3 transitions.
    fig, ax = plt.subplots(figsize=(7.8, 4.2))
    cats = ["Correct → incorrect", "Persistent correct", "Invalid E3"]
    vals = [16, 13, 9]
    cols = [RED, GREEN, GRAY]
    bars = ax.bar(cats, vals, color=cols)
    for b, v in zip(bars, vals):
        ax.text(b.get_x()+b.get_width()/2, v+0.4, f"{v}/38", ha="center", fontweight="bold")
    ax.set_ylim(0, 19)
    ax.set_ylabel("Physical histories")
    ax.set_title("Independent E2-to-E3 transitions (E2 was 38/38 correct)")
    savefig(fig, "06_e2_e3_transitions")

    # Pair-level factors; n per level 6–7 pairs. From frozen summary.
    factor_rows = rows(EXP / "analysis_expanded_19_pairs/physical_factor_results.csv")
    factor_map = defaultdict(list)
    for r in factor_rows:
        factor_map[r["factor"]].append(r)
    factor_titles = {
        "contact_dwell_s": ("Contact duration", "seconds"),
        "near_miss_clearance_scene_units": ("Near-miss clearance", "scene units"),
        "approach_distance_scene_units": ("Approach distance", "scene units"),
        "event_start_s": ("Event start", "seconds"),
    }
    fig, axes = plt.subplots(2, 2, figsize=(11, 8.6), constrained_layout=True)
    for ax, factor in zip(axes.flat, factor_titles):
        seq = sorted(factor_map[factor], key=lambda r: float(r["factor_value"]))
        xx = np.arange(len(seq))
        cov = [float(r["valid_E2_E3_matched_history_n"])/float(r["expected_history_n"])*100 for r in seq]
        macro = [float(r["pair_macro_E3_accuracy"])*100 if r["pair_macro_E3_accuracy"] else 0.0 for r in seq]
        width = .36
        ax.bar(xx-width/2, cov, width, color=BLUE, label="E3 valid-output coverage")
        ax.bar(xx+width/2, macro, width, color=ORANGE, label="Pair-macro E3 accuracy among valid")
        ax.set_xticks(xx, [f"{float(r['factor_value']):g}\n{r['pair_n']} pairs" for r in seq])
        ax.set_ylim(0, 105)
        ax.set_ylabel("Percent")
        ax.set_title(f"{factor_titles[factor][0]} ({factor_titles[factor][1]})")
        ax.set_xlabel("Frozen parameter stratum")
        if ax is axes.flat[0]:
            ax.legend(frameon=False, fontsize=8)
    fig.suptitle("Exploratory physical-factor strata; pair-level summaries, n=6–7 per level")
    savefig(fig, "07_physical_factor_strata")

    # Representative E2->E3 contact-history regression: first frozen pair, transparent rule.
    dataset_cfg = json.loads((ROOT / "configs/expanded_contact_study_v1.json").read_text())
    p001 = next(p for p in dataset_cfg["pairs"] if p["pair_id"] == "P001")
    key = json.loads((ROOT / "data/synthetic_physics/expanded_contact_study_v1/private/analysis_key.json").read_text())
    h = next(x for x in key if x["pair_id"] == "P001" and x["condition"] == "E2" and x["answer"] == "yes")
    e3 = next(x for x in key if x["pair_id"] == "P001" and x["history_id"] == h["history_id"] and x["condition"] == "E3")
    pair_dir = ROOT / h["pair_directory"]
    source_indices = h["source_frame_indices"]
    center = len(source_indices)//2
    chosen_event = source_indices[max(0, center-2):center+2]
    extra = [i for i in e3["source_frame_indices"] if i not in source_indices]
    chosen_extra = extra[:4]
    fig, ax = plt.subplots(2, 4, figsize=(10, 5.3))
    for j, i in enumerate(chosen_event):
        path = pair_dir / "private/source_frames/contact" / f"frame_{i:06d}.png"
        ax[0,j].imshow(Image.open(path)); ax[0,j].set_title(f"Event frame {i}", fontsize=9); ax[0,j].axis("off")
    for j, i in enumerate(chosen_extra):
        path = pair_dir / "private/source_frames/contact" / f"frame_{i:06d}.png"
        ax[1,j].imshow(Image.open(path)); ax[1,j].set_title(f"E3-added frame {i}", fontsize=9); ax[1,j].axis("off")
    fig.suptitle("P001 contact history: E2 answer Yes → E3 answer No (legacy pair order; selected by frozen pair ID)")
    fig.text(.5, .01, "E3 retains the E2 event frames; lower row shows four E1-context frames added in E3. Outcome-selected illustration; not an aggregate estimate.", ha="center", fontsize=8)
    savefig(fig, "08_representative_contact_regression")

    # Diagnostic condition summary.
    diag = rows(DIAG / "diagnostic_analysis/condition_summary.csv")
    label_map = {
        "E2_LOGICAL_NEGATION_16": "E2 negation\n16 frames",
        "E2_PLUS_MATCHED_ENDPOINT_32": "E2 + endpoints\n32 frames",
        "E2_REPEAT_32": "E2 repeated\n32 frames",
        "E3_LOGICAL_NEGATION_32": "E3 negation\n32 frames",
        "E3_SAME_SET_EVENT_FIRST_32": "Event first\n32 frames",
        "E3_SAME_SET_EVENT_LAST_32": "Event last\n32 frames",
    }
    labels = [label_map[r["condition"]] for r in diag]
    valid_rate = [100*int(r["valid_n"])/int(r["n"]) for r in diag]
    acc_full = [100*int(r["correct_full_denominator"])/int(r["n"]) for r in diag]
    fig, ax = plt.subplots(figsize=(12.0, 5.0))
    xx = np.arange(len(labels)); width=.36
    ax.bar(xx-width/2, valid_rate, width, color=BLUE, label="Parser-valid responses")
    ax.bar(xx+width/2, acc_full, width, color=ORANGE, label="Correct / expected (invalid not recoded)")
    ax.set_xticks(xx, labels)
    ax.set_ylim(0, 105); ax.set_ylabel("Percent of 8 histories per condition")
    ax.set_title("48-request diagnostic: validity and full-denominator accuracy")
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(.5, -0.24), ncol=2)
    savefig(fig, "09_diagnostic_conditions")

    # Primary and diagnostic runtime/memory by frame count.
    raw = [json.loads(x) for x in (EXP / "raw_outputs.jsonl").read_text().splitlines() if x.strip()]
    times = defaultdict(list); memories = defaultdict(list)
    for r in raw:
        n = r["input_frame_count"]; d = r["remote_diagnostics"]
        times[n].append(d["inference_seconds"]); memories[n].append(d["peak_allocated_gib"])
    diag_raw = [json.loads(x) for x in (DIAG / "diagnostic_run/raw_outputs.jsonl").read_text().splitlines() if x.strip()]
    for r in diag_raw:
        n = r["diagnostics"]["input_frame_count"]; d = r["diagnostics"]
        times[n].append(d["inference_seconds"]); memories[n].append(d["peak_allocated_gib"])
    fig, ax = plt.subplots(1, 2, figsize=(9.4, 4.1))
    ns = [1,16,32]
    means = [np.mean(times[n]) for n in ns]
    peaks = [max(memories[n]) for n in ns]
    ax[0].bar(["1", "16", "32"], means, color=[GREEN, BLUE, ORANGE])
    ax[0].set_xlabel("Input frames (count)"); ax[0].set_ylabel("Mean generation latency (seconds)")
    ax[0].set_title("Observed H200 latency (primary + diagnostics)")
    for i,n in enumerate(ns): ax[0].text(i,means[i]+1,f"n={len(times[n])}",ha="center",fontsize=8)
    ax[1].bar(["1", "16", "32"], peaks, color=[GREEN, BLUE, ORANGE])
    ax[1].set_xlabel("Input frames (count)"); ax[1].set_ylabel("Peak allocated GPU memory (GiB)")
    ax[1].set_title("Maximum observed allocation")
    savefig(fig, "10_runtime_memory")

    # Offline sampling coverage only (no VLM responses). Reused E2 is oracle.
    samp = json.loads((SAMPLE / "sampling_manifest_audit.json").read_text())
    coverage = [json.loads(x) for x in (SAMPLE / "event_coverage_audit_private.jsonl").read_text().splitlines() if x.strip()]
    by = defaultdict(list)
    for r in coverage: by[r["strategy"]].append(r)
    order = ["uniform", "random", "motion_based", "oracle_event_aware"]
    display = ["Uniform", "Random", "Motion-based", "Oracle E2"]
    avg = [np.mean([r["selected_frames_inside_event_window"] for r in by[k]]) for k in order]
    any_cov = [100*np.mean([r["any_frame_inside_event_window"] for r in by[k]]) for k in order]
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    xx = np.arange(4)
    ax.bar(xx, avg, color=[GRAY, PURPLE, BLUE, ORANGE], label="Mean selected frames inside event window")
    ax.set_xticks(xx, display); ax.set_ylim(0, 17); ax.set_ylabel("Frames within frozen event window (of 16)")
    ax.set_title("Offline frame-selection coverage only (38 histories per strategy)")
    for i,(v,p) in enumerate(zip(avg,any_cov)):
        ax.text(i,v+.3,f"{v:.2f}; any-event {p:.0f}%",ha="center",fontsize=8)
    ax.text(.01,-.22,"No model calls: accuracy, validity, and runtime by strategy are pending approval.",transform=ax.transAxes,fontsize=9)
    savefig(fig, "11_sampling_event_coverage_offline")

    # Summary tables.
    with (TAB / "primary_condition_metrics.csv").open("w", newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(primary[0].keys())); w.writeheader(); w.writerows(primary)
    with (TAB / "physical_factor_results.csv").open("w", newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(factor_rows[0].keys())); w.writeheader(); w.writerows(factor_rows)
    with (TAB / "diagnostic_condition_summary.csv").open("w", newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(diag[0].keys())); w.writeheader(); w.writerows(diag)
    with (TAB / "sampling_event_coverage.csv").open("w", newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(coverage[0].keys())); w.writeheader(); w.writerows(coverage)
    shutil.copy2(EXP / "analysis_expanded_19_pairs/pair_results.csv", TAB / "pair_results.csv")
    shutil.copy2(EXP / "analysis_expanded_19_pairs/e2_e3_transitions_by_history.csv", TAB / "e2_e3_transitions_by_history.csv")
    with (TAB / "primary_polarity_metrics.csv").open("w", newline="") as f:
        fields = ["condition", "history_polarity", "ground_truth", "expected_n", "valid_n", "invalid_n",
                  "correct_n", "correct_over_expected", "correct_among_valid"]
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for condition, polarity, truth, expected, valid, invalid, correct_n in [
            ("E2", "contact", "yes", 19, 19, 0, 19),
            ("E2", "near_miss", "no", 19, 19, 0, 19),
            ("E3", "contact", "yes", 19, 16, 3, 0),
            ("E3", "near_miss", "no", 19, 13, 6, 13),
        ]:
            w.writerow({"condition": condition, "history_polarity": polarity, "ground_truth": truth,
                        "expected_n": expected, "valid_n": valid, "invalid_n": invalid,
                        "correct_n": correct_n, "correct_over_expected": f"{correct_n}/{expected}",
                        "correct_among_valid": f"{correct_n}/{valid}" if valid else "not_available"})
    print(json.dumps({"figure_dir": str(FIG), "table_dir": str(TAB),
                      "generated_figures": sorted(p.name for p in FIG.iterdir()),
                      "tables": sorted(p.name for p in TAB.iterdir()),
                      "sampling_manifest_status": samp["status"]}, indent=2))


if __name__ == "__main__":
    main()
