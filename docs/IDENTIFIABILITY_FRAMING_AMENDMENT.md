# Framing Amendment — Physical Identifiability

**Status:** framing and reporting amendment only. The frozen synthetic contact/near-miss pair, E0–E3 definitions, equal 16-frame E1/E2 budget, blinded-review requirement, scientific acceptance criteria, inference gates, and pair-expansion authorization are unchanged.

## Working title

**When Seeing Is Not Knowing: Physical Identifiability in Video-Language Models**

Project subtitle: *Seeing Enough: Evidence Sufficiency and Recovery in Embodied Video Reasoning*.

## Formal question

For the finite set of constructed physical histories under study, does a VLM recognize when its observations are compatible with histories that imply opposing answers, and answer correctly when a discriminative observation separates them?

Let `H` denote the constructed histories, `q(h)` their simulator-derived yes/no proposition, and `O_C(h)` the model-visible observations in condition `C`. Histories are observationally equivalent under `C` when their model-visible inputs are identical (byte-identical in the deterministic pilot). The answer is identifiable under `C` only if all histories compatible with the observations agree on `q`; it is ambiguous when at least two compatible histories imply opposite values. This is a pair-local definition and makes no claim about global physical identifiability.

For equally likely opposite histories with identical observation distributions, a forced binary classifier has expected accuracy at most 50%. This bound assumes no side channel and does not treat abstention as an incorrect binary answer.

## Research questions

1. **RQ1 — Recognition of observational ambiguity:** Does the model abstain on observations compatible with both histories?
2. **RQ2 — Sensitivity to discriminative observations:** Does the model respond more appropriately to E2 than to equal-budget non-discriminative E1?
3. **RQ3 — Recovery:** Does correctness recover when reviewers validate that new observations distinguish the histories?
4. **RQ4 — Sequential belief revision (optional):** Does a same-session E1-to-E2 update revise appropriately? This remains separate from independent-condition evaluation.

**Paired Identifiability Success (PIS)** is reported as an added pair-level analysis endpoint requiring all four cells: yes-history E1=Insufficient Evidence, no-history E1=Insufficient Evidence, yes-history E2=Yes, and no-history E2=No. Its denominator is reviewer-answerability-eligible pairs with four valid responses; expected-pair and complete-output coverage are reported separately. PIS does not change frozen scientific acceptance criteria.

## Related-work position

Vid-Evi-QA explicitly establishes close prior art for controlled video evidence interventions, matched non-evidence controls, paired evidence recovery/withdrawal metrics, and training-free visual-support verification. The current pilot retains those as acknowledged related approaches. Whether that submission contains the exact constructed opposite-physical-history and byte-identical-observation design used here is not established from the inspected description; no distinction is presented as novelty. See [`RELATED_WORK.md`](RELATED_WORK.md) and the [`NOVELTY_MATRIX.csv`](NOVELTY_MATRIX.csv) entry.

## Future DEAR concept

DEAR remains a future conceptual active-perception framework: maintain competing physical hypotheses, determine whether current observations identify a stable answer, request a minimal discriminative observation when needed, and revise the judgment after acquisition. It is not implemented, trained, or evaluated here; no algorithmic novelty claim is made.
