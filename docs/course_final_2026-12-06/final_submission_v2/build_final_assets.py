from pathlib import Path
import shutil
import csv
import json
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SRC = ROOT / "docs/course_final_2026-12-06/figures"

for name in ["01_controlled_histories.pdf", "02_e0_e3_design.pdf", "03_primary_evidence_awareness_and_accuracy.pdf", "05_contact_nearmiss_e2_e3.pdf", "06_e2_e3_transitions.pdf", "07_physical_factor_strata.pdf", "09_diagnostic_conditions.pdf", "10_runtime_memory.pdf", "11_sampling_event_coverage_offline.pdf"]:
    shutil.copy2(SRC / name, OUT / "figures" / name)

with (ROOT / "docs/course_final_2026-12-06/tables/primary_condition_metrics.csv").open() as f:
    direct_rows = {row["condition"]: row for row in csv.DictReader(f)}
rgb_summary = json.loads((ROOT / "outputs/method_development/geometry_grounded_review_v1/rgb_classifier_condition_summary.json").read_text())
rgb_rows = {row["condition"]: row for row in rgb_summary["condition_results"]}
with (ROOT / "docs/course_final_2026-12-06/tables/e2_e3_transitions_by_history.csv").open() as f:
    transition_rows = list(csv.DictReader(f))

def direct_correct_and_denom(condition):
    row = direct_rows[condition]
    if condition in {"E0", "E1"}:
        return int(row["descriptive_binary_label_match_n_not_credited"]), int(row["descriptive_binary_label_match_denominator_n"])
    if condition == "E2":
        return int(row["accuracy_correct_n"]), int(row["accuracy_denominator_valid_n"])
    return int(row["accuracy_correct_n"]), int(row["expected_n"])

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9,
    "axes.titlesize": 10, "axes.labelsize": 9,
    "figure.facecolor": "white", "axes.facecolor": "white",
    "axes.spines.top": False, "axes.spines.right": False,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.08,
})
conditions = ["E0", "E1", "E2", "E3"]
direct_counts = [direct_correct_and_denom(c) for c in conditions]
rgb_counts = [(int(rgb_rows[c]["valid_binary_outputs"] * rgb_rows[c]["binary_accuracy_expected_denominator"]), int(rgb_rows[c]["expected_histories"])) for c in conditions]
direct = np.array([100 * a / b for a, b in direct_counts])
rgb = np.array([100 * a / b for a, b in rgb_counts])
fig, ax = plt.subplots(figsize=(7.1, 3.45))
x = np.arange(4); w = 0.34
ax.bar(x-w/2, direct, w, color="#2B6F8A", label="Direct VLM", zorder=3)
ax.bar(x+w/2, rgb, w, color="#D28E3F", label="RGB distance rule", zorder=3)
ax.set_ylim(0, 118); ax.set_ylabel("Binary label accuracy (%)")
ax.set_xticks(x, conditions); ax.grid(axis="y", color="#d9e0e7", linewidth=.7, zorder=0)
ax.legend(frameon=False, ncol=2, loc="upper left")
for i, (a, b) in enumerate(zip(direct, rgb)):
    ax.text(i-w/2, a+2.2, f"{direct_counts[i][0]}/{direct_counts[i][1]}", ha="center", va="bottom", fontsize=8, color="#173041")
    ax.text(i+w/2, b+2.2, f"{rgb_counts[i][0]}/{rgb_counts[i][1]}", ha="center", va="bottom", fontsize=8, color="#173041")
ax.set_title("Matched-condition accuracy; E0/E1 matches are unsupported guesses")
fig.savefig(OUT / "figures" / "matched_vlm_rgb_accuracy.pdf")
fig.savefig(OUT / "figures" / "matched_vlm_rgb_accuracy.png", dpi=220)
plt.close(fig)

valid_e2 = sum(1 for row in transition_rows if row["E2_valid"] == "True")
invalid_e3 = sum(1 for row in transition_rows if row["E3_valid"] != "True")
valid_correct_e3 = sum(1 for row in transition_rows if row["E3_valid"] == "True" and row["E3_correct"] == "True")
valid_wrong_e3 = sum(1 for row in transition_rows if row["E3_valid"] == "True" and row["E3_correct"] != "True")
rgb_e2 = int(rgb_rows["E2"]["contact_correct"] + rgb_rows["E2"]["near_miss_correct"])
rgb_e3 = int(rgb_rows["E3"]["contact_correct"] + rgb_rows["E3"]["near_miss_correct"])
axes0_vals = [valid_e2, valid_correct_e3]
axes0_invalid = [0, invalid_e3]
axes0_wrong = [0, valid_wrong_e3]
fig, axes = plt.subplots(1, 2, figsize=(7.1, 3.0), sharey=True)
axes[0].bar(["E2", "E3"], axes0_vals, color="#2B6F8A")
axes[0].bar(["E2", "E3"], axes0_wrong, bottom=axes0_vals, color="#C56B62", label="Valid incorrect")
bottom_invalid = [a+b for a,b in zip(axes0_vals,axes0_wrong)]
axes[0].bar(["E2", "E3"], axes0_invalid, bottom=bottom_invalid, color="#C6CDD5", hatch="///", label="Invalid / missing")
axes[0].set_title("Direct VLM (38 expected)"); axes[0].set_ylabel("Histories")
axes[0].text(0, valid_e2+0.5, f"{valid_e2} correct", ha="center", fontsize=8)
axes[0].text(1, valid_correct_e3+0.5, f"{valid_correct_e3} correct", ha="center", fontsize=8)
axes[0].text(1, valid_correct_e3+valid_wrong_e3/2, f"{valid_wrong_e3} valid errors", ha="center", fontsize=8)
axes[0].text(1, sum(axes0_vals)+valid_wrong_e3+invalid_e3/2, f"{invalid_e3} invalid", ha="center", fontsize=8)
axes[1].bar(["E2", "E3"], [rgb_e2, rgb_e3], color="#D28E3F")
axes[1].set_title("RGB min-distance rule (38 expected)")
axes[1].text(0, rgb_e2+0.5, f"{rgb_e2} correct", ha="center", fontsize=8); axes[1].text(1, rgb_e3+0.5, f"{rgb_e3} correct", ha="center", fontsize=8)
for ax in axes:
    ax.set_ylim(0, 48); ax.grid(axis="y", color="#d9e0e7", linewidth=.7); ax.set_axisbelow(True)
fig.suptitle("E2-to-E3 outcomes: independent conditions, not sequential updates", fontsize=10)
fig.tight_layout()
fig.savefig(OUT / "figures" / "e2_e3_matched_outcomes.pdf")
fig.savefig(OUT / "figures" / "e2_e3_matched_outcomes.png", dpi=220)
plt.close(fig)

print("Built 11 copied frozen figures and 2 derived figures in", OUT / "figures")
