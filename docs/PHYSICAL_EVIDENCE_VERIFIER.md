# Offline Physical Contact Verifier — Exploratory Prototype

**Research track:** *Beyond Abstention — Physically Grounded Evidence Acquisition for Reliable Video Reasoning*. **Scope:** circle contact in a shared 2D plane. This is a conservative utility for later certificate-guided acquisition experiments, not an established algorithm and not part of the frozen course-project evaluation.

## Input and output

Run with a JSON input containing only `observations`, `opportunity_window`, `radius_a`, `radius_b`, `relative_speed_bound`, and optional `witnesses`. Each observation contains timestamp, 2D centers for both objects, and a bounded positional error radius for each center. The caller supplies the event opportunity from the public/task proposition or another preregistered source, never from a private simulator label/window.

```bash
python3 -m src.physical_evidence_verifier --input /path/to/public_contact_observations.json
```

The JSON adapter rejects extra top-level or witness fields, including labels and ground-truth fields. Direct Python entry point: `verify_contact_event(...)` in `src/physical_evidence_verifier.py`.

## Certificates

Let `r = radius_a + radius_b`, `z_i = observed_center_a - observed_center_b`, and `e_i = error_a + error_b`. The true relative center is within `e_i` of `z_i`.

Certificate decisions use exact rational comparisons over the supplied binary64 inputs, interpreting each input float as its exact represented rational value. The implementation compares squared distances against squared nonnegative thresholds, avoiding a rounded square root in the yes/no decision. `minimum_squared_clearance_margin_exact` reports the minimum exact squared comparison margin as a rational string. Human-readable surface-clearance values remain floating-point diagnostics only and do not decide a certificate. This is exact relative to the supplied numeric inputs; it does not validate whether their measurement-error or speed bounds are physically true.

- **Certified Positive:** for an observed time inside the opportunity window, `||z_i|| + e_i <= r`. Even the greatest separation allowed by the supplied error bounds implies contact at that observed instant. Because event existence is existential, this can be certified without full-window coverage; the result reports that coverage separately.
- **Certified Negative:** observations bracket the complete opportunity window. For every sample interval `[t_i,t_{i+1}]` intersecting it, let `g_i = ||z_i|| - e_i - r`; let `δ_i` be the largest distance, over the clipped interval, to the nearer of its two sample times. Under relative speed bound `V`, a conservative lower bound is `min(g_i,g_{i+1}) - V δ_i`. A negative certificate is returned only if this quantity is strictly positive for every interval. Any possible hidden between-frame contact prevents certification.
- **Physically Ambiguous:** returned only when the caller supplies both a valid contact and a valid non-contact piecewise-linear relative-path witness. Each witness must cover the entire window, respect `V`, match every in-window relative observation within combined error, and have the corresponding continuous path clearance/contact. This is ambiguity relative to the supplied witness family and assumptions.
- **Unresolved:** the default when none of the above is certified. Failure to prove contact or non-contact is not treated as ambiguity.

## Assumptions and limits

Radii are exact; positional errors are valid isotropic bounds; relative center speed is bounded at every time; time and coordinate units are consistent; observations and the opportunity window are independently supplied. The positive test only recognizes robust observed contact. The negative bound can be very conservative at sparse samples or high speed. Witnesses use piecewise-linear relative motion and do not validate forces, acceleration, object rotation, occlusion, perspective, or camera calibration. A contact/no-contact witness pair establishes existence only within that restricted witness representation. The prototype must not consume the private simulator trace, simulator answer key, or private event interval.

## Future certificate-guided acquisition integration

Keep the frozen E0–E3 pilot unchanged. In a separately preregistered extension, provide the verifier a public proposition window, visible-object geometry, current observed positions/timestamps, calibrated error bounds, and an independently justified speed bound. Log the certificate, proof margin, inputs, and source-frame identifiers. If unresolved, a future selector could request an additional observation near the time subinterval with the weakest clearance lower bound; acquire that frame without exposing simulator state, rerun the verifier, and record whether the certificate changes. Do not request or score frames using hidden simulator trajectories or labels. Validate every requested observation and certificate against blinded reviewers before any model-facing experiment. This is an integration plan only; no active selector or DEAR algorithm is implemented.
