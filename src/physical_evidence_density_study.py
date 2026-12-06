"""Reproducible CPU study of observation density and active contact sampling.

This is a development-fixture study, separate from the frozen VLM benchmark.
Verifier and selectors receive only noisy observations, public geometry/window,
error radii, and a fixed speed bound. Analytic fixture truth is scored afterward.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import statistics
import time
from dataclasses import asdict
from pathlib import Path
from typing import Iterable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.physical_evidence_verifier import (
    Certificate, Observation, Witness, WitnessPair, verify_contact_event,
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/physical_evidence_density_v1.json"
OUT = ROOT / "outputs/development/physical_evidence_density_v1"


def load_config() -> tuple[dict, str]:
    raw = CONFIG.read_bytes()
    cfg = json.loads(raw)
    return cfg, hashlib.sha256(raw).hexdigest()


def trajectory(polarity: str, t: float, dwell: float, clearance: float,
               radius_sum: float) -> tuple[float, float]:
    """Relative center path. Same endpoints; contact path has a central dwell."""
    if polarity == "contact":
        ta = (1.0 - dwell) / 2.0
        if t < ta:
            return (-2.0 + (2.0 / ta) * t, 0.0)
        if t <= ta + dwell:
            return (0.0, 0.0)
        return ((2.0 / (1.0 - ta - dwell)) * (t - ta - dwell), 0.0)
    if polarity == "near_miss":
        apex_y = radius_sum + clearance
        if t <= 0.5:
            return (-2.0 + 4.0 * t, 2.0 * apex_y * t)
        return (4.0 * t - 2.0, 2.0 * apex_y * (1.0 - t))
    raise ValueError(polarity)


def max_fixture_speed(polarity: str, dwell: float, clearance: float,
                      radius_sum: float) -> float:
    if polarity == "contact":
        return 4.0 / (1.0 - dwell)
    return 2.0 * math.hypot(2.0, radius_sum + clearance)


def make_observation(t: float, polarity: str, dwell: float, clearance: float,
                     eps: float, phase: float, radius_sum: float) -> Observation:
    x, y = trajectory(polarity, t, dwell, clearance, radius_sum)
    # Deterministic observation error, bounded by eps; same rule for both labels.
    theta = 2.0 * math.pi * 7.0 * t + phase
    x += 0.5 * eps * math.cos(theta)
    y += 0.5 * eps * math.sin(theta)
    return Observation(t, (x, y), (0.0, 0.0), eps, 0.0)


def relative(o: Observation) -> tuple[float, float]:
    return (o.object_a[0] - o.object_b[0], o.object_a[1] - o.object_b[1])


def witness_candidates(obs: tuple[Observation, ...]) -> Iterable[WitnessPair]:
    """Propose label-blind piecewise-linear opposing paths; verifier validates them."""
    if len(obs) < 2:
        return
    ts = [o.timestamp for o in obs]
    ps = [relative(o) for o in obs]
    mids = [(a + b) / 2 for a, b in zip(ts, ts[1:])]

    def assemble(targets: dict[int, tuple[float, float]]) -> Witness:
        knots = []
        for i, (t, p) in enumerate(zip(ts, ps)):
            knots.append((t, p))
            if i < len(mids):
                knots.append((mids[i], targets.get(i, ((p[0] + ps[i+1][0]) / 2,
                                                        (p[1] + ps[i+1][1]) / 2))))
        return Witness(tuple(knots))

    # Rank candidate gaps using observed endpoint distances alone. Test only the
    # three most contact-like gaps to keep exact-rational witness validation cheap.
    # This is a conservative witness search: failure remains UNRESOLVED.
    ranked = sorted(range(len(mids)), key=lambda i: (
        (math.hypot(*ps[i]) + math.hypot(*ps[i+1])) / 2,
        -(ts[i+1] - ts[i]), i
    ))[:3]
    for i in ranked:
        contact = assemble({i: (0.0, 0.0)})
        # A small label-blind lateral detour; validator checks speed and clearance.
        targets = {j: ((ps[j][0] + ps[j+1][0]) / 2,
                       (ps[j][1] + ps[j+1][1]) / 2 + 0.6)
                   for j in range(len(mids))}
        noncontact = assemble(targets)
        yield WitnessPair(contact, noncontact)


def verify(obs: tuple[Observation, ...], cfg: dict) -> tuple[Certificate, float, str]:
    radii = cfg["circle_radii"]
    start = time.perf_counter()
    result = verify_contact_event(
        obs, tuple(cfg["query_interval"]), radii[0], radii[1],
        cfg["relative_speed_bound"],
    )
    elapsed = time.perf_counter() - start
    if result.certificate in (Certificate.CERTIFIED_POSITIVE, Certificate.CERTIFIED_NEGATIVE):
        return result.certificate, elapsed, result.reason
    # Ambiguity needs a pair of valid witnesses. The verifier checks all constraints.
    for pair in witness_candidates(obs):
        start = time.perf_counter()
        result = verify_contact_event(obs, tuple(cfg["query_interval"]), radii[0], radii[1],
                                      cfg["relative_speed_bound"], pair)
        elapsed += time.perf_counter() - start
        if result.certificate == Certificate.PHYSICALLY_AMBIGUOUS:
            return result.certificate, elapsed, result.reason
    return result.certificate, elapsed, result.reason


def times_for_budget(n: int, bounds: tuple[float, float]) -> list[float]:
    lo, hi = bounds
    return [lo + (hi - lo) * i / (n - 1) for i in range(n)]


def outcome_row(cfg: dict, obs: tuple[Observation, ...], truth: str, *,
                scenario: str, budget: int, coverage: str, dwell: float,
                clearance: float, eps: float, runtime: float, reason: str) -> dict:
    cert = verify(obs, cfg)[0]
    correct = ((truth == "contact" and cert == Certificate.CERTIFIED_POSITIVE) or
               (truth == "near_miss" and cert == Certificate.CERTIFIED_NEGATIVE))
    false = ((truth == "contact" and cert == Certificate.CERTIFIED_NEGATIVE) or
             (truth == "near_miss" and cert == Certificate.CERTIFIED_POSITIVE))
    return {
        "scenario": scenario, "truth_polarity": truth, "coverage": coverage,
        "budget": budget, "dwell": dwell, "clearance": clearance,
        "measurement_error": eps, "certificate": cert.value,
        "correct_certificate": int(correct), "false_certificate": int(false),
        "physically_ambiguous": int(cert == Certificate.PHYSICALLY_AMBIGUOUS),
        "unresolved": int(cert == Certificate.UNRESOLVED),
        "runtime_ms": runtime * 1000.0, "reason": reason,
    }


def scenario_settings(cfg: dict):
    """Only cross each event with its meaningful physical parameter and noise."""
    for di, dwell in enumerate(cfg["contact_dwell_durations"]):
        for ei, eps in enumerate(cfg["observation_error_radii"]):
            phase = 0.37 * (di + 1) + 0.11 * (ei + 1)
            yield (f"contact_d{di+1}_e{ei+1}", "contact", dwell, 0.0, eps, phase)
    for ci, clearance in enumerate(cfg["near_miss_surface_clearances"]):
        for ei, eps in enumerate(cfg["observation_error_radii"]):
            phase = 0.23 * (ci + 1) + 0.11 * (ei + 1)
            yield (f"near_miss_c{ci+1}_e{ei+1}", "near_miss", 0.0, clearance, eps, phase)


def run_density(cfg: dict) -> list[dict]:
    rows = []
    radii = cfg["circle_radii"]
    rsum = sum(radii)
    for scenario, truth, dwell, clearance, eps, phase in scenario_settings(cfg):
        vmax = max_fixture_speed(truth, dwell, clearance, rsum)
        if vmax > cfg["relative_speed_bound"] + 1e-12:
            raise AssertionError(f"fixture exceeds public speed bound: {scenario}/{vmax}")
        for coverage, bounds in cfg["coverage_modes"].items():
            for n in cfg["observation_budgets"]:
                ts = times_for_budget(n, tuple(bounds))
                obs = tuple(make_observation(t, truth, dwell, clearance, eps, phase, rsum) for t in ts)
                cert, elapsed, reason = verify(obs, cfg)
                correct = ((truth == "contact" and cert == Certificate.CERTIFIED_POSITIVE) or
                           (truth == "near_miss" and cert == Certificate.CERTIFIED_NEGATIVE))
                false = ((truth == "contact" and cert == Certificate.CERTIFIED_NEGATIVE) or
                         (truth == "near_miss" and cert == Certificate.CERTIFIED_POSITIVE))
                rows.append({
                    "scenario": scenario, "truth_polarity": truth, "coverage": coverage,
                    "budget": n, "dwell": dwell, "clearance": clearance,
                    "contact_duration": (0.25 + 0.75*dwell) if truth == "contact" else 0.0,
                    "measurement_error": eps, "certificate": cert.value,
                    "between_frame_contact": int(truth == "contact" and not any(
                        trajectory(truth, t, dwell, clearance, rsum)[0]**2 +
                        trajectory(truth, t, dwell, clearance, rsum)[1]**2 <= rsum**2 for t in ts)),
                    "correct_certificate": int(correct), "false_certificate": int(false),
                    "physically_ambiguous": int(cert == Certificate.PHYSICALLY_AMBIGUOUS),
                    "unresolved": int(cert == Certificate.UNRESOLVED),
                    "runtime_ms": elapsed * 1000.0, "reason": reason,
                })
    return rows


def local_interval_score(obs: tuple[Observation, ...], cfg: dict, i: int) -> tuple[bool, float]:
    """Label-blind interval lower-bound check; score is conservative lower clearance."""
    a, b = obs[i], obs[i+1]
    ra = sum(cfg["circle_radii"])
    pa, pb = relative(a), relative(b)
    da, db = math.hypot(*pa), math.hypot(*pb)
    eps_a = a.error_a + a.error_b
    eps_b = b.error_a + b.error_b
    if min(da + eps_a, db + eps_b) <= ra:
        # An endpoint already guarantees contact under the supplied error bound.
        return True, -ra
    lower = min(da - eps_a, db - eps_b) - cfg["relative_speed_bound"] * (b.timestamp - a.timestamp) / 2 - ra
    return lower > 0, lower


def choose_next(method: str, obs: tuple[Observation, ...], candidates: list[float],
                cfg: dict, rng: random.Random) -> float:
    available = [t for t in candidates if all(abs(t-o.timestamp) > 1e-12 for o in obs)]
    if method == "random":
        return rng.choice(available)
    gaps = [(obs[i+1].timestamp - obs[i].timestamp, i) for i in range(len(obs)-1)]
    if method == "uniform":
        # Midpoint of widest temporal gap; geometry blind.
        width, i = max(gaps, key=lambda z: (z[0], -z[1]))
        target = (obs[i].timestamp + obs[i+1].timestamp) / 2
        return min(available, key=lambda t: abs(t-target))
    unresolved = []
    for width, i in gaps:
        certified, score = local_interval_score(obs, cfg, i)
        if not certified:
            unresolved.append((width, score, i))
    if not unresolved:
        width, i = max(gaps, key=lambda z: (z[0], -z[1]))
        target = (obs[i].timestamp + obs[i+1].timestamp) / 2
    elif method == "longest_unresolved_interval":
        _, _, i = max(unresolved, key=lambda z: (z[0], -z[2]))
        target = (obs[i].timestamp + obs[i+1].timestamp) / 2
    elif method == "physical_guided":
        # More negative lower clearance means greater potential contact risk.
        _, _, i = min(unresolved, key=lambda z: (z[1], -z[0], z[2]))
        target = (obs[i].timestamp + obs[i+1].timestamp) / 2
    else:
        raise ValueError(method)
    return min(available, key=lambda t: abs(t-target))


def run_selectors(cfg: dict) -> list[dict]:
    rows = []
    radii = cfg["circle_radii"]
    rsum = sum(radii)
    den = cfg["selector_candidate_grid_denominator"]
    candidates = [i / den for i in range(den + 1)]
    methods = cfg["selectors"]
    for scenario, truth, dwell, clearance, eps, phase in scenario_settings(cfg):
        for method in methods:
            reps = cfg["selector_random_repetitions"] if method == "random" else 1
            for rep in range(reps):
                seed = cfg["seed"] + sum(ord(c) for c in scenario) * 31 + rep
                rng = random.Random(seed)
                obs = tuple(make_observation(t, truth, dwell, clearance, eps, phase, rsum)
                            for t in cfg["selector_initial_timestamps"])
                by_budget = {}
                max_n = max(cfg["observation_budgets"])
                for n in range(len(obs), max_n + 1):
                    if n in cfg["observation_budgets"]:
                        cert, elapsed, reason = verify(obs, cfg)
                        correct = ((truth == "contact" and cert == Certificate.CERTIFIED_POSITIVE) or
                                   (truth == "near_miss" and cert == Certificate.CERTIFIED_NEGATIVE))
                        by_budget[n] = (cert, elapsed, reason, correct)
                    if n < max_n:
                        t = choose_next(method, obs, candidates, cfg, rng)
                        new = make_observation(t, truth, dwell, clearance, eps, phase, rsum)
                        obs = tuple(sorted((*obs, new), key=lambda o: o.timestamp))
                for n, (cert, elapsed, reason, correct) in by_budget.items():
                    rows.append({
                        "scenario": scenario, "truth_polarity": truth, "selector": method,
                        "replicate": rep, "budget": n, "dwell": dwell,
                        "clearance": clearance, "measurement_error": eps,
                        "certificate": cert.value, "correct_certificate": int(correct),
                        "decisive_certificate": int(cert in (Certificate.CERTIFIED_POSITIVE,
                                                              Certificate.CERTIFIED_NEGATIVE)),
                        "physically_ambiguous": int(cert == Certificate.PHYSICALLY_AMBIGUOUS),
                        "unresolved": int(cert == Certificate.UNRESOLVED),
                        "runtime_ms": elapsed * 1000.0, "reason": reason,
                    })
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def aggregate(rows: list[dict], group_fields: list[str], value_fields: list[str]) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        key = tuple(row[k] for k in group_fields)
        groups.setdefault(key, []).append(row)
    out = []
    for key, values in sorted(groups.items(), key=lambda kv: tuple(map(str, kv[0]))):
        r = dict(zip(group_fields, key))
        for field in value_fields:
            vals = [float(x[field]) for x in values]
            r[field] = (statistics.median(vals) if field == "runtime_ms"
                        else statistics.mean(vals))
        r["n"] = len(values)
        out.append(r)
    return out


def make_plots(density: list[dict], selectors: list[dict], summary: list[dict]) -> None:
    plot_dir = OUT / "plots"
    plot_dir.mkdir(parents=True, exist_ok=True)
    colors = {"contact": "#3274a1", "near_miss": "#c44e52"}
    for coverage in ("complete", "incomplete"):
        fig, ax = plt.subplots(figsize=(7.0, 4.3))
        for truth in ("contact", "near_miss"):
            points = [r for r in summary if r["coverage"] == coverage and r["truth_polarity"] == truth]
            points.sort(key=lambda x: int(x["budget"]))
            ax.plot([int(r["budget"]) for r in points], [r["correct_certificate"] * 100 for r in points],
                    marker="o", label=f"{truth}: correct certificate", color=colors[truth])
            ax.plot([int(r["budget"]) for r in points], [r["physically_ambiguous"] * 100 for r in points],
                    marker="s", linestyle="--", label=f"{truth}: physically ambiguous", color=colors[truth], alpha=.65)
        ax.set_xscale("log", base=2)
        ax.set_xticks([2, 4, 8, 16, 32], labels=["2", "4", "8", "16", "32"])
        ax.set_xlabel("Observed frames (count)")
        ax.set_ylabel("Scenario rate (%)")
        ax.set_title(f"Verifier outcomes by observation budget — {coverage} coverage")
        ax.set_ylim(0, 100)
        ax.grid(axis="y", alpha=.25)
        ax.legend(fontsize=8, frameon=False)
        fig.text(.01, .01, "Source: deterministic analytic development fixtures; complete study v1.", fontsize=8)
        fig.tight_layout(rect=(0, .04, 1, 1))
        fig.savefig(plot_dir / f"density_{coverage}.png", dpi=160)
        plt.close(fig)

    # Equal-budget correct-certificate rates, separately by event polarity.
    ag = aggregate(selectors, ["selector", "truth_polarity", "budget"], ["correct_certificate"])
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 4.3), sharey=True)
    palette = {"uniform": "#4c72b0", "random": "#999999", "longest_unresolved_interval": "#dd8452", "physical_guided": "#55a868"}
    for ax, truth in zip(axes, ("contact", "near_miss")):
        for method in palette:
            pts = [x for x in ag if x["truth_polarity"] == truth and x["selector"] == method]
            pts.sort(key=lambda x: int(x["budget"]))
            ax.plot([int(x["budget"]) for x in pts], [100*x["correct_certificate"] for x in pts],
                    marker="o", label=method, color=palette[method])
        ax.set_title(truth.replace("_", " ").title())
        ax.set_xscale("log", base=2)
        ax.set_xticks([2, 4, 8, 16, 32], labels=["2", "4", "8", "16", "32"])
        ax.set_xlabel("Observed frames (count)")
        ax.grid(axis="y", alpha=.25)
    axes[0].set_ylabel("Correct certificate rate (%)")
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, fontsize=8, frameon=False, loc="lower center",
               bbox_to_anchor=(.56, .015), ncol=2)
    fig.suptitle("Equal-budget observation selection on complete-window fixtures")
    fig.text(.01, .01, "Source: deterministic analytic development fixtures; five random seeds per setting.", fontsize=8)
    fig.tight_layout(rect=(0, .16, 1, .93))
    fig.savefig(plot_dir / "selector_correct_certification.png", dpi=160)
    plt.close(fig)

    # Save a self-contained JSON summary for the report and canvas.
    (OUT / "summary.json").write_text(json.dumps({"density": summary, "selector": ag}, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    cfg, config_hash = load_config()
    # Fail closed if the frozen configuration has been edited since the manifest.
    frozen_path = OUT / "frozen_config_sha256.txt"
    if frozen_path.exists():
        expected = frozen_path.read_text(encoding="utf-8").strip()
        if expected != config_hash:
            raise SystemExit("Frozen config hash mismatch; refusing to run the sweep")
    else:
        raise SystemExit("No frozen config digest found; freeze config before running the sweep")
    OUT.mkdir(parents=True, exist_ok=True)
    density = run_density(cfg)
    selectors = run_selectors(cfg)
    density_summary = aggregate(density, ["truth_polarity", "coverage", "budget"],
                                ["correct_certificate", "false_certificate", "physically_ambiguous", "unresolved", "runtime_ms"])
    for row in density_summary:
        subset = [r for r in density if r["truth_polarity"] == row["truth_polarity"]
                  and r["coverage"] == row["coverage"] and int(r["budget"]) <= int(row["budget"])]
        by_scenario: dict[str, list[dict]] = {}
        for item in subset:
            by_scenario.setdefault(item["scenario"], []).append(item)
        first_counts = []
        for items in by_scenario.values():
            hits = [int(item["budget"]) for item in items if item["correct_certificate"]]
            if hits:
                first_counts.append(min(hits))
        row["median_observations_to_correct_certificate"] = (
            statistics.median(first_counts) if first_counts else None)
        row["scenarios_certified_by_budget"] = len(first_counts)
        row["median_runtime_ms"] = statistics.median(
            float(r["runtime_ms"]) for r in density
            if r["truth_polarity"] == row["truth_polarity"]
            and r["coverage"] == row["coverage"] and int(r["budget"]) == int(row["budget"]))
    selector_summary = aggregate(selectors, ["selector", "truth_polarity", "budget"],
                                  ["correct_certificate", "decisive_certificate", "physically_ambiguous", "unresolved", "runtime_ms"])
    write_csv(OUT / "density_results.csv", density)
    write_csv(OUT / "density_summary.csv", density_summary)
    write_csv(OUT / "selector_results.csv", selectors)
    write_csv(OUT / "selector_summary.csv", selector_summary)
    make_plots(density, selectors, density_summary)
    run_info = {
        "study_id": cfg["study_id"], "config_sha256": config_hash,
        "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "density_rows": len(density), "selector_rows": len(selectors),
        "fixture_trajectory_access": "verifier/selectors never receive it; scoring only",
        "mock": False, "empirical_vlm_outputs": False,
        "python": __import__("sys").version,
    }
    (OUT / "run_manifest.json").write_text(json.dumps(run_info, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(run_info, indent=2))
    print("DENSITY SUMMARY")
    for row in density_summary:
        print(json.dumps(row))
    print("SELECTOR SUMMARY")
    for row in selector_summary:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
