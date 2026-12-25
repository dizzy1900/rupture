# Annotation ledger

Every place where a published claim carries a label from ADR-0082, with the label and the date. The
labels, their wording and the reason for each are in `docs/INFERENCE_DESIGN.md` § 14. ADR-0082 is
**proposed**, not accepted.

*Suspended* does not mean wrong. It means the interval, verdict or power figure is not relied on
until a calibration test shows whether it holds. No published number was changed.

Rows are listed by section heading, because line numbers move. A label's fixed wording is printed at
its first use on a page and not repeated. The one exception is "about 10 %" in `docs/AFTERSHOCK.md`,
which is a judgement and not an interval or a p-value, so its note has its own words.

§ 14 asks for a gate that compares this file with the documents. **It is not built**, so for now the
match is checked by hand.

## Labels

### `README.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| How you will know whether it is working | The p-values of G in layer 3, and any interval this project has published on an information gain | `interval-suspended` | 2026-12-24 |
| How you will know whether it is working | The contrast between the two G values | `stands-as-description` | 2026-12-24 |
| How you will know whether it is working | "3.9x its detectable effect" and "near-blind" in layer 2 | `power-suspended` | 2026-12-24 |
| What is built, and what it scored | Baseline pass rates | `stands-as-description`, `pending-reference` | 2026-12-24 |
| What is built, and what it scored | "No challenger beat ETAS"; no challenger was promoted | `stands` | 2026-12-24 |
| What is built, and what it scored | Türkiye ensemble gain, +0.335 | `stands-as-description`, `pending-reference` | 2026-12-24 |
| What is built, and what it scored | Paired-T and Wilcoxon win counts | `interval-suspended` | 2026-12-24 |
| What is built, and what it scored | What the leakage controls were worth, here and in the leakage rule above | `stands-as-description` | 2026-12-24 |

### `RELEASE_STATUS.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| The alarm arm (2026-09-10) | p-values | `interval-suspended` | 2026-12-24 |
| The alarm arm (2026-09-10) | The contrast in G and in area skill between the two references | `stands-as-description` | 2026-12-24 |
| The alarm arm (2026-09-10) | Minimum detectable G, the whole column, and "a powered null" with G = 1.34 below | `power-withdrawn` | 2026-12-24 |
| Clustering (2026-09-10) | Türkiye ensemble, point gain | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Clustering (2026-09-10) | Its Student-t interval and block-bootstrap figures, and those of the other three rows | `interval-suspended` | 2026-12-24 |
| Clustering (2026-09-10) | "Survives" at every block length | `verdict-suspended` | 2026-12-24 |
| Clustering (2026-09-10) | Withdrawal of "significantly worse" for Nepal's gridded model | `stands` | 2026-12-24 |
| Clustering (2026-09-10) | Nepal ensemble null, Türkiye gridded null | `stands-as-description` | 2026-12-24 |
| Clustering (2026-09-10) | Detectable effects, 0.456 to 1.61 and 0.339 to 0.54 | `power-suspended` | 2026-12-24 |
| Clustering (2026-09-10) | No promotion decision moves | `stands` | 2026-12-24 |
| Generic Reasenberg–Jones parameters for the aftershock service | Observed/expected ratios | `stands-as-description` | 2026-12-24 |
| Generic Reasenberg–Jones parameters for the aftershock service | N-test passes and "consistent" rungs, under either rate model | `verdict-suspended` | 2026-12-24 |
| The one-neuron comparator (2026-09-27) | The two power rows | `power-withdrawn` | 2026-12-24 |
| The one-neuron comparator (2026-09-27) | p(G) and the p-value against random alarms | `interval-suspended` | 2026-12-24 |
| Prompt 1 — foundations | Pass rates | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Prompt 2 — challengers, loss, cascades | Türkiye ensemble gain, +0.335 | `stands-as-description` | 2026-12-24 |
| Prompt 2 — challengers, loss, cascades | No challenger was promoted | `stands` | 2026-12-24 |
| Prompt 2 — challengers, loss, cascades | Leakage figures, here and in § What did not change | `stands-as-description` | 2026-12-24 |
| Prompt 2 — challengers, loss, cascades | Aftershock under-forecast, 3–12× | `stands-as-description` | 2026-12-24 |
| Known gaps | Nepal gridded row, and "significant" in the paragraph under it | `wording-correction` | 2026-12-24 |
| Known gaps | "Significant" for the Türkiye ensemble | `interval-suspended` | 2026-12-24 |
| Known gaps | Every detectable effect in the table, and "3.9x" | `power-suspended` | 2026-12-24 |
| Known gaps | "A block bootstrap would fix the intervals ... is not built" | `wording-correction` | 2026-12-24 |
| Known gaps | No challenger was promoted | `stands` | 2026-12-24 |
| Known gaps | "The result survived" | `verdict-suspended` | 2026-12-24 |

