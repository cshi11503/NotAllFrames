"""Apply the frozen 8 px RGB distance rule to the exact Dense32 (and E2 control) inputs.

Same tracker and threshold as
method_dev/geometry_grounded_review_v1/audit_rgb_classifier_conditions.py:
estimate the red-puck / blue-bumper surface gap in every frame the model saw,
answer Yes if the minimum gap is <= 8 px, otherwise No. No model calls, no GPU.

Reads outputs/dense32_v1/requests.json (written by `dense32_experiment.py build`)
and writes one row per request to
docs/course_final_2026-12-06/final_submission_v4/dense32_rgb_rule_results.csv.

    python scripts/dense32_rgb_rule.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "method_dev/geometry_guided_v1"))
from geometry_guided import track_rgb_frame  # noqa: E402

THRESHOLD_PX = 8.0
REQUESTS = ROOT / "outputs/dense32_v1/requests.json"
OUT = ROOT / "docs/course_final_2026-12-06/final_submission_v4/dense32_rgb_rule_results.csv"


def surface_gap(path: Path) -> float | None:
    red, blue = track_rgb_frame(np.asarray(Image.open(path).convert("RGB")))
    if not (red.visible and blue.visible):
        return None
    return float(np.hypot(red.center_x - blue.center_x, red.center_y - blue.center_y)
                 - red.radius - blue.radius)


def main() -> None:
    requests = json.loads(REQUESTS.read_text())["requests"]
    rows = []
    for r in requests:
        gaps = [surface_gap(ROOT / f) for f in r["frames"]]
        valid = all(g is not None for g in gaps)
        min_gap = min(gaps) if valid else None
        answer = "invalid" if min_gap is None else ("yes" if min_gap <= THRESHOLD_PX else "no")
        rows.append({
            "request_id": r["request_id"], "condition": r["condition"], "pair_id": r["pair_id"],
            "history_id": r["history_id"], "ground_truth": r["ground_truth"],
            "frame_count": len(r["frames"]),
            "min_rgb_surface_gap_px": None if min_gap is None else round(min_gap, 3),
            "threshold_px": THRESHOLD_PX, "rule_answer": answer,
            "correct": answer == r["ground_truth"],
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    for cond in ("E2_control", "Dense32"):
        sub = [x for x in rows if x["condition"] == cond]
        if not sub:
            continue
        pos = [x for x in sub if x["ground_truth"] == "yes"]
        neg = [x for x in sub if x["ground_truth"] == "no"]
        gaps_pos = [x["min_rgb_surface_gap_px"] for x in pos if x["min_rgb_surface_gap_px"] is not None]
        gaps_neg = [x["min_rgb_surface_gap_px"] for x in neg if x["min_rgb_surface_gap_px"] is not None]
        print(f"{cond}: {sum(x['correct'] for x in sub)}/{len(sub)} correct "
              f"(contact {sum(x['correct'] for x in pos)}/{len(pos)}, "
              f"near-miss {sum(x['correct'] for x in neg)}/{len(neg)}), "
              f"invalid {sum(x['rule_answer'] == 'invalid' for x in sub)}; "
              f"largest contact min-gap {max(gaps_pos):.2f} px, "
              f"smallest near-miss min-gap {min(gaps_neg):.2f} px")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
