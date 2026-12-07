# Course review and benchmark handoff

Status: **waiting for two independent reviews**. Stage 2 is withheld. No eligibility PASS exists, and no benchmark inference is authorized. The Modal checkpoint Volume is retained; no GPU job is active.

## Stage 1 packets

Original, verified packages:

- Reviewer 1: `/Users/nancywu/seeing-enough/data/synthetic_physics/review_packages/R1_stage1.zip`
- Reviewer 2: `/Users/nancywu/seeing-enough/data/synthetic_physics/review_packages/R2_stage1.zip`

Desktop copies:

- Reviewer 1: `/Users/nancywu/Desktop/Seeing_Enough_Manual_Review/Reviewer_1/R1_stage1.zip`
- Reviewer 2: `/Users/nancywu/Desktop/Seeing_Enough_Manual_Review/Reviewer_2/R2_stage1.zip`

Simpler single-file option (recommended):

- Reviewer 1: `/Users/nancywu/Desktop/Seeing_Enough_Manual_Review/Reviewer_1/R1_Stage1_Interactive_Review.html`
- Reviewer 2: `/Users/nancywu/Desktop/Seeing_Enough_Manual_Review/Reviewer_2/R2_Stage1_Interactive_Review.html`

Send only the matching interactive HTML file. It embeds that reviewer's 130 Stage 1 images, presents all four comparisons and answer fields on one page, saves a local browser draft when supported, and downloads a CSV matching the existing frozen intake schema. It runs offline and includes no external image links. The ZIPs remain preserved as the original alternative; reviewers should not receive both formats for the same review.

Each archive is self-contained (133 entries: 130 observation images, one HTML viewer, one blank response CSV, and instructions). ZIP CRC and image links were checked. The packets do not include Stage 2 material, hidden labels, simulator trajectories, or the other reviewer's responses. Desktop-copy hashes match the source archives: R1 `3b4f965e09b56ffe9dac6905b7939c18339c78bb4c8b4a6bc4d47d024679f4bd`; R2 `fdc2abee479023e5360472f16c71e0f8c43f42268711b25a0ce02df6ea34baed`.

## Send to reviewers

Give each reviewer only their matching interactive HTML file. Ask them to open it in a browser, independently review all four X/Y comparisons, complete every field, click **Download completed review CSV**, and return only the downloaded CSV. The CSV is named `R1_stage1_review_report.csv` or `R2_stage1_review_report.csv`; it uses the frozen schema and reviewer-specific trial IDs, so it can be ingested by the existing lock checker. They should not discuss answers or open full-source materials. Keep each randomized X/Y mapping with its reviewer. Do not reveal the answer key or compare judgments with hidden labels.

## Intake, hash, and lock

After receiving a return, copy it without editing into the matching directory. Stop if that destination already exists; never overwrite a prior submission.

```sh
mkdir -p data/review_returns/R1 data/review_returns/R2
# Copy each returned CSV to its matching destination, after checking the target does not exist:
cp -p /path/to/R1_completed_stage1.csv data/review_returns/R1/stage1.csv
cp -p /path/to/R2_completed_stage1.csv data/review_returns/R2/stage1.csv
shasum -a 256 data/review_returns/R1/stage1.csv > data/review_returns/R1/stage1.sha256
shasum -a 256 data/review_returns/R2/stage1.csv > data/review_returns/R2/stage1.sha256
chmod a-w data/review_returns/R1/stage1.csv data/review_returns/R1/stage1.sha256
chmod a-w data/review_returns/R2/stage1.csv data/review_returns/R2/stage1.sha256
shasum -a 256 -c data/review_returns/R1/stage1.sha256
shasum -a 256 -c data/review_returns/R2/stage1.sha256
python3 -m src.synthetic_pilot.build_reviewer_pass_gate --check-stage1-pair
```

The checker validates the frozen CSV header and trial IDs, required fields and response choices, reviewer-specific randomized rows, SHA-256 sidecars, and read-only CSVs. It only authorizes the next *review release*; it does not pass eligibility or inference. Current check result: **blocked**, because no Stage 1 returns have been received or locked.

## Stage 2 release and lock

Both Stage 1 returns are now locked and the Stage 1 pair check passes. The single-file Stage 2 pages are prepared on the Desktop:

- Reviewer 1: `/Users/nancywu/Desktop/Seeing_Enough_Manual_Review/Reviewer_1/R1_Stage2_Interactive_Review.html`
- Reviewer 2: `/Users/nancywu/Desktop/Seeing_Enough_Manual_Review/Reviewer_2/R2_Stage2_Interactive_Review.html`

Each page contains that reviewer's four full-source comparisons, frame-by-frame slider and playback, and the Stage 2 response form. It runs offline and downloads a schema-compatible CSV. Send each reviewer only their own HTML page; do not send the fallback ZIP as well. No reviewer has been contacted by this assistant. After each reviewer returns their downloaded CSV, save it as `data/review_returns/R1/stage2.csv` or `R2/stage2.csv` with the same no-overwrite, SHA-256, and read-only procedure as Stage 1. Do not reveal the key until both Stage 2 returns are locked.

## Eligibility decision and PASS gate

Start from `configs/reviewer_eligibility_decision.template.json`, save the completed decision as `data/review_returns/eligibility_decision.json`, and apply only the frozen criteria in `docs/CONTROLLED_SYNTHETIC_PHYSICS_PILOT.md`. Reviewer disagreements, uncertainty, unresolved shortcut leakage, or any failed criterion means **no PASS**. Researcher annotations do not count as a reviewer. Do not create a PASS gate unless both independent reviewers completed both stages and every frozen criterion passes.

```sh
python3 -m src.synthetic_pilot.build_reviewer_pass_gate \
  --eligibility-decision data/review_returns/eligibility_decision.json
```

The command checks both locked sheets per reviewer, validates their hashes and read-only state, and creates `data/review_returns/reviewer_gate_PASS.json` with exclusive-create semantics. It does not overwrite an existing gate. The course runner independently re-hashes all four response files before loading the Modal adapter.

## Frozen Modal benchmark configuration

Prepared but disabled: `configs/course_modal_benchmark_pending.json`. It pins Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16-compatible deployed adapter, existing prompt, question, and frozen E0–E3 manifest. `execution_authorized` is `false`. Do not edit or run it now.

After both reviewer stages pass and the eligibility gate exists, obtain separate explicit authorization for benchmark inference and paid GPU execution. Only then copy the pending config to a fresh authorized config, set `execution_authorized` to `true`, and use a new output directory. The run command is:

```sh
source .venv-modal/bin/activate
python3 -m src.course_engine.runner \
  --config configs/course_modal_benchmark_authorized.json \
  --authorize-real \
  --reviewer-gate data/review_returns/reviewer_gate_PASS.json
```

No command above has been used to start benchmark inference. The Modal deployment remains scale-to-zero and its persistent model cache is preserved. The 32-frame synthetic smoke mismatch remains an engineering observation only; it is not benchmark evidence and is not being investigated in this handoff.

## Current blockers

1. Obtain two independent Stage 1 CSV returns and lock them.
2. Release Stage 2 only after the Stage 1 pair checker passes; obtain and lock both Stage 2 returns.
3. Apply frozen eligibility criteria and create a PASS gate only if they pass.
4. Obtain separate authorization for the real benchmark run and its spending.
