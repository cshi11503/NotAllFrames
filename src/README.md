# Offline pilot pipeline

This pipeline prepares manifests and files only. It does not load model weights, use a GPU, call a hosted model, or perform inference.

1. Record only L01 and C01 (four videos) after approving `docs/RECORDING_PROTOCOL.md` and `docs/INITIAL_RECORDING_INSTRUCTIONS.md`.
2. Complete `data/templates/evidence_annotations.csv`. Include source hashes, decisive frame intervals, equal-length E1/E2 frame-index lists, and the two external reviewers' blinded ratings. The researcher cannot count as either reviewer.
3. Generate E0/E1/E2 frame rows: `python src/prepare_conditions.py --annotations data/annotations/evidence_annotations.csv --output data/manifests/condition_frames.csv`. E3-source stays as the untouched original and is not expanded into model frames.
4. Generate E3-model candidate frame-index rows: `python src/prepare_e3_candidates.py --annotations data/annotations/evidence_annotations.csv --output data/manifests/e3m_candidates.csv`. This includes 8/16/32/64 uniform and evidence-preserving candidates; all remain ineligible until two-reviewer approval.
5. Render approved E0/E1/E2/E3-model manifest rows: `python src/render_conditions.py --manifest data/manifests/eligible_condition_frames.csv --output-dir data/derived_frames --index data/manifests/rendered_frame_index.csv`. Rendering is local CPU preprocessing only.
6. Export stripped requests: `python src/make_model_inputs.py --conditions data/manifests/eligible_condition_frames.csv --rendered-index data/manifests/rendered_frame_index.csv --independent-requests data/manifests/independent_requests.jsonl --revision-requests data/manifests/revision_requests.jsonl --private-join data/manifests/private_eval_join.csv`. Keep the private join separate. Independent requests each use fresh contexts; E1/E2 revision turns share a context. E3-source is never an inference request.
7. Apply `src/evaluate.py --mode independent` to independent predictions. The optional `--mode revision` accepts sequential predictions only and reports revision transitions separately.
8. Run offline checks from project root: `python3 -m unittest discover -s tests -v`.

Do not record the remaining eight pairs until both initial pairs pass `docs/PILOT_GATES.md`. Passing data gates does not authorize inference; explicit model-execution approval remains required.
