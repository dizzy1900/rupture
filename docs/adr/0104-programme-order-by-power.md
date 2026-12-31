# ADR-0104: The programme is ordered by what can be detected, and a claim needs an exact test or stays a description

- **Status:** proposed. It registers nothing, runs nothing and changes no accepted record
- **Date:** 2026-12-31 (UTC)
- **Review:** [PROGRAMME_REVIEW](../PROGRAMME_REVIEW.md), whose first page is written for a reader who is not a statistician
- **Follows:** [ADR-0082](0082-inference-under-clustering.md) (intervals suspended), [ADR-0099](0099-judging-spatial-comparisons.md), [ADR-0101](0101-gate-chain-and-adaptive-comparators.md), [ADR-0102](0102-t5-on-whole-sequences.md)
- **Evidence:** [`programme_power.json`](../evidence/programme_power.json) from [`programme_power.py`](../evidence/programme_power.py); [plan](../../experiments/_programme-review/plan.md), committed before both. **Arithmetic on committed counts and published values; no earthquake row was read**

## Context

The roadmap was ordered before anybody worked out what each track could detect. Results of 2026-12-31 showed that several planned experiments could not have found what they look for.
A review asked the same question of every track and of the ideas without one: the largest plausible effect, the independent cases that exist, and the smallest effect a fair test finds four times in five.

## Finding

**No line of work on real earthquakes is a go today.** Each fails in one of three ways: the plausible effect is below the detectable one, no test has a shown error rate, or a count, a person or a published result is missing.
Building the foundations first was right. That stage has done its job as a gate.

## Decision proposed

1. **The verdicts** of PROGRAMME_REVIEW § 2 are adopted: T1's replays as evidence, T6 and T7 as forecasts and T5's per-earthquake filter **stop**; T2, T3, T4, T8 and T9 **wait**, each for a named thing; T5's adapting to each sequence is **only a description**.
2. **Exact test, or description.** While the intervals of ADR-0082 are suspended, a claim on real data rests on a test that is exact by construction, with its assumptions checked, or it is reported as a description without a verdict.
3. **Power comes first.** A new experiment states its plausible effect with a source, its independent cases and its detectable effect before any code is written for it. Foundation work names the experiment that needs it, and that experiment is a go.
4. **The next three, in order:** T5's check on SYNTHETIC catalogues; whether the waveform index of Lippiello et al. (2025) can be checked on unseen earthquakes, by reading and then counting; T5's measurement on 1990 to 1998, only after the first and by a separate yes.
5. ADR-0097's first fit stays unapproved until the first of these has ended.

Accepting this record approves none of the three experiments and no reading of earthquakes.

## Consequences

- Most code and records stay as they are. The as-of layer stays in use as a control against leaks.
- The roadmap's text is unchanged; dated notes point here. Its success criteria for T1, T5, T6 and T7 would need the owner's edit.
- For some time the project may publish no score on real earthquakes. That is the price of not publishing ones that cannot be read.
- A stopped line reopens by a new record when a published effect or a count of cases crosses the detectable column.

## Alternatives considered

- **Keep the present order.** Scored lowest of three by an independent agent: its next steps end in a description expected to say "yes, a little".
- **Largest claimed effect first.** The waveform index leads it. Its paper, read afterwards, does not say how many foreshocks its authors left out or why, so a count has to come before any test.
- **Nothing on real data at all.** Close to what is proposed. We keep one count and one conditional measurement, because each costs little and could change the order.

## Limits

The verdicts rest on published effects, which tend to shrink, and on counts that are sometimes guesses; the review marks which. "Detectable" is a best case for tests that mostly do not exist.
Two of the five marks on the arithmetic failed (M1, a rounded input; M5, two figures that a second program did not confirm, since corrected) and are reported as failed. Some inputs come from reserved periods (PROGRAMME_REVIEW § 7). The final order was changed after the judging, by the review's author. No seismologist, geodesist or statistician has read it.