### `reports/CHALLENGER_EVALUATION.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Challenger evaluation | No challenger did better than ETAS under the rule | `stands` | 2026-12-24 |
| C1a — neural temporal point process | Pass rates, in this table and the others in this document | `stands-as-description`, `pending-reference` | 2026-12-24 |
| C1a — neural temporal point process | T- and W-test win counts | `interval-suspended` | 2026-12-24 |
| The leaky ablation — what the discipline is worth | Every leakage figure in this section and in § "What fraction of the apparent skill was leakage" | `stands-as-description` | 2026-12-24 |
| C1b — gridded deep model, and the ensemble | Türkiye ensemble, point gain +0.335 | `stands-as-description`, `pending-reference` | 2026-12-24 |
| C1b — gridded deep model, and the ensemble | Both interval columns, and "W-test agrees" | `interval-suspended` | 2026-12-24 |
| C1b — gridded deep model, and the ensemble | The ensemble's result "survives" and "is not an artefact of the independence assumption" | `verdict-suspended` | 2026-12-24 |
| C1b — gridded deep model, and the ensemble | Nepal gridded: the withdrawal of "significantly worse" | `stands` | 2026-12-24 |
| C1b — gridded deep model, and the ensemble | Türkiye gridded and Nepal ensemble nulls | `stands-as-description` | 2026-12-24 |
| C1b — gridded deep model, and the ensemble | Detectable effects, from either column | `power-suspended` | 2026-12-24 |
| C1b — gridded deep model, and the ensemble | "Meets both conditions in Türkiye", and every "fails" on condition 1 or 2 in this document | `verdict-suspended` | 2026-12-24 |
| C1b — gridded deep model, and the ensemble | Neither model passes the rule | `stands` | 2026-12-24 |
| The one positive result, and why it is not a promotion | "Two to six times", and the gain as a calibration correction | `stands-as-description`, `pending-reference` | 2026-12-24 |
| The one positive result, and why it is not a promotion | "Is the interval trustworthy? No" | `interval-suspended` | 2026-12-24 |
| The one positive result, and why it is not a promotion | +0.528 with the Kahramanmaraş window removed | `stands-as-description` | 2026-12-24 |
| What fraction of the apparent skill was leakage | "The one thing here that generalises" | `stands-as-description` | 2026-12-24 |

### `reports/PROMPT2_SUMMARY.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| What an underwriter can use today | "Three to twelve times" | `stands-as-description` | 2026-12-24 |
| What an underwriter can use today | "Consistent by +7 days" | `wording-correction`, `verdict-suspended` | 2026-12-24 |
| What an underwriter can use today | "All three windows" | `wording-correction` | 2026-12-24 |
| What is research | The gain, +0.335 | `stands-as-description`, `pending-reference` | 2026-12-24 |
| What is research | Its interval | `interval-suspended` | 2026-12-24 |
| What is research | "Survives" the three checks | `stands-as-description` | 2026-12-24 |
| What is research | "Two to six times" | `stands-as-description`, `pending-reference` | 2026-12-24 |
| What is research | Not a promotion | `stands` | 2026-12-24 |
| What is research | The leakage figures in this section | `stands-as-description` | 2026-12-24 |

### `reports/MODEL_CARD_ensemble.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Scores | Not promoted | `stands` | 2026-12-24 |
| Scores | "Both" conditions met in Türkiye | `verdict-suspended` | 2026-12-24 |
| Scores | Point gains | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Scores | Intervals, and the ones quoted for this model elsewhere | `interval-suspended` | 2026-12-24 |
| Scores | Nepal | `stands-as-description` | 2026-12-24 |
| Scores | Pass rates | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Scores | Over-forecast "by factors of two to six" | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Scores | The checks | `stands-as-description` | 2026-12-24 |

### `reports/MODEL_CARD_gridded.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Scores | Not promoted | `stands` | 2026-12-24 |
| Scores | "Fails both conditions in both evaluated regions" | `verdict-suspended` | 2026-12-24 |
| Scores | Nepal and Türkiye point gains, and -1.19 with one window left out | `stands-as-description` | 2026-12-24 |
| Scores | Every interval in this card, block bootstrap included | `interval-suspended` | 2026-12-24 |
| Scores | Pass rates; "wins the spatial test" | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Scores | The leaky ablation | `stands-as-description` | 2026-12-24 |

