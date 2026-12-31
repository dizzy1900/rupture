# ADR-0095 — A metric is refused when a forecast with no skill can score well on it

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **Extends:** [ADR-0055](0055-hypothesis-sum-type-and-scorer-registry.md) decision 6 and
  [ADR-0063](0063-alarm-scorer-implementation.md) decision 7, whose refusals bite only when somebody calls them, and
  [ADR-0056](0056-preregistration-by-git-ancestry.md), whose gate does not read what a registration will be judged by.
  The promotion rule of [ADR-0040](0040-promotion-rule-single-encoding.md) is unchanged

## Context

`rupture.scoring.refusals` raises for AUC, accuracy, RMSE, MAE, the parimutuel score and a random split. Nobody has to
call it. Before this record a registration could say `scoring_rule: AUC over grid cells` against `reference_baseline:
none` and pass, and a key such as `roc_auc` in a result file or a challenger report was not noticed.

A list of names is not enough, because a metric can be renamed. What the refused metrics share is a behaviour: they
pay a forecast for knowing what the baseline already knows, or for saying "no" to cells that are nearly all empty.

## Declared before the code

Committed before any code this record describes. A mark is not loosened to pass.

**The beds, SYNTHETIC.** 10,000 cells and a baseline rate per cell, 50 events expected, counts drawn as independent
Poisson from the truth, 400 catalogues, one fixed seed. In the *concentrated* bed the rates are a uniform draw to the power 8; in
the *flat* bed, a uniform draw between 0.5 and 1.5. Two beds, so that a constant tuned to one cannot serve the other.

**Forecasts with no skill** (the truth is the baseline): the baseline itself; the baseline times independent
log-normal noise of mean 1 and log standard deviation 0.1 ("the noisy copy"); the baseline times 10; a uniform map
of the same total; the baseline shuffled over the cells; and an empty map.
**A forecast with skill:** the truth is the baseline times log-normal noise of log standard deviation 1, rescaled to the same
total, and the forecast is that truth.

**Marks for a metric to be accepted.** It is a function of forecast, counts and baseline, larger is better, with a
declared value for "no skill". On *each* bed:

- P1. No forecast without skill has a mean score above the declared value by more than 0.02 of the distance from that
  value to the score of a perfect forecast (the counts themselves).
- P2. The baseline itself scores the declared value to within the same 0.02.
- P3. The forecast with skill has a mean score above the declared value by more than 5 standard errors.

Information gain per event, probability gain at an alarm fraction of 0.2 and the area skill score must meet all
three. AUC over cells, accuracy, F1, raw RMSE (negated), and AUC and accuracy under another name or rescaled to start at zero must each miss
at least one.

**Marks for the demonstration.** On the concentrated bed, for the noisy copy: accuracy at least 0.99; AUC at least
0.90; information gain within 0.02 nats per event of zero; area skill within 0.02 of 0.5; probability gain within 0.1 of 1.

**Mark for what is committed.** Every registration, result and report on `main` passes unchanged. One that does not is
reported here and not edited.

## Decision

1. **`validate-prereg` refuses a named bad metric wherever one is published**, with the reason, the citation and what to
   use instead:
   - in a registration's hypothesis, scoring rule, failure criterion, stated effect or judging rule. A mention is
     enough, even a denial; a denial goes in a YAML comment. The scoring path makes the same check, so nothing is
     computed;
   - as a key or a short label, at any depth, in `experiments/*/result.json`, `reports/replay/`, `reports/challenger/` and
     `reports/protocol/`;
   - with a value, in any Markdown file under `reports/`. A paragraph with a doi may quote a published value.
2. **A new registration fixes its metric in a field, not in prose.** An `alarm_run` or `rate_run` block already does,
   because the scorer is then code. Without one, `primary_metric` must name one of three metrics, or `no_skill_claim`.
   The result must repeat it. The ten registrations frozen before this are listed by name and stay valid.
3. **A metric joins that list by behaviour.** Its implementation has to pass `rupture.scoring.metric_probe` under the
   marks above. `validate-alarm` runs the probe on every member.
4. **A missing baseline is refused**: a `reference_baseline` that says only none, chance, a constant or a uniform rate,
   and an alarm result scored against a uniform reference. An alarm result may hold the scorer's own fields only.
5. The field is optional in the schema and no file under `contracts/` changes.

## What the probe showed (SYNTHETIC)

Means over 400 catalogues on the concentrated bed. The noisy copy has no skill. Every demonstration mark was met.

| Metric | Noisy copy | Empty map | Forecast with skill | Outcome |
|---|---|---|---|---|
| Accuracy over cells | 0.995 | 0.995 | 0.995 | refused: P1, P2, P3 |
| AUC over cells | 0.901 | 0.500 | 0.935 | refused: P1, P2 |
| Information gain per event, nats | −0.006 | −∞ | +0.449 | accepted |
| Area skill score (0.5 is none) | 0.500 | 0.500 | 0.703 | accepted |
| Probability gain at 0.2 (1 is none) | 1.004 | 1.000 | 2.384 | accepted |

Raw RMSE, and AUC and accuracy renamed and rescaled to start at zero, were refused too. **F1 failed for another reason
than the one expected**: with events this rare it gives zero to every forecast here, the skilled one included (P3). It
does not look excellent on these beds; it says nothing.

**One failure on the way.** The first version of the probability gain took the first alarm to cover 0.2. A perfect map
has two values, so that alarm was the whole region, the gain was 1, and the probe refused it. The function now
credits tied cells in proportion, as the area skill score does. No mark was changed. The operational scorer is untouched.

**Everything committed passes**: ten registrations, their results and all reports, 396 published files read, none edited.
The unregistered draft `experiments/_drafts/gnss-precursor-stack` would be refused if registered as written: it has no
`primary_metric`, and a mean moment against quiet windows is not on the list. Its scorer would have to be built and probed first.

## What still gets through

- **A renamed metric in a report.** Files are read by name. `cell_concordance: 0.98` in a challenger report, or a sentence
  saying "right in 98 % of places", passes. Only alarm results and the primary metric are closed lists.
- **A false label.** A registration without a run block may declare `information_gain_per_event` and its author may write
  another number under that name. The gate checks the word. Only the run blocks tie a metric to code.
- **A difference from the baseline's own score**, such as "accuracy minus the baseline's accuracy". It is zero for the
  baseline by construction, so the probe need not catch it.
- **`no_skill_claim` with a report that claims skill anyway**, and a doi placed in a paragraph to exempt it.
- **A weak but named baseline.** "Smoothed seismicity" is accepted as a reference; ADR-0059 is still a reviewer's job.
- **Precision, recall and hit rate**, which RESEARCH_LANDSCAPE § 5 allows beside a proper score. Nothing checks that one is there.
- **Anything outside those files**: README, `RELEASE_STATUS.md`, `docs/`, figures, a pull request.
- The probe's catalogues are independent Poisson draws. It tests a metric's reward, not its error rate under clustering
  (ADR-0082).

## Consequences

- "Accuracy" cannot be used as an ordinary word in the checked fields of a registration. That is the price of a check that is not
  clever.
- MAE and RMSE stay refused by name for every arm, as in ADR-0055. An inter-event-time study that wants one against a clock baseline
  (track T7) has to add its scorer to the list.
