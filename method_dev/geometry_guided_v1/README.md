# Geometry-Guided Evidence Selection and Verification — v1

Isolated offline method-development package. It does not edit the frozen VLM
experiment, dataset, reviewer records, prompts, or prior analysis.

## Scope and leakage boundary

The deployable functions in `geometry_guided.py` accept RGB arrays, frame rate,
and RGB-derived tracks only. They do not accept labels, simulator trajectories,
event intervals, E2 indices, private keys, or model responses. The evaluator
joins hidden simulator metadata only after all non-oracle selected indices have
been produced. The oracle row reuses the already frozen E2 index list and is
explicitly privileged.

The data are 19 frozen new pairs (38 histories), 180 frames/history, 1280×720,
30 fps. P001–P004 were the pre-existing development stage; P005–P019 are the
pre-existing expansion stage. All 19 already had prior model responses and
researcher inspection, so the latter are not blind to prior outputs. No method
parameter was selected by optimizing VLM responses. The experiment is a
post-hoc offline development comparison, not independent generalization.

## Methods frozen before this offline comparison

- Uniform: 16 rounded linspace indices from 0 through 179.
- Seeded random: 16 without replacement, sorted chronologically; seed is a
  SHA-256-derived integer from 32×18 area-averaged RGB thumbnails of all frames.
- Motion: top mean absolute grayscale frame-difference scores, one-frame NMS.
- Minimum distance: 16 smallest RGB-estimated surface distances (no diversity
  constraint; intentionally exposes plateau redundancy).
- Geometry-guided: 6 proximity samples with 3-frame NMS, 4 largest closing-rate
  observations with 2-frame NMS, 4 largest opening-rate observations with
  2-frame NMS, and two fixed broad-context observations at 20% and 80% of the
  clip. Collisions are filled by alternating proximity and absolute-rate ranks.
  Exactly 16 unique indices are returned in chronological order.
- Oracle event-aware: frozen E2 indices, used as a privileged reference only.

The 8 px geometry-only rule is a tolerance-based proximity classifier, not an
exact contact certificate. The preserved support audit ran the existing
conservative verifier with a fixed 300 px/s relative-speed bound and produced
zero certificates; that bound was exceeded in all 38 histories. It is excluded
from effective method contributions and retained as a failed exploratory
component/limitation. The bound was not modified after that check.

The offline reanalysis found that geometry-guided sampling does not improve
paired discriminative evidence coverage over the simple 8 px classifier on the
previously exposed P005–P019 slice. It is a contact coverage / temporal diversity
trade-off only. The proposed next diagnostic tests Visual-only, Geometry-only,
and Geometry-augmented reasoning on four explicitly exposed pairs. See
[`GEOMETRY_AUGMENTED_PILOT.md`](GEOMETRY_AUGMENTED_PILOT.md); inference remains
unrun pending explicit approval.

## Reproduce

From the repository root, using the existing environment/dependencies:

```bash
python3 -m unittest discover -s method_dev/geometry_guided_v1/tests -v
python3 method_dev/geometry_guided_v1/run_offline_evaluation.py
```

Outputs are written below `outputs/method_development/geometry_guided_v1/`.
No model calls or GPU operations occur. The local demo is
`outputs/method_development/geometry_guided_v1/demo/index.html`.

## Limitations

This tracker uses color and disk-shape priors tailored to this synthetic
renderer. It does not establish tracking on real videos. The geometry audit is
conditional on pixel uncertainty, disk geometry, clip-wide event scope, and a
relative-speed bound. Sparse 16-frame samples will generally not certify a
negative event over the entire 6 s clip. No VLM response is edited or corrected
by the audit; selection quality and VLM accuracy remain separate.
