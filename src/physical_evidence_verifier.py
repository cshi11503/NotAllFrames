"""Conservative offline contact-event certificates under explicit assumptions.

This is an exploratory utility, not a learned verifier or novel algorithm. It
consumes only caller-supplied observations, geometry, uncertainty/speed bounds,
an independently specified opportunity window, and optional explicit witnesses.
It never reads simulator traces, private labels, or hidden intervals.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from typing import Iterable, Sequence

Point = tuple[float, float]


class Certificate(str, Enum):
    CERTIFIED_POSITIVE = "certified_positive"
    CERTIFIED_NEGATIVE = "certified_negative"
    PHYSICALLY_AMBIGUOUS = "physically_ambiguous"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True)
class Observation:
    timestamp: float
    object_a: Point
    object_b: Point
    error_a: float = 0.0
    error_b: float = 0.0


@dataclass(frozen=True)
class Witness:
    """Candidate relative path, piecewise linear between supplied knots."""
    knots: tuple[tuple[float, Point], ...]


@dataclass(frozen=True)
class WitnessPair:
    contact: Witness
    non_contact: Witness


@dataclass(frozen=True)
class VerificationResult:
    certificate: Certificate
    reason: str
    assumptions: tuple[str, ...]
    diagnostics: dict[str, float | int | bool | str]


BASE_ASSUMPTIONS = (
    "Objects are circles in a shared 2D Euclidean coordinate system.",
    "Radii are exact; each observed center lies within its supplied isotropic error radius.",
    "Relative center speed is bounded by the caller-supplied constant throughout the opportunity window.",
    "The opportunity window is supplied independently from the question/task definition, not read from hidden labels or simulator metadata.",
    "A positive certificate means contact is guaranteed at an observed instant; it does not infer unseen contact from appearance.",
    "A negative certificate uses a Lipschitz distance bound over every time in the complete opportunity window.",
    "Certificate comparisons use exact rational arithmetic over supplied binary64 values, treated as exact inputs.",
)


def _q(value: float) -> Fraction:
    """Return the exact rational represented by a caller-supplied float."""
    return Fraction.from_float(float(value))


def _relative_squared(obs: Observation) -> Fraction:
    dx = _q(obs.object_a[0]) - _q(obs.object_b[0])
    dy = _q(obs.object_a[1]) - _q(obs.object_b[1])
    return dx * dx + dy * dy


def _max_nearest_sample_gap_exact(left: float, right: float,
                                  clip_left: float, clip_right: float) -> Fraction:
    l, r, cl, cr = map(_q, (left, right, clip_left, clip_right))
    midpoint = (l + r) / 2
    points = [cl, cr]
    if cl <= midpoint <= cr:
        points.append(midpoint)
    return max(min(t - l, r - t) for t in points)


def _validate_inputs(observations: Sequence[Observation], window: tuple[float, float],
                     radius_sum: float, relative_speed_bound: float) -> str | None:
    if len(window) != 2 or not all(math.isfinite(float(x)) for x in window) or window[0] >= window[1]:
        return "opportunity window must be finite and have positive duration"
    if not math.isfinite(radius_sum) or radius_sum < 0:
        return "sum of radii must be finite and nonnegative"
    if not math.isfinite(relative_speed_bound) or relative_speed_bound < 0:
        return "relative-speed bound must be finite and nonnegative"
    if len(observations) < 1:
        return "at least one observation is required"
    last = -math.inf
    for obs in observations:
        if len(obs.object_a) != 2 or len(obs.object_b) != 2:
            return "each observed position must be a 2D point"
        vals = (obs.timestamp, *obs.object_a, *obs.object_b, obs.error_a, obs.error_b)
        if not all(math.isfinite(float(x)) for x in vals):
            return "observation fields must be finite"
        if obs.timestamp <= last:
            return "observation timestamps must be strictly increasing"
        if obs.error_a < 0 or obs.error_b < 0:
            return "observation error radii must be nonnegative"
        last = obs.timestamp
    return None


def _witness_status(witness: Witness, observations: Sequence[Observation], window: tuple[float, float],
                    radius_a: float, radius_b: float, speed_bound: float,
                    tolerance: float = 1e-9) -> tuple[bool, bool, str]:
    knots = witness.knots
    if len(knots) < 2 or any(not math.isfinite(t) for t, _ in knots):
        return False, False, "witness needs at least two finite-time knots"
    if any(not all(math.isfinite(v) for v in p) for _, p in knots):
        return False, False, "witness positions must be finite"
    if any(len(p) != 2 for _, p in knots):
        return False, False, "witness relative positions must be 2D points"
    if any(b[0] <= a[0] for a, b in zip(knots, knots[1:])):
        return False, False, "witness knot times must strictly increase"
    if knots[0][0] > window[0] or knots[-1][0] < window[1]:
        return False, False, "witness does not cover the complete opportunity window"
    exact_radius = _q(radius_a) + _q(radius_b)
    exact_knots = [(_q(t), (_q(p[0]), _q(p[1]))) for t, p in knots]
    exact_speed = _q(speed_bound)
    for (ta, pa), (tb, pb) in zip(exact_knots, exact_knots[1:]):
        dx, dy = pb[0] - pa[0], pb[1] - pa[1]
        if dx * dx + dy * dy > (exact_speed * (tb - ta)) ** 2:
            return False, False, "witness violates the relative-speed bound"
    for obs in observations:
        if window[0] - tolerance <= obs.timestamp <= window[1] + tolerance:
            t = _q(obs.timestamp)
            predicted = None
            for (ta, pa), (tb, pb) in zip(exact_knots, exact_knots[1:]):
                if ta <= t <= tb:
                    f = (t - ta) / (tb - ta)
                    predicted = (pa[0] + f * (pb[0] - pa[0]), pa[1] + f * (pb[1] - pa[1]))
                    break
            if predicted is None:
                return False, False, "witness does not interpolate an observed time"
            rel = (_q(obs.object_a[0]) - _q(obs.object_b[0]),
                   _q(obs.object_a[1]) - _q(obs.object_b[1]))
            error = _q(obs.error_a) + _q(obs.error_b)
            if (predicted[0] - rel[0]) ** 2 + (predicted[1] - rel[1]) ** 2 > error ** 2:
                return False, False, "witness is inconsistent with an observed relative position"
    minima = []
    win_left, win_right = map(_q, window)
    for (ta, pa), (tb, pb) in zip(exact_knots, exact_knots[1:]):
        a, b = max(ta, win_left), min(tb, win_right)
        if a <= b:
            def interp(t):
                f = (t - ta) / (tb - ta)
                return (pa[0] + f * (pb[0] - pa[0]), pa[1] + f * (pb[1] - pa[1]))
            p0, p1 = interp(a), interp(b)
            vx, vy = p1[0] - p0[0], p1[1] - p0[1]
            denom = vx * vx + vy * vy
            if denom == 0:
                min_sq = p0[0] * p0[0] + p0[1] * p0[1]
            else:
                f = -(p0[0] * vx + p0[1] * vy) / denom
                f = max(Fraction(0), min(Fraction(1), f))
                x, y = p0[0] + f * vx, p0[1] + f * vy
                min_sq = x * x + y * y
            minima.append(min_sq)
    if not minima:
        return False, False, "witness contains no segment in the opportunity window"
    minimum_sq = min(minima)
    minimum = math.sqrt(float(minimum_sq))
    return True, minimum_sq <= exact_radius ** 2, f"piecewise-linear witness minimum separation≈{minimum:.9g}"


def verify_contact_event(
    observations: Iterable[Observation],
    opportunity_window: tuple[float, float],
    radius_a: float,
    radius_b: float,
    relative_speed_bound: float,
    witnesses: WitnessPair | None = None,
) -> VerificationResult:
    """Return a conservative contact status or unresolved.

    Positive: one sampled observation guarantees overlap/contact after uncertainty.
    Negative: every interval intersecting the complete window has strictly positive
      lower-bounded surface separation. For interval i, use the lower endpoint
      clearance min(g_i,g_{i+1}) minus V times the maximum time to the nearer sample.
    Ambiguous: only when caller supplies both valid opposing piecewise-linear paths,
      consistent with all in-window observations and the speed bound.
    Otherwise: unresolved. Lack of a certificate alone never means ambiguous.
    """
    obs = tuple(observations)
    if (not math.isfinite(radius_a) or not math.isfinite(radius_b)
            or radius_a < 0 or radius_b < 0):
        return VerificationResult(Certificate.UNRESOLVED, "each circle radius must be finite and nonnegative",
                                  BASE_ASSUMPTIONS, {"coverage_complete": False})
    radius_sum = radius_a + radius_b
    problem = _validate_inputs(obs, opportunity_window, radius_sum, relative_speed_bound)
    if problem:
        return VerificationResult(Certificate.UNRESOLVED, problem, BASE_ASSUMPTIONS, {"coverage_complete": False})

    # Guaranteed contact: even the greatest separation allowed by measurement error
    # is within the exact circle-contact radius.
    exact_radius = _q(radius_a) + _q(radius_b)
    positive_observations = [
        o for o in obs
        if opportunity_window[0] <= o.timestamp <= opportunity_window[1]
        and exact_radius >= _q(o.error_a) + _q(o.error_b)
        and _relative_squared(o) <= (exact_radius - _q(o.error_a) - _q(o.error_b)) ** 2
    ]
    positive_margin = max((radius_sum - math.hypot(o.object_a[0] - o.object_b[0],
                                                   o.object_a[1] - o.object_b[1])
                           - o.error_a - o.error_b for o in positive_observations), default=-math.inf)
    observations_bracket_window = (obs[0].timestamp <= opportunity_window[0]
                                   and obs[-1].timestamp >= opportunity_window[1])
    if positive_observations:
        return VerificationResult(Certificate.CERTIFIED_POSITIVE,
                                  "At least one in-window observed configuration guarantees contact after positional uncertainty.",
                                  BASE_ASSUMPTIONS,
                                  {"coverage_complete": observations_bracket_window,
                                   "positive_contact_margin": positive_margin})

    # Conservative complete-window negative: each clipped interval is covered by
    # its bracketing observations and the relative-distance function is V-Lipschitz.
    min_clearance_lower_bound = math.inf
    minimum_squared_margin: Fraction | None = None
    interval_count = 0
    every_endpoint_certified = True
    if observations_bracket_window:
        for left, right in zip(obs, obs[1:]):
            clip_left = max(left.timestamp, opportunity_window[0])
            clip_right = min(right.timestamp, opportunity_window[1])
            if clip_left > clip_right:
                continue
            temporal_gap = _max_nearest_sample_gap_exact(left.timestamp, right.timestamp, clip_left, clip_right)
            speed_allowance = _q(relative_speed_bound) * temporal_gap
            for endpoint in (left, right):
                threshold = _q(endpoint.error_a) + _q(endpoint.error_b) + exact_radius + speed_allowance
                distance_squared = _relative_squared(endpoint)
                squared_margin = distance_squared - threshold * threshold
                if minimum_squared_margin is None or squared_margin < minimum_squared_margin:
                    minimum_squared_margin = squared_margin
                endpoint_certified = squared_margin > 0
                every_endpoint_certified = every_endpoint_certified and endpoint_certified
                # Human-readable diagnostic only; the decision above is exact.
                diagnostic_margin = math.sqrt(float(distance_squared)) - float(threshold)
                min_clearance_lower_bound = min(min_clearance_lower_bound, diagnostic_margin)
            interval_count += 1
    if interval_count and every_endpoint_certified:
        return VerificationResult(Certificate.CERTIFIED_NEGATIVE,
                                  "A positive lower bound on surface separation holds across every interval in the complete opportunity window.",
                                  BASE_ASSUMPTIONS,
                                  {"coverage_complete": True, "certified_interval_count": interval_count,
                                   "minimum_surface_clearance_lower_bound": min_clearance_lower_bound,
                                   "minimum_squared_clearance_margin_exact": str(minimum_squared_margin)})

    if witnesses is not None:
        yes_ok, yes_contact, yes_reason = _witness_status(witnesses.contact, obs, opportunity_window,
                                                          radius_a, radius_b, relative_speed_bound)
        no_ok, no_contact, no_reason = _witness_status(witnesses.non_contact, obs, opportunity_window,
                                                       radius_a, radius_b, relative_speed_bound)
        if yes_ok and yes_contact and no_ok and not no_contact:
            return VerificationResult(Certificate.PHYSICALLY_AMBIGUOUS,
                                      "Two valid opposing piecewise-linear history witnesses fit the observations and assumptions.",
                                      BASE_ASSUMPTIONS + ("Ambiguity is certified only relative to the supplied witness paths and piecewise-linear witness assumption.",),
                                      {"coverage_complete": True, "contact_witness_valid": True,
                                       "non_contact_witness_valid": True, "contact_witness": yes_reason,
                                       "non_contact_witness": no_reason})
        witness_note = f"Witness pair rejected: contact[{yes_reason}]; non-contact[{no_reason}]"
    else:
        witness_note = "No valid opposing-history witnesses were supplied; failed certification is not evidence of ambiguity."
    return VerificationResult(Certificate.UNRESOLVED,
                              "Neither a conservative contact/non-contact certificate nor a valid opposing-witness pair was established. " + witness_note,
                              BASE_ASSUMPTIONS,
                              {"coverage_complete": observations_bracket_window,
                               "minimum_surface_clearance_lower_bound": min_clearance_lower_bound,
                               "minimum_squared_clearance_margin_exact": (
                                   str(minimum_squared_margin) if minimum_squared_margin is not None else "not_computed"),
                               "opposing_witnesses_valid": False})


def verify_payload(payload: dict) -> VerificationResult:
    """Strict JSON adapter. Extra fields (e.g. labels/hidden intervals) are rejected."""
    allowed = {"observations", "opportunity_window", "radius_a", "radius_b", "relative_speed_bound", "witnesses"}
    if not isinstance(payload, dict) or set(payload) - allowed:
        raise ValueError("Input JSON contains unsupported fields; only observations, public opportunity_window, geometry, speed bound, and optional witnesses are allowed")
    required = allowed - {"witnesses"}
    if required - set(payload):
        raise ValueError(f"Input JSON is missing required fields: {sorted(required - set(payload))}")
    observations = []
    for row in payload["observations"]:
        if set(row) != {"timestamp", "object_a", "object_b", "error_a", "error_b"}:
            raise ValueError("Each observation must contain exactly timestamp, object_a, object_b, error_a, error_b")
        observations.append(Observation(float(row["timestamp"]), tuple(row["object_a"]), tuple(row["object_b"]),
                                        float(row["error_a"]), float(row["error_b"])))
    witness_pair = None
    if payload.get("witnesses") is not None:
        witness_raw = payload["witnesses"]
        if not isinstance(witness_raw, dict) or set(witness_raw) != {"contact", "non_contact"}:
            raise ValueError("witnesses must contain exactly contact and non_contact paths")
        def parse_witness(rows: list[dict]) -> Witness:
            knots = []
            for row in rows:
                if set(row) != {"timestamp", "relative_position"}:
                    raise ValueError("Each witness knot must contain exactly timestamp and relative_position")
                knots.append((float(row["timestamp"]), tuple(row["relative_position"])))
            return Witness(tuple(knots))
        witness_pair = WitnessPair(parse_witness(witness_raw["contact"]), parse_witness(witness_raw["non_contact"]))
    return verify_contact_event(observations, tuple(payload["opportunity_window"]),
                                float(payload["radius_a"]), float(payload["radius_b"]),
                                float(payload["relative_speed_bound"]), witness_pair)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="JSON file with public observations and explicit assumptions")
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    result = verify_payload(payload)
    print(json.dumps({"certificate": result.certificate.value, "reason": result.reason,
                      "assumptions": result.assumptions, "diagnostics": result.diagnostics}, indent=2))


if __name__ == "__main__":
    main()
