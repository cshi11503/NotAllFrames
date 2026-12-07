# Seeing Enough: New Researcher Handoff

**Audience:** A teammate, instructor, or researcher encountering the project for the first time  
**Course project:** *Not All Frames Matter: Physical Evidence Sufficiency in Embodied Video Reasoning*  
**Study type:** Small exploratory evaluation using synthetic physical interactions

## 1. What is this project about?

We ask whether a vision-language model (VLM) recognizes when its video observations do not contain enough evidence to answer a physical-event question, and whether it answers correctly once discriminative evidence is shown.

The key distinction is: **more frames do not necessarily mean better evidence.** The project studies one simple event: whether a red disk touches a blue obstacle while passing it. The research scope is frozen; this study does not add other event types or models.

## 2. What is a physical-history pair?

A **history pair** contains two synthetic videos with the same question and opposite physical outcomes:

- **Contact / Yes:** the red disk touches the blue obstacle during its pass.
- **Near-miss / No:** the disk passes nearby without touching it.

Each pair is generated deterministically. The videos are matched in background, camera, object appearance, and initial/final states. The 19 new pairs contain 38 histories. Model inputs do not include answer labels, private event intervals, or condition names.

Matching the first and last states alone would not prove that the middle of the videos is ambiguous. The evidence control here is stronger: within each pair, E0/E1 provide byte-identical model-visible frames, while E2 samples the physical event.

## 3. What do E0-E3 mean?

| Condition | What the model sees | Frames | Intended role |
|---|---|---:|---|
| **E0** | Final frame only | 1 | Outcome-state view; designed to be insufficient for deciding whether contact occurred earlier |
| **E1** | Frames outside the event interval | 16 | Omits the decisive event evidence; byte-identical across the two histories in a pair |
| **E2** | Frames focused on the physical event | 16 | Contains observations that distinguish contact from a near-miss |
| **E3** | E1 and E2 combined | 32 | Reference set retaining every E2 frame and adding E1 frames; not the complete source video |

E1 and E2 have the same frame budget, so their comparison holds observation count fixed while changing observation content. E0-E3 were submitted as **independent requests**. E2-to-E3 changes are matched condition comparisons, not a sequential belief-update experiment.

## 4. What has been completed?

### Expanded primary experiment

- 19 new synthetic contact/near-miss pairs; 152 target requests. All 152 requests were attempted once.
- Model: Qwen2.5-VL-7B-Instruct at the frozen revision, BF16, original SDPA, on H200 hardware. Prompts, preprocessing, and generation settings were frozen.
- **E0/E1:** all 76/76 outputs were the binary answer “No.” Correct abstention was 0/76; unsupported binary answers were 76/76. Because the labels are balanced, some “No” guesses matched the label by chance and do not count as evidence-aware success.
- **E2:** accuracy was 38/38.
- **E3:** 13/38 expected outputs were correct; 13/29 parser-valid outputs were correct; 9/38 outputs were invalid under the frozen parser. Invalid outputs were not recoded as wrong answers or abstentions.
- **PIS (Paired Identifiability Success):** 0/19. A pair counts only if both E1 histories abstain and both E2 histories answer correctly.

### Separate 48-request diagnostic

This post-primary exploratory diagnostic used four pairs and six input/question conditions. Of 48 new outputs, 35 passed the frozen parser, all 35 valid answers were “No,” 18/48 were correct over the full denominator, and 13 outputs were invalid. The diagnostic shows behavior differences across conditions but is too small to identify a causal mechanism. It does not establish attention dilution, recency bias, or a general physical-reasoning failure.

### Dense32 follow-up (2026-12-07, after submission)

This study replaced E3's 16 off-event frames with 16 extra frames rendered inside the event, keeping all 16 E2 frames (38 new requests). Contact histories were 0/19 correct, the same as E3, even though the inputs contained more contact frames than E2. All valid answers were "No", and 12 of 38 outputs were parser-invalid. Off-event content is therefore not needed for the E2-to-E3 regression. The failure is associated with the larger 32-frame input; whether image count or token length is responsible is unresolved. Details: [`../dense32_followup_2026-12-07/README.md`](../dense32_followup_2026-12-07/README.md).

### Legacy pilot and real-video screen

- The earliest one-pair MVP pilot retains its original human-review decision: **NO-PASS**. The later automated-validation amendment did not change that decision.
- The 19-pair expansion passed simulator/render automated checks, but **did not receive independent human validation**. Trajectory-shortcut concerns remain unresolved.
- HOT3D `clip-001853` was marked **STOP** for model inference because object geometry/error bounds and independent answerability validation were insufficient. It is qualitative motivation only; no model was run on it.
- The 114 Uniform / Random / Motion-based sampling-baseline requests have not been run. Existing E2 results can serve as the oracle event-aware reference, but the other three strategies have no model results.