### `reports/MODEL_CARD_ntpp.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| How it was evaluated | Test outcomes for this model | `interval-suspended`, `pending-reference` | 2026-12-24 |
| Leakage controls | The ablation figures | `stands-as-description` | 2026-12-24 |
| Known limitations | "Both of which the model lost" | `wording-correction` | 2026-12-24 |

### `reports/MODEL_CARD_aftershock.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Evaluation | Expected and observed counts | `stands-as-description` | 2026-12-24 |
| Evaluation | N-test passes and failures, and the flags in this table | `verdict-suspended` | 2026-12-24 |
| Evaluation | Kahramanmaraş M7.5, "consistent" | `wording-correction` | 2026-12-24 |
| Evaluation | Gorkha M7.3, "in all three" | `wording-correction` | 2026-12-24 |
| Known bias | Ratios | `stands-as-description` | 2026-12-24 |
| Known bias | "Gain in N-test passes and magnitude rungs" | `verdict-suspended` | 2026-12-24 |

### `reports/MODEL_CARD_one_neuron.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Measured | The two power rows | `power-withdrawn` | 2026-12-24 |
| Measured | p-values | `interval-suspended` | 2026-12-24 |

### `docs/CHALLENGER_ENSEMBLE.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| 5. Results | Not promoted | `stands` | 2026-12-24 |
| 5. Results | "Meets both promotion conditions" | `verdict-suspended` | 2026-12-24 |
| Pass rates, 30-day horizon, 55 windows per region | Pass rates, and the flips tabulated below | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Paired comparison against ETAS, pooled over the schedule | Point gains | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Paired comparison against ETAS, pooled over the schedule | Intervals, t and W-test p-values | `interval-suspended` | 2026-12-24 |
| Paired comparison against ETAS, pooled over the schedule | Nepal | `stands-as-description` | 2026-12-24 |
| Paired comparison against ETAS, pooled over the schedule | Per-window wins and losses | `interval-suspended` | 2026-12-24 |
| Promotion decision | Conditions 1 and 2 "met" in Türkiye | `verdict-suspended` | 2026-12-24 |
| Promotion decision | Not promoted | `stands` | 2026-12-24 |
| What the ensemble is actually doing | Ratios of observed to expected totals | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Checks run to try to make the result go away | Every interval in this subsection: uniform field, one window removed, pooled | `interval-suspended` | 2026-12-24 |
| Checks run to try to make the result go away | The checks' point values | `stands-as-description` | 2026-12-24 |
| Checks run to try to make the result go away | The leakage figure | `stands-as-description` | 2026-12-24 |

### `docs/CHALLENGER_GRIDDED.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| 6. Results | Not promoted | `stands` | 2026-12-24 |
| 6. Results | "In either region, on either condition", and the tests lost | `verdict-suspended` | 2026-12-24 |
| Pass rates, 30-day horizon, 55 windows per region | Pass rates, and "wins the spatial test" as a count | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Pass rates, 30-day horizon, 55 windows per region | Why it wins the spatial test | `verdict-suspended` | 2026-12-24 |
| Paired comparison against ETAS | Full-schedule gains, both regions | `stands-as-description` | 2026-12-24 |
| Paired comparison against ETAS | Every interval, t and p-value here, the leave-one-out table included | `interval-suspended` | 2026-12-24 |
| Paired comparison against ETAS | T- and W-test win counts | `interval-suspended` | 2026-12-24 |
| Paired comparison against ETAS | -1.19, "loses heavily" | `stands-as-description` | 2026-12-24 |
| Promotion decision | The withdrawal of "significantly worse" | `stands` | 2026-12-24 |
| Promotion decision | The block-bootstrap interval that prompted it | `interval-suspended` | 2026-12-24 |
| The leaky ablation (ADR-0022 § 6) — not a result | The leaky ablation | `stands-as-description` | 2026-12-24 |

### `docs/CHALLENGER_NTPP.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Challenger C1a — a neural temporal point process | Not promoted | `stands` | 2026-12-24 |
| Challenger C1a — a neural temporal point process | "Neither region satisfies protocol § 10", and "condition 1 fails in both regions" in § 6 | `verdict-suspended` | 2026-12-24 |
| Challenger C1a — a neural temporal point process | Pass rates here and in § 6 | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Challenger C1a — a neural temporal point process | Win counts here and in § 6 | `interval-suspended` | 2026-12-24 |
| Challenger C1a — a neural temporal point process | Where it loses, and why (§ 8, isotropic triggering) | `verdict-suspended` | 2026-12-24 |
| Challenger C1a — a neural temporal point process | Leakage figures here and in § 7 | `stands-as-description` | 2026-12-24 |
| The busiest windows | Expected against observed totals; "the better calibrated of the two" | `stands-as-description`, `pending-reference` | 2026-12-24 |

