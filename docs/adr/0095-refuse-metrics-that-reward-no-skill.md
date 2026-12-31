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