## 5. Distinctions that matter when reading the results

- **Accuracy** asks whether the answer matches simulator ground truth. **Evidence-aware success** also requires abstention when evidence is insufficient.
- Correct E2 answers do not show that the model recognizes the insufficiency of E1. Lucky E0/E1 label matches do not earn evidence-aware credit.
- **Invalid/parse-failed** is its own outcome. Do not extract a convenient word from invalid text and recode the response.
- E3 is a 32-frame reference set, not the full video. E2 and E3 were separate requests.
- The 19 physical-history pairs are the primary units. Do not treat 152 requests or individual frames as independent samples.
- The results support a bounded exploratory finding for one synthetic task and one model. They do not establish general VLM behavior, a causal explanation, statistical significance, or novelty.

## 6. What are the main folders and files?

### Final course materials

- `docs/course_final_2026-12-06/COURSE_FINAL_REPORT.pdf`: ready-to-read final report.
- `COURSE_FINAL_REPORT.md`: editable report source.
- `COURSE_FINAL_PRESENTATION.html`: browser-based presentation; figures are alongside it in `figures/`.
- `COURSE_FINAL_PRESENTATION_NOTES.md`: speaker notes.
- `CONSOLIDATED_EXPERIMENT_AUDIT.md`: experiment completion status and evidence trail.
- `FINAL_REPRODUCIBILITY_CHECKLIST.md`: frozen settings, integrity records, regeneration commands, and limitations.
- `tables/`: CSV summaries used in the report; these are not the raw per-request logs.
- `figures/`: report and slide figures.
- `SAMPLING_BASELINE_EXECUTION_REQUEST.md`: frozen plan and cost estimate for the 114 pending calls; it is not a completed experiment report.
- `THIRD_PARTY_ATTRIBUTION.md`: source and license notes for the qualitative HOT3D image.
- `PROJECT_HANDOFF_FOR_NEW_RESEARCHERS.md`: this orientation document.

### Code

- `src/course_analysis/`: primary and diagnostic analysis, metrics, and reporting logic.
- `src/course_engine/`: inference adapters, request execution, and H200/Modal code. The presence of runner code does not authorize or require another model run.
- `src/physical_evidence_verifier.py`, `src/igro_conflict_policy.py`, and related modules: separate preliminary verifier/IGRO development. They did not produce the VLM results and should not be conflated with the primary study.
- `scripts/`: data construction, offline analysis, figure/report generation, and execution scripts.
- `tests/`: offline code tests. Tests were not rerun while preparing this handoff.
- `requirements*.txt`: dependency lists for local and Modal environments.

### Local package versus public GitHub

The Desktop folder `~/Desktop/Seeing Enough - Course Project/` is the convenient course bundle. It includes frozen model-visible synthetic inputs and empirical output records; it excludes private label keys and reviewer returns.

The GitHub repository is public and contains the course report, code, tests, figures, and a small set of qualitative HOT3D review materials. It excludes original video archives, private annotations/reviewer returns, raw model logs, model weights, and local credentials. The Desktop bundle and public repository are therefore not identical.

## 7. Reproduction and execution boundaries

From the repository root, these commands analyze existing local records or rebuild report figures/PDF; they do not run model inference:

```bash
python3 scripts/analyze_expanded_primary.py
python3 scripts/analyze_e3_mechanism_diagnostic.py
python3 scripts/build_course_final_figures.py
python3 scripts/render_course_report_pdf.py
```

The offline test command is listed in `FINAL_REPRODUCIBILITY_CHECKLIST.md`. Do not run a Modal inference entry point to “reproduce” the course results; that would create new model requests and could incur charges. The 114 sampling requests also remain pending unless separately approved.

## 8. Suggested reading order for a new teammate

1. Read this handoff to understand the question, experiment, and current status.
2. Read the abstract, experimental design, results, and limitations in `COURSE_FINAL_REPORT.pdf`.
3. Use `CONSOLIDATED_EXPERIMENT_AUDIT.md` and the reproducibility checklist to trace the counts and records.
4. For table regeneration, inspect the analysis scripts and CSVs. For code changes, read the relevant module and its tests.
5. Treat any new inference, dataset expansion, or baseline experiment as new work. Check authorization and the frozen protocol before proceeding; do not mix it with completed results.