### `docs/BASELINE_RESULTS.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Pass rates | Pass rates, and the per-window verdicts in the tables below | `stands-as-description`, `pending-reference` | 2026-12-24 |
| Pass rates | Why the spatial test is the weakest | `verdict-suspended` | 2026-12-24 |
| `california` — M ≥ 3.95, six windows of a planned 55 | "Consistent with a well-calibrated background rate" | `verdict-suspended` | 2026-12-24 |
| What the busiest windows show | Ratios of 2.1, 1.3 and 1.1 | `stands-as-description`, `pending-reference` | 2026-12-24 |

### `docs/ETAS_BASELINE.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Simulation count guidance | The error formula 1/√(nλ), and "known to a few per cent" | `interval-suspended` | 2026-12-24 |
| Published fits (2026-09-03) | "Still scoring well there" | `stands-as-description`, `pending-reference` | 2026-12-24 |

### `docs/AFTERSHOCK.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| 3. From a grid to a probability — the Poisson assumption | "About 10 %", here and in § 7 | `interval-suspended` | 2026-12-24 |
| 4.1 Counts: expected against observed | Ratios of observed to expected | `stands-as-description` | 2026-12-24 |
| 4.1 Counts: expected against observed | N-test pass and fail | `verdict-suspended` | 2026-12-24 |
| 4.1 Counts: expected against observed | "Consistent" | `wording-correction` | 2026-12-24 |
| 4.2 The magnitude ladder against the events that mattered | "Three independent windows" | `wording-correction` | 2026-12-24 |
| 4.2 The magnitude ladder against the events that mattered | Verdict columns in § 4.2 and § 4.3 | `verdict-suspended` | 2026-12-24 |
| 8. The generic-prior rate model | Ratios | `stands-as-description` | 2026-12-24 |
| 8. The generic-prior rate model | N-test passes and "consistent" rungs | `verdict-suspended` | 2026-12-24 |

### `docs/COMPARATOR_ONE_NEURON.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Results | Power and detectable gain, 0.42 included | `power-withdrawn` | 2026-12-24 |
| Results | p-values | `interval-suspended` | 2026-12-24 |

### `docs/ROADMAP.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| T5 — Beat ETAS-I, not ETAS | "Not promoted" | `stands` | 2026-12-24 |
| T5 — Beat ETAS-I, not ETAS | Win counts | `interval-suspended` | 2026-12-24 |
| T5 — Beat ETAS-I, not ETAS | Türkiye ensemble gain | `stands-as-description`, `pending-reference` | 2026-12-24 |
| T5 — Beat ETAS-I, not ETAS | Its interval, and the block bootstrap named as the remedy | `interval-suspended` | 2026-12-24 |
| 12. What would make us wrong | "No challenger was promoted" | `stands` | 2026-12-24 |
| 12. What would make us wrong | The gain and its interval | `stands-as-description`, `interval-suspended` | 2026-12-24 |
| 12. What would make us wrong | Leakage figures | `stands-as-description` | 2026-12-24 |

### `docs/RESEARCH_LANDSCAPE.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| 7. What this repository has actually done, against this map | Spatial test "weakest", as a count | `stands-as-description`, `pending-reference` | 2026-12-24 |
| 7. What this repository has actually done, against this map | "Where a uniform-background ETAS is expected to lose" | `verdict-suspended` | 2026-12-24 |
| 7. What this repository has actually done, against this map | "No challenger beat ETAS" | `stands` | 2026-12-24 |
| 7. What this repository has actually done, against this map | Win counts | `interval-suspended` | 2026-12-24 |
| 7. What this repository has actually done, against this map | Leakage figures | `stands-as-description` | 2026-12-24 |

### `docs/ARCHITECTURE.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| 1.4 Vintage poverty — the leakage class the current controls cannot express | The leakage figures, here and in the failure-mode table | `stands-as-description` | 2026-12-24 |

### `CONTRIBUTING.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Path A — you do machine learning and you have never opened a catalogue | The leakage figures, here and in the definition of leakage above | `stands-as-description` | 2026-12-24 |
| Path A — you do machine learning and you have never opened a catalogue | This task | `wording-correction` | 2026-12-24 |
| Path A — you do machine learning and you have never opened a catalogue | The interval | `interval-suspended` | 2026-12-24 |
| 4. What you get back | "No challenger promoted" | `stands` | 2026-12-24 |
| 4. What you get back | Türkiye ensemble gain, and its interval | `stands-as-description`, `interval-suspended` | 2026-12-24 |

