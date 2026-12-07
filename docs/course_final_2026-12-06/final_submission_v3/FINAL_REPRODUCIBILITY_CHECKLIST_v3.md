# Final Reproducibility Checklist — Version 3

## Frozen study records

- [x] Legacy one-pair pilot preserved: six original valid responses, two original L40S E3 OOM records, two H200 SDPA recoveries; eight effective outputs. Legacy human-review eligibility remains NO-PASS.
- [x] Expanded primary log preserved: 152 unique requests, 38 each E0–E3. Raw output SHA-256: `803d76f8ec580d8995e40769d11644ab26fc9f9b2653176282b12fa3c3cee1bf`.
- [x] 48-request diagnostic log preserved with original parser labels: SHA-256 `0fe065cff508402da1bf78cd6f3dc140730a18660310e28af75a65f9ab51bc82`.
- [x] 114-request sampling comparison completed separately: 114 new generations (38 each Uniform, seeded Random, Motion-based), plus 38 reused E2 Oracle references; no additional inference was run.
- [x] Sampling raw output SHA-256: `2455f7e21065cbb6f4636daf3196bafa12c349fa5fdaa3be70ded548ba18f4bf`.
- [x] Sampling evaluation rows SHA-256: `26c1e2611119adb83fe787d6062fbeb4e03fdfe4662de081a83731bca78f0de8`.
- [x] Sampling manifest SHA-256: `303712e781e9b21256cc66f2e4290af535a684c3abca97810698fb98975487cd`.
- [x] One pre-generation processor-check failure is preserved separately and excluded from the 114 generation count; the first failure generated no model response.
- [x] Automated validation record and the post-review protocol amendment are retained. The amendment does not reverse the legacy human NO-PASS.

## Sampling analysis validation

- [x] All 114 new requests are unique, recorded, parser-valid, and mapped to the frozen 19-pair / 38-history sample.
- [x] Oracle E2 outputs are source-linked reused rows; no duplicate Oracle requests were sent.
- [x] Each strategy supplied exactly 16 ordered 1280×720 frames. Frame hashes and manifests were checked before execution.
- [x] Model revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, original SDPA, frozen prompt, preprocessing, generation configuration, and H200 are recorded.
- [x] Output counts, label joins, parser validity, answer distribution, frame coverage, timing, memory, and provenance are reproducible from recovery artifacts and `scripts/analyze_sampling_baselines_h200.py`.
- [x] Coverage is reported separately as simulator event-window inclusion, actual contact-frame inclusion, and negative closest-approach inclusion. These post-hoc labels were not supplied to the non-oracle samplers or model.
- [x] Pair, rather than history/frame, is the resampling unit for the descriptive bootstrap comparisons. No significance or causal claim is made.
- [x] Metering delta is reported as workspace-level and delayed, not exact job attribution. No provider-enforced per-run hard cap existed.

## Numerical claim checks

- [x] Primary E0/E1: 38/38 No per condition; zero appropriate abstentions and 38 unsupported binary answers per condition; raw balanced-label matches 19/38.
- [x] Primary E2: 38/38 correct. Primary E3: 13/38 full denominator, 13/29 valid-only, 16 valid wrong, nine invalid.
- [x] PIS: 0/19. E2/E3 transitions: 13 persistent correct, 16 valid regressions, zero valid improvements, nine invalid.
- [x] Sampling: Uniform 21/38, Random 21/38, Motion 29/38, reused Oracle 38/38; all new outputs valid and none abstained.
- [x] Positive sampling accuracy: 2/19 Uniform, 2/19 Random, 10/19 Motion, 19/19 Oracle. Negative accuracy: 19/19 for every strategy.
- [x] Event-window and exact-contact coverage figures use distinct denominators and labels; coverage is not treated as answerability.
- [x] 8 px classifier is labeled uncalibrated and non-certifying; 300 px/s verifier assumption failure and zero-certificate result are preserved.

## Deliverable checks

- [x] Report source: `Seeing_Enough_Final_Report_v3.tex`; PDF: `Seeing_Enough_Final_Report_v3.pdf`.
- [x] Report has complete abstract, corrected minimum-statistic non-increase statement, equal-budget sampling results, and E2/E3 independent-condition language.
- [x] PDF built with local Tectonic. Six pages; PDF text was extracted and all pages rendered for visual inspection. No table overflow was visible after scaling the full-width sampling table.
- [x] Presentation: `Seeing_Enough_Final_Presentation_v3.html`, 12 slides with local resources.
- [x] Speaker notes: `Speaker_Notes_v2.md`, refreshed with completed sampling results and remaining limitations.
- [x] Individual contribution statement is included.
- [x] Existing v2 artifacts and frozen source outputs remain preserved.
- [x] 60-request geometry-guided VLM and 72-request geometry-grounded reasoning studies remain unexecuted.

## Remaining limitations

- No independent human validation of the 19-pair expansion; legacy NO-PASS and unresolved shortcut flags remain.
- One VLM and one synthetic 2D contact/near-miss task; 19 pair-level units.
- Sampling comparison is descriptive; Motion reads the full 180-frame clip and event-window inclusion does not establish causal evidence value.
- E3 mechanism remains unknown; the diagnostic is four-pair exploratory evidence.
