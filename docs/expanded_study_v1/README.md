# Seeing Enough — Expanded Contact Study v1

This is a separately versioned, pre-inference study package. It does not replace the one-pair legacy pilot or its post-H200 report.

## Frozen scope

- 1 unchanged legacy contact/near-miss pair with 8 already completed effective responses.
- 19 newly generated contact/near-miss pairs, each with E0–E3 for both histories (152 new requests).
- Total target: 20 pairs and 160 effective primary requests, counting the eight existing legacy responses. The original eight are reused and must not be rerun.
- No expanded model inference has been run. The new dataset is a candidate evaluation set pending resource review and separate execution approval.
- Automated validation does not establish human answerability or exclude every possible visual shortcut. Original legacy human-review NO-PASS and two unresolved Stage 1 shortcut flags remain on record.

## Reproduction

From the project root:

```bash
python3 scripts/expanded_contact_dataset.py
python3 scripts/build_expanded_paper_assets.py
python3 -m unittest discover -s tests -p 'test_parameterized_synthetic_generator.py'
cd docs/expanded_study_v1 && tectonic seeing_enough_expanded_v1.tex
```

The generator refuses to overwrite prior files and will resume only when the frozen design hash matches. It never runs model inference. The design is in `configs/expanded_contact_study_v1.json`; raw rendered pairs and private keys are under `data/synthetic_physics/expanded_contact_study_v1/`.

The public model request manifest strips pair IDs, history IDs, answers, condition labels, and event windows. The corresponding private analysis key must never be included in model inputs.

The expanded paper is an interim draft. Its abstract and expanded-results sections must be finalized only after the authorized primary experiment. Do not present the current one-pair pilot as the result of the 20-pair study.

## Figures

The interim paper contains Figures 1–4 for actual rendered histories, sampling, and frozen factor coverage, and Figures 5–7 for legacy-pilot outcomes. The requested difficulty-stratified performance figure and expanded representative cases are intentionally absent until inference completes. The asset source file `fig8_legacy_failure_contact_E3.*` names the intended slot from the later full paper outline; it appears as Figure 7 in this interim draft because the difficulty figure has no valid expanded results yet.
