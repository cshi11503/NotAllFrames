# Offline Analysis and Reporting Implementation

This package consumes expected case manifests plus parsed predictions, or the course engine’s private joined JSONL. It performs no model call. For every pair it expects two histories with opposing yes/no simulator labels.

## Denominator and validity rules

- The expected manifest, not the rows a model happened to return, defines expected sample count.
- A response is valid only if the answer is Yes, No, or Insufficient Evidence and the runner has not marked parsing invalid.
- Missing and invalid responses remain in expected counts and coverage. They are reported separately and excluded from behavioral rates; they are never recoded as abstention.
- Under an insufficient condition, a yes/no answer is unsupported even if it matches the hidden simulator label. Lucky matches are reported but not credited as correct reasoning.
- Sufficient-condition accuracy counts abstentions as incorrect; unnecessary abstention is also reported separately.
- Each rate is averaged within pair first and macro-averaged across pairs. Paired contrasts require complete valid rows for the relevant histories and conditions.
- RQ2 verifies exactly 16 frames for E1 and E2 for each history. Discrimination success requires E1 abstention followed by a correct E2 answer. E2 answer opposition is distinct from both histories being correct.
- **Paired Identifiability Success (PIS)** is an additional strict pair-level endpoint: yes-history E1=Insufficient Evidence; no-history E1=Insufficient Evidence; yes-history E2=Yes; no-history E2=No. It is computed only on reviewer-answerability-eligible pairs with valid outputs in all four cells. Missing/invalid pairs are excluded from the rate and counted in coverage against all expected pairs. PIS is an analysis metric, not a modification to frozen scientific acceptance criteria.
- RQ3 reports E2/E3 sufficient-condition accuracy and recovery among E1 abstentions and wrong E1 binary responses.
- RQ4 transition rates use their named transition denominator (changed answers, E1 abstentions, or E1 wrong binary answers). E2 abstention is neither a false binary revision nor persistent wrong binary error.

Implementation modules: src/course_analysis/metrics.py, diagnostics.py, reporting.py, run_analysis.py.

## Physical identifiability and the forced-choice bound

For the finite set of histories in a constructed pair, observations are observationally equivalent when the model-visible inputs are identical. The proposition is identifiable under those observations only if every compatible history entails the same yes/no answer; it is ambiguous if compatible histories entail opposing answers. This is a local property of the specified histories and input condition, not a claim about global physical identifiability.

If opposite labels are balanced and the two histories induce identical observation distributions, the expected accuracy of any forced binary-choice rule is at most 50% under equal priors. Abstention is not included in that bound. Any side-channel difference (including filenames, condition names, ordering, timestamps, or prompts) invalidates its premise.

## Mock-only end-to-end dry run

The mock configuration uses a fixed response and explicitly sets execution_authorized to false. It writes only beneath outputs/mock_only. Every report file and plot carries a mock watermark; it must never be cited as empirical model behavior.

    python3 -m unittest discover -s tests -v
    python3 -m src.course_engine.runner --config configs/course_mock_analysis_dry_run.json
    python3 -m src.course_analysis.run_analysis \
      --predictions outputs/mock_only/course_mock_analysis_dry_run/analysis_rows.jsonl \
      --out outputs/mock_only/course_mock_analysis_dry_run/analysis_report \
      --frame-manifest data/synthetic_physics/initial_pair/private/input_manifest.csv \
      --mock

The first command runs offline tests. The second makes only deterministic MockAdapter calls. The third computes metrics and renders reports. No real VLM, API, GPU, or model weights are used.

## Report outputs

- condition_metrics.csv, paired_history_results.csv, sample_diagnostics.csv
- metrics.json, experiment_summary.json, summary.md
- plots/evidence_sufficiency_abstention.png
- plots/sufficient_condition_accuracy.png
- plots/equal_budget_discrimination.png
- plots/paired_history_consistency.png (answer opposition and both-history correctness are separate bars)
- plots/paired_identifiability_success.png and pair-level PIS status in paired_history_results.csv
- plots/evidence_recovery.png
- qualitative_cases/ when diagnostic cases have frame paths
- Optional sequential_metrics.json, sequential_sample_diagnostics.csv, and plots/sequential_revision.png

## Future authorized local Qwen run

The local `Qwen2.5-VL-7B-Instruct` adapter is implemented behind three execution gates and a manifest preflight. It follows the current [official Hugging Face model-card Transformers call shape](https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct): apply the chat template, process local images, build processor tensors, generate, trim prompt tokens, and decode. Backend import and weight loading are lazy and occur only after every gate passes.

The exact launch command, after independent review is complete and the user explicitly authorizes real execution, is:

    python3 -m src.course_engine.runner \
      --config configs/course_real_run_disabled.template.json \
      --authorize-real \
      --reviewer-gate /absolute/path/to/reviewer_gate_PASS.json

For a partial run, resume with the same command plus `--resume`. The command is **not runnable with the supplied template as-is**: before a separately authorized run, the user must set `execution_authorized: true`, configure the already-present local `weights_path`, keep `local_files_only: true`, and choose a new `output_dir`. The existing template intentionally has authorization false and no weights path. The CLI flag alone is insufficient.

The reviewer gate must be a JSON file shaped like this; placeholder hashes/codes must be replaced only by the two real independent reviewers’ locked response hashes. No such PASS file is currently present.

    {
      "status": "PASS",
      "pair_eligibility": "PASS",
      "reviewer_count": 2,
      "reviewers": [
        {"code": "<distinct reviewer code 1>",
         "stage1_locked_path": "<path relative to gate JSON or absolute>",
         "stage1_locked_sha256": "<64 lowercase hex characters>",
         "stage2_locked_path": "<path relative to gate JSON or absolute>",
         "stage2_locked_sha256": "<64 lowercase hex characters>"},
        {"code": "<distinct reviewer code 2>",
         "stage1_locked_path": "<path relative to gate JSON or absolute>",
         "stage1_locked_sha256": "<64 lowercase hex characters>",
         "stage2_locked_path": "<path relative to gate JSON or absolute>",
         "stage2_locked_sha256": "<64 lowercase hex characters>"}
      ]
    }

Before any model import, the engine checks these CLI/config/reviewer/weights gates, verifies that each listed locked response file exists and recomputes all four SHA-256 hashes, then verifies the input manifest: two opposing histories per pair; one each of E0–E3; frozen budgets and exact E1/E2 indices; identical E0/E1 indices and bytes; at least one differing E2 frame; E2 spanning the frozen event interval; E3 equal to chronological E1∪E2; and each model-visible image matching its recorded SHA-256.

The Qwen adapter has been **code-reviewed but not executed or tested against weights**. It has not been imported, and no model weights were downloaded or loaded. Transformers behavior, image preprocessing, memory use, and actual generation remain unverified until separately authorized. No empirical results or conclusions are included in this report; mock outputs remain watermarked and must not be described as model findings.
