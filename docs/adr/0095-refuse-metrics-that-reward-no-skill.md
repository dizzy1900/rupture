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

1. **`validate-prereg` refuses a bad metric by name in three places**, with the reason and what to use instead:
   - in a registration's hypothesis, scoring rule, failure criterion, data vintage, stated effect or judging rule. A mention is
     enough, even a denial; a denial goes in a YAML comment. The scoring path makes the same check, so nothing is
     computed;
   - as a key, or a label of up to 80 characters, at any depth, in `experiments/*/result.json` and any JSON under `reports/`. One
     committed file is exempt for one name: `COMPLETENESS_FIELD.json` gives the mean absolute error of an estimated Mc;
   - beside a number, in any Markdown under `reports/`, read by paragraph, table or list item with its heading. A paragraph
     with a doi may quote a published value.
2. **A new registration fixes its metric in a field, not in prose.** An `alarm_run` or `rate_run` block already does,
   because the scorer is then code. Without one, `primary_metric` must name one of three metrics, or `no_skill_claim`.
   The result must repeat it. The ten registrations frozen before this are listed by name and stay valid.
3. **A metric joins that list by behaviour.** The form of it in `rupture.scoring.metric_probe` has to pass under the marks
   above, and `validate-alarm` runs the probe on every member. Information gain and area skill call the functions that
   publish them. The probability gain does not: the scorer divides the same two shares at a declared footprint.
4. **A missing baseline is refused**: a `reference_baseline` that says only none, chance, a constant or a uniform rate
   (unless the registration claims no skill), and an alarm result scored against a uniform reference. An alarm result may hold the scorer's own fields only,
   unless its registration claims no skill.
5. The field is optional in the schema and no file under `contracts/` changes.

## What the probe showed (SYNTHETIC)

Means over 400 catalogues on the concentrated bed. The noisy copy has no skill. Every demonstration mark was met.

| Metric | Noisy copy | Empty map | Forecast with skill | Outcome |
|---|---|---|---|---|
| Accuracy over cells | 0.995 | 0.995 | 0.995 | refused: P1, P2 |
| AUC over cells | 0.901 | 0.500 | 0.935 | refused: P1, P2 |
| Information gain per event, nats | −0.006 | −∞ | +0.449 | accepted |
| Area skill score (0.5 is none) | 0.500 | 0.500 | 0.703 | accepted |
| Probability gain at 0.2 (1 is none) | 1.004 | 1.000 | 2.384 | accepted |

Accuracy meets P3 only because its declared no-skill value, 0.5, is so low. Declare the 0.995 it gives the baseline and P3
fails instead. Raw RMSE declared at 0 is refused because a perfect forecast scores no more than that, a precondition of the
marks; declared at the baseline's own score it fails P3. AUC and accuracy renamed and rescaled to start at zero, were refused too. **F1 failed for another reason
than the one expected**: with events this rare it gives zero to every forecast here, the skilled one included (P3). It
does not look excellent on these beds; it says nothing.

**One failure on the way.** The first version of the probability gain took the first alarm to cover 0.2. A perfect map
has two values, so that alarm was the whole region, the gain was 1, and the probe refused it. The function now
credits tied cells in proportion, as the area skill score does. No mark was changed. The operational scorer is untouched.

**Everything committed passes**: ten registrations, their results and all reports, 668 published files read, none edited.
The unregistered draft `experiments/_drafts/gnss-precursor-stack` would be refused if registered as written: it has no
`primary_metric`, and a mean moment against quiet windows is not on the list. Its scorer would have to be built and probed first.

## What still gets through

- **A renamed or unlisted metric, or an unlisted way to say "random split", in a report or in a registration's prose.** Both are read by name, and the list of spellings is finite. A bare `F1` in a
  report is taken for the forecast layer except as a JSON key. `cell_concordance: 0.98` in a challenger report, or a sentence
  saying "right in 98 % of places", passes. Only alarm results and the primary metric are closed lists.
- **A false label.** A registration without a run block may declare `information_gain_per_event` and its author may write
  another number under that name. The gate checks the word. Only the run blocks tie a metric to code.
- **A difference from the baseline's own score**, such as "accuracy minus the baseline's accuracy". It is zero for the
  baseline by construction, so the probe need not catch it.
- **A Markdown value away from its metric's name**: in a later paragraph, such as one that begins "It was".
- **`no_skill_claim` with a report that claims skill anyway**, and a doi placed in a paragraph to exempt it.
- **A missing baseline in words the check does not know.** It is a finite list of words too.
- **A weak but named baseline.** "Smoothed seismicity" is accepted as a reference; ADR-0059 is still a reviewer's job.
- **Precision, recall and hit rate**, which RESEARCH_LANDSCAPE § 5 allows beside a proper score. Nothing checks that one is there.
- **Anything outside those files**: README, `RELEASE_STATUS.md`, `docs/`, figures, a pull request.
- The probe's catalogues are independent Poisson draws. It tests a metric's reward, not its error rate under clustering
  (ADR-0082).

## Consequences

- Some honest sentences are refused. "Accuracy" is no longer an ordinary word in a registration's checked fields, and in a
  report "location accuracy of 0.1 degrees", "Mc recovered with a mean absolute error of 0.08" and "no AUC is reported; the gain
  is 0.11" all fail. Say "error", or put the denial in a paragraph without a number.
- MAE and RMSE stay refused by name for every arm, as in ADR-0055. An inter-event-time study that wants one against a clock baseline
  (track T7) has to add its scorer to the list.

## Alternatives considered

- **A list of names alone.** Rejected as the only defence: it is what a rename defeats. Kept for files, where there is no function to run.
- **Recompute every published number from its metric's function.** The real fix for a false label. Not done: challenger and protocol
  reports do not keep the forecast grids it needs.
- **Allow a refused metric when the baseline's value stands beside it.** Honest, and how the AUC of DeVries et al. was answered
  (Mignan & Broccardo 2019). Rejected here because ADR-0055 decision 6 bars the metric outright.
- **Close the field names of every report.** Better than names, and larger: each report format would need a model.

## Review

An independent review of the first version found that an alarm result escaped the closed fields when its registration declared
`primary_metric`, that an ordinary Markdown table of AUC passed, that common abbreviations and most of `reports/` were not
read, and that eleven of twelve deliberate weakenings of the rule left the tests green. Each was fixed and has a test. A second pass found
that the fixes refused a "random alarm set on held-out windows" and let a bare F1 into a registration; those are fixed and tested too. No
mark changed.