### `docs/adr/0022-leakage-engineering-for-learned-models.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Note (2026-12-24) | +0.31 to +2.16 nats per event | `stands-as-description` | 2026-12-24 |

### `docs/adr/0040-promotion-rule-single-encoding.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Note (2026-12-24) | Condition 2 "met" and "meets both conditions in Türkiye" | `verdict-suspended` | 2026-12-24 |
| Note (2026-12-24) | The interval [+0.267, +0.404] | `interval-suspended` | 2026-12-24 |
| Note (2026-12-24) | No challenger is promoted | `stands` | 2026-12-24 |

### `docs/adr/0053-rupture-targets-earthquake-prediction.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Note (2026-12-24) | +0.31 to +2.16 nats per event, and 181 % | `stands-as-description` | 2026-12-24 |

### `docs/adr/0059-reference-baseline-set.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Note (2026-12-24) | Rupture's own win counts in § Context | `interval-suspended` | 2026-12-24 |

### `docs/adr/0063-alarm-scorer-implementation.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Note (2026-12-24) | p-values in § Consequences | `interval-suspended` | 2026-12-24 |
| Note (2026-12-24) | The contrast between the two references | `stands-as-description` | 2026-12-24 |
| Note (2026-12-24) | Power and minimum detectable G as decision 3 computes them | `power-withdrawn` | 2026-12-24 |

### `docs/adr/0065-block-bootstrap-intervals.md`

| Section | Claim | Label | Date |
|---|---|---|---|
| Note (2026-12-24) | Every interval in this record | `interval-suspended` | 2026-12-24 |
| Note (2026-12-24) | "The only positive result in this repository survives"; "not an artefact of the independence assumption" | `verdict-suspended` | 2026-12-24 |
| Note (2026-12-24) | The withdrawal of "significantly worse" for Nepal's gridded model | `stands` | 2026-12-24 |
| Note (2026-12-24) | Detectable effects, 1.61 and 0.54 | `power-suspended` | 2026-12-24 |
| Note (2026-12-24) | The concentration figures (160 of 217 events; 1.8 and 6.8 effective windows) | `stands` | 2026-12-24 |

## Text corrected in place

In these places the old words are struck through beside the new ones.

| File | Old wording | New wording |
|---|---|---|
| `RELEASE_STATUS.md`, § Known gaps, Nepal gridded row | significant, and worse than ETAS | the point estimate is lower; no significance is claimed |
| `RELEASE_STATUS.md`, § Known gaps, paragraph under that table | significant | negative at the point estimate |
| `docs/AFTERSHOCK.md`, § 4.1 | consistent with what happened | not rejected by a Poisson test |
| `docs/AFTERSHOCK.md`, § 4.2 | three independent windows | three overlapping windows that contain the same event (one observation on a ladder) |
| `reports/MODEL_CARD_aftershock.md`, § Evaluation | consistent with the Poisson check | not rejected by a Poisson test |
| `reports/PROMPT2_SUMMARY.md`, § What an underwriter can use today | consistent | not rejected by a Poisson test |

## Found and left alone

- `docs/EVALUATION_PROTOCOL.md` and `src/rupture/models/promotion.py`: the promotion rule is
  unchanged. A successor to ADR-0040 would change it. § 14 gives the rule, and "a Californian pass
  would promote", no label. A plain dated sentence stands beside them in ADR-0040, ADR-0041,
  `reports/MODEL_CARD_ensemble.md`, `docs/CHALLENGER_ENSEMBLE.md` and
  `reports/CHALLENGER_EVALUATION.md`.
- `CLAUDE.md`: repeats the leakage range and "no challenger beat ETAS". It holds the project's rules
  and was not edited.
- `reports/aftershock/`, `reports/challenger/`, `reports/protocol/`, `experiments/`: evidence and
  registrations. Their "consistent" columns and p-values are as produced.
- The N- and M-test power figures (`README.md`, `RELEASE_STATUS.md`,
  `reports/protocol/consistency-power.md`): they assume independent events and say so. § 14 does not
  list them.
- `docs/RISK.md`, expected annual loss interval: `stands`. It states simulation error under Poisson
  occurrence and says so.
- "The simulator caps magnitudes": not found as an error. `docs/ETAS_BASELINE.md` already says no
  cap is applied, and the aftershock service does pass one (8.95), as its documents say.
