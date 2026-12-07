#!/usr/bin/env python3
"""Dense32 follow-up: is the E3 regression caused by off-event frames or by 32 frames?

Two conditions per history (38 histories from the 19 expanded pairs):
  E2_control  the existing 16 event-focused E2 frames (checks this setup reproduces E2)
  Dense32     those 16 E2 frames + 16 new frames rendered *between* them, all inside the
              event window, in time order. Same frame count as E3, but no off-event frames.

Commands (run in order):
  python scripts/dense32_experiment.py build                  # local, free
  python scripts/dense32_experiment.py download               # Modal CPU, one-time, cents
  python scripts/dense32_experiment.py run --pairs P001,P002  # pilot: 8 requests
  python scripts/dense32_experiment.py run                    # everything not yet done
  python scripts/dense32_experiment.py results                # summary table
  python scripts/dense32_experiment.py export                 # per-request CSV into docs/

Uses the same model, prompt, question and parser as the primary study. Re-running `run`
skips requests that already succeeded, so an interrupted run can simply be restarted.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from PIL import Image, ImageChops  # noqa: E402

from course_engine.runner import make_prompt, parse_response  # noqa: E402
from expanded_contact_dataset import design_configs  # noqa: E402
from synthetic_pilot.parameterized_generator import FPS, render_frame_at_time  # noqa: E402

QUESTION = "During its pass around the blue bumper, does the red puck touch it?"
KEY = ROOT / "data/synthetic_physics/expanded_contact_study_v1/private/analysis_key.json"
FRAME_DIR = ROOT / "data/synthetic_physics/dense32_v1"
OUT = ROOT / "outputs/dense32_v1"
MANIFEST = OUT / "requests.json"
RESULTS = OUT / "results.jsonl"
ORIGINAL = ROOT / "docs/course_final_2026-12-06/tables/e2_e3_transitions_by_history.csv"
CONDITIONS = ("E2_control", "Dense32")
SECONDS_PER_REQUEST = {"E2_control": 18, "Dense32": 65}
USD_PER_SECOND = 0.00185  # observed H200 rate in the primary run


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inbetween_times(e2_indices: list[int]) -> list[float]:
    """16 new times inside the event: the midpoint of each gap between consecutive E2
    frames (15 gaps), except the central gap, which gets two frames at 1/3 and 2/3."""
    times = []
    for k in range(len(e2_indices) - 1):
        a, b = e2_indices[k], e2_indices[k + 1]
        fractions = (1 / 3, 2 / 3) if k == 7 else (1 / 2,)
        times.extend((a + f * (b - a)) / FPS for f in fractions)
    assert len(times) == 16
    return times


def build() -> None:
    rows = json.loads(KEY.read_text())
    configs = {c.pair_id: c for c in design_configs()}
    e2_rows = sorted((r for r in rows if r["condition"] == "E2"), key=lambda r: (r["pair_id"], r["answer"]))
    prompt = make_prompt(QUESTION, "core")
    requests, mismatches = [], 0
    for r in e2_rows:
        cfg = configs[r["pair_id"]]
        history = "contact" if r["answer"] == "yes" else "near_miss"
        pair_dir = ROOT / r["pair_directory"]
        e2_paths = [pair_dir / p for p in r["relative_frames"]]

        # Sanity check: our renderer reproduces the stored E2 frames pixel-for-pixel.
        for idx, path in zip(r["source_frame_indices"], e2_paths):
            stored = Image.open(path).convert("RGB")
            if ImageChops.difference(stored, render_frame_at_time(cfg, history, idx / FPS)).getbbox():
                mismatches += 1

        hist_dir = FRAME_DIR / r["history_id"]
        hist_dir.mkdir(parents=True, exist_ok=True)
        timeline = [(idx / FPS, path) for idx, path in zip(r["source_frame_indices"], e2_paths)]
        for t in inbetween_times(r["source_frame_indices"]):
            path = hist_dir / f"t_{t:09.6f}.png"
            if not path.exists():
                render_frame_at_time(cfg, history, t).save(path, format="PNG", optimize=False)
            timeline.append((t, path))
        timeline.sort()
        assert len(timeline) == 32 and len({t for t, _ in timeline}) == 32

        frames = {"E2_control": e2_paths, "Dense32": [p for _, p in timeline]}
        for cond in CONDITIONS:
            requests.append({
                "request_id": f"{cond}/{r['pair_id']}/{r['history_id']}",
                "condition": cond, "pair_id": r["pair_id"], "history_id": r["history_id"],
                "ground_truth": r["answer"], "history": history,
                "frame_times_s": ([i / FPS for i in r["source_frame_indices"]] if cond == "E2_control"
                                  else [t for t, _ in timeline]),
                "frames": [str(p.relative_to(ROOT)) for p in frames[cond]],
                "frame_sha256": [sha(p.read_bytes()) for p in frames[cond]],
                "prompt": prompt,
            })
    if mismatches:
        raise SystemExit(f"{mismatches} stored E2 frames differ from re-rendered pixels; stopping.")
    OUT.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({"created_utc": datetime.now(timezone.utc).isoformat(),
                                    "question": QUESTION, "requests": requests}, indent=2) + "\n")
    n = {c: sum(q["condition"] == c for q in requests) for c in CONDITIONS}
    cost = sum(SECONDS_PER_REQUEST[c] * k for c, k in n.items()) * USD_PER_SECOND
    print(f"Built {len(requests)} requests {n}; E2 re-render pixel check passed for all "
          f"{len(e2_rows) * 16} frames.\nNew frames: {FRAME_DIR.relative_to(ROOT)}\n"
          f"Manifest:   {MANIFEST.relative_to(ROOT)}\nEstimated full-run cost: ~${cost:.2f} + startup")


def download() -> None:
    import modal
    from course_engine.modal_app_dense32 import app, download_model
    with modal.enable_output(), app.run():
        print(download_model.remote())


def done_ids() -> set[str]:
    if not RESULTS.exists():
        return set()
    return {json.loads(l)["request_id"] for l in RESULTS.read_text().splitlines()
            if l.strip() and json.loads(l).get("ok")}


def run(pairs: str | None, conditions: str | None) -> None:
    import modal
    from course_engine.modal_app_dense32 import Dense32Model, app

    requests = json.loads(MANIFEST.read_text())["requests"]
    if pairs:
        requests = [q for q in requests if q["pair_id"] in pairs.split(",")]
    if conditions:
        requests = [q for q in requests if q["condition"] in conditions.split(",")]
    done = done_ids()
    todo = [q for q in requests if q["request_id"] not in done]
    est = sum(SECONDS_PER_REQUEST[q["condition"]] for q in todo)
    print(f"{len(todo)} requests to run ({len(requests) - len(todo)} already done). "
          f"Estimated ~{est / 60:.0f} min, ~${est * USD_PER_SECOND:.2f} + a few minutes of startup.")
    if not todo:
        return
    with modal.enable_output(), app.run():
        model = Dense32Model()
        for i, q in enumerate(todo, 1):
            payloads = [(ROOT / p).read_bytes() for p in q["frames"]]
            if [sha(b) for b in payloads] != q["frame_sha256"]:
                raise SystemExit(f"Frame files changed since build for {q['request_id']}")
            try:
                resp = json.loads(model.infer.remote(q["prompt"], payloads))
            except Exception as exc:  # network/Modal error: record and move on
                resp = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
            row = {"request_id": q["request_id"], "ok": resp["ok"],
                   "completed_utc": datetime.now(timezone.utc).isoformat()}
            if resp["ok"]:
                parsed = parse_response(resp["raw_output"], "core")
                row.update(raw_output=resp["raw_output"], answer=parsed.answer,
                           valid=parsed.valid, diagnostics=resp["diagnostics"])
                summary = f"answer={parsed.answer} (truth={q['ground_truth']})"
            else:
                row["error"] = resp.get("error")
                summary = f"ERROR {resp.get('error')}"
            with RESULTS.open("a") as f:
                f.write(json.dumps(row) + "\n")
            print(f"[{i}/{len(todo)}] {q['request_id']}: {summary}", flush=True)


def results() -> None:
    requests = {q["request_id"]: q for q in json.loads(MANIFEST.read_text())["requests"]}
    latest = {}
    if RESULTS.exists():
        for line in RESULTS.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                if row["ok"] or row["request_id"] not in latest:
                    latest[row["request_id"]] = row
    original = list(csv.DictReader(ORIGINAL.open()))

    def cell(hits: int, n: int) -> str:
        return f"{hits}/{n}" if n else "-"

    print(f"{'Condition':<22}{'Contact correct':>17}{'Near-miss correct':>19}{'Unparseable':>13}{'Done':>7}")
    # Recompute correctness from the answers: the CSV's E2_correct column is False for
    # histories whose *E3* output was invalid, although their E2 answers are correct.
    def ok(r: dict, col: str) -> bool:
        return r[f"{col}_valid"] == "True" and r[f"{col}_answer"] == r["ground_truth_answer"]

    for name, col in (("E2 (original)", "E2"), ("E3 (original)", "E3")):
        c = [r for r in original if r["ground_truth_answer"] == "yes"]
        m = [r for r in original if r["ground_truth_answer"] == "no"]
        bad = sum(r[f"{col}_valid"] != "True" for r in original)
        print(f"{name:<22}{cell(sum(ok(r, col) for r in c), len(c)):>17}"
              f"{cell(sum(ok(r, col) for r in m), len(m)):>19}{bad:>13}{len(original):>7}")
    for cond in CONDITIONS:
        qs = [q for q in requests.values() if q["condition"] == cond]
        got = [(q, latest[q["request_id"]]) for q in qs if latest.get(q["request_id"], {}).get("ok")]
        c = [(q, r) for q, r in got if q["ground_truth"] == "yes"]
        m = [(q, r) for q, r in got if q["ground_truth"] == "no"]
        bad = sum(not r["valid"] for _, r in got)
        print(f"{cond + ' (new)':<22}{cell(sum(r['answer'] == 'yes' for _, r in c), len(c)):>17}"
              f"{cell(sum(r['answer'] == 'no' for _, r in m), len(m)):>19}{bad:>13}{f'{len(got)}/{len(qs)}':>7}")

    orig_by = {r["history_id"]: r for r in original}
    print("\nPer history (contact videos are where E3 failed):")
    print(f"{'pair':<6}{'truth':<7}{'E2 orig':<9}{'E3 orig':<9}{'E2 ctrl':<9}{'Dense32':<9}")
    for q in sorted((q for q in requests.values() if q["condition"] == "Dense32"),
                    key=lambda q: (q["ground_truth"] != "yes", q["pair_id"])):
        o = orig_by.get(q["history_id"], {})
        e2c = latest.get(q["request_id"].replace("Dense32", "E2_control"), {})
        d = latest.get(q["request_id"], {})
        fmt = lambda r: (r.get("answer", "?") if r.get("ok") else "-")  # noqa: E731
        print(f"{q['pair_id']:<6}{q['ground_truth']:<7}{o.get('E2_answer', '?'):<9}"
              f"{(o.get('E3_answer') or 'invalid') if o.get('E3_valid') == 'True' else 'invalid':<9}"
              f"{fmt(e2c):<9}{fmt(d):<9}")


def export(path: Path) -> None:
    """Write one row per completed request (versionable; outputs/ is git-ignored)."""
    from synthetic_pilot.parameterized_generator import signed_gap, state

    configs = {c.pair_id: c for c in design_configs()}
    latest = {}
    for line in RESULTS.read_text().splitlines():
        if line.strip():
            row = json.loads(line)
            if row["ok"]:
                latest[row["request_id"]] = row
    fields = ["request_id", "condition", "pair_id", "history_id", "ground_truth", "answer",
              "response_valid", "correct", "frame_count", "frames_showing_contact", "input_tokens",
              "generated_tokens", "inference_seconds", "peak_allocated_gib", "gpu", "raw_output"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for q in json.loads(MANIFEST.read_text())["requests"]:
            r = latest.get(q["request_id"])
            if r is None:
                continue
            cfg = configs[q["pair_id"]]
            touching = sum(signed_gap(cfg, *state(cfg, q["history"], t)) <= 1e-6 for t in q["frame_times_s"])
            d = r["diagnostics"]
            w.writerow({"request_id": q["request_id"], "condition": q["condition"], "pair_id": q["pair_id"],
                        "history_id": q["history_id"], "ground_truth": q["ground_truth"],
                        "answer": r["answer"], "response_valid": r["valid"],
                        "correct": r["valid"] and r["answer"] == q["ground_truth"],
                        "frame_count": len(q["frames"]), "frames_showing_contact": touching,
                        "input_tokens": d["input_tokens"], "generated_tokens": d["generated_tokens"],
                        "inference_seconds": round(d["inference_seconds"], 3),
                        "peak_allocated_gib": round(d["peak_allocated_gib"], 3), "gpu": d["gpu_name"],
                        "raw_output": r["raw_output"]})
    print(f"Wrote {len(latest)} rows to {path.relative_to(ROOT)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    sub.add_parser("download")
    r = sub.add_parser("run")
    r.add_argument("--pairs", help="comma-separated pair ids, e.g. P001,P002 (default: all)")
    r.add_argument("--conditions", help="comma-separated, e.g. Dense32 (default: both)")
    sub.add_parser("results")
    e = sub.add_parser("export")
    e.add_argument("--out", default="docs/course_final_2026-12-06/final_submission_v4/dense32_request_results.csv")
    args = ap.parse_args()
    if args.cmd == "build":
        build()
    elif args.cmd == "download":
        download()
    elif args.cmd == "run":
        run(args.pairs, args.conditions)
    elif args.cmd == "export":
        export(ROOT / args.out)
    else:
        results()


if __name__ == "__main__":
    main()
