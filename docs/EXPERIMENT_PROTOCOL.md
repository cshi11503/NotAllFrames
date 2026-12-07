# Pilot Experiment Protocol (Draft)

Not frozen. Freeze prompt, model/version, labels and thresholds before final evaluation.

## Unit and labels

- A pair is two videos with matched setup/outcome and distinct histories.
- Answers: `yes`, `no`, `insufficient_evidence`. Invalid output is recorded separately.
- Answerability is specific to question and visible input. A negative event-existence answer requires coverage of the relevant interval.
- Pair-level ambiguity: blinded reviewers judge each history's E0 and E1 observations insufficient to distinguish the opposing answers. Similar appearance or matched final poses alone are not enough.
- E1 is a controlled, human-curated exclusion condition, not a natural sampling baseline. Any natural sampling question requires a separate preregistered condition and is out of this four-condition pilot.

## Conditions

1. **E0:** exactly the final decoded frame, evaluated in a fresh independent context.
2. **E1:** `k` chronological observations outside the decisive interval, evaluated independently; two reviewers must find the paired histories insufficient and shortcut-free.
3. **E2:** `k` chronological observations containing the decisive visual event plus enough context, independently evaluated in a fresh context. Match E1 frame count and preprocessing. The optional sequential trial then presents E1 followed by E2 in one session; E2 alone is not substituted for this cumulative recovery input.
4. **E3-source:** untouched complete video, human validation only.
5. **E3-model:** 8/16/32/64-frame derived representations, uniform and evidence-preserving, each independently evaluated only after two-reviewer sufficiency and shortcut approval. Evidence-preserving is an oracle diagnostic.

Independent-condition evaluation and sequential answer-revision evaluation are distinct estimands. The independent mode measures response to each observation set in a fresh context. The sequential mode measures change from E1 to E1+E2 in a single context, with no isolated-E2 inference counted as a revision. Preserve source frame IDs/timestamps. E2 frames are human-selected, so this is an oracle recovery diagnostic, not a deployable selector. Requested observations are logged but not acted on in this pilot; active acquisition remains a later optional extension. E0 and E1 must pass blinded pair-level ambiguity review independently.

## Annotation and inference controls

The researcher prepares ground-truth annotations but does not count as a blinded reviewer. Two external reviewers independently assess E0/E1 ambiguity, E2/E3-source sufficiency, and each E3-model candidate using `BLINDED_REVIEWER_GUIDE.md`. Any disagreement blocks that condition; the researcher's adjudication cannot replace either independent rating.

Use one frozen model/version, prompt, preprocessing and deterministic decoding where available. E1 is turn 1; after logging its complete response, add E2 evidence in turn 2 of the same session and ask for a revised answer. Do not send ground truth, evidence intervals, or condition labels in model-visible text. Cache by content hash, ordered frame IDs, question, prompt, model/version and decoding config. Save raw outputs, retries, latency and available cost. Keep pair members together in splits; do not tune on evaluation examples.

Initial and recovery prompts are stored in `configs/pilot.yaml`. Freeze exact wording before inference; use the same output schema on both turns.

## Metrics

For independent conditions report sufficient-evidence accuracy, insufficient-evidence abstention rate, unsupported yes/no rate, unnecessary abstention rate, paired-history consistency, and evidence-recovery accuracy. Report denominators and pair-macro-averaged rates; pairs, not frames, are the primary independent units. For the optional sequential extension report (i) correct revision among changed answers, (ii) false revision among changed answers, (iii) abstention-to-answer plus correct/false subrates, and (iv) error persistence among wrong E1 answers. A lucky guess under insufficient evidence is not grounded success. Do not combine sequential transitions with independent condition scores.

Show individual pair outcomes and uncertainty; do not treat frames/questions within a pair as independent. Pair-level intervals are exploratory. Avoid significance tests as the primary result. The proposed pilot has two MVP Perception Test human-object pairs, pending approval, legal clip access, and two-reviewer scientific validation. Independent-condition evaluation is core; sequential answer revision remains optional until the core pilot succeeds and is separately approved. No model inference is authorized at this stage.

## Gates

G1 validate distinct histories and final states. G2 require predeclared E3 capability. G3 require two blinded reviewers to confirm E0/E1 insufficiency and no unresolved shortcuts. G4 compare E1 abstention and E1→E2 evidence-conditioned answer revision. Set numeric thresholds on development data; log deviations.
