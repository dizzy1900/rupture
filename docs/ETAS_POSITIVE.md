# ETAS-positive: does counting only record-breaking aftershocks give a sounder fit?

**Status: accepted 2027-01-02 with [ADR-0107](adr/0107-positive-targets.md). Everything here is SYNTHETIC**: catalogues drawn from laws we chose. No real earthquake was read, fitted or scored.
**The published method could not be read.** We tested our own construction from its authors' open abstracts. A failure here is a failure of our reading, not evidence against theirs.

## For the owner: one page

**The problem.** After a large earthquake the network misses small ones. A fit that does not know this gets the aftershock law wrong. Our remedies so far are told a *completeness curve*, a guess of how large an event had to be to be recorded.

**The idea.** If the network caught an earthquake, it would also have caught a larger one just after it. So count only those, and no curve is needed. In the abstracts of van der Elst & Hainzl (2026), each earthquake opens an interval that ends at the next larger one.
We tried that (**P2**) and a simpler form, which counts an earthquake if it is larger than the one just before it (**P1**).

**Does it hold up?** Half of it does.

- **The counting is right, if detection is sharp and the same everywhere.** That is so by construction, and our programs confirm it. Where detection differed from place to place, about 1 in 90 of the events that should count was missing, and the fit shifted. Real networks do differ from place to place.
- **The other half stays broken.** Missed earthquakes also had aftershocks, and the method gives those to the recorded ones. P1 reads about a tenth too many direct aftershocks. Shown every earthquake, missed ones too, the same fit was between 4 % too few and 1 % too many.

**Is it better than ETAS-I when the curve is wrong?** Not reliably, by rules fixed before the run.

- *Curve too low by 0.3:* P1 is less biased than ETAS-I in one world of three, more biased in one, mixed in one. P2 is less biased in one and mixed in two. The rule asked for less biased in two and more biased in none. Neither forecast better in any world, and both forecast a little worse in the world where they were less biased.
- *Curve too high by 0.3:* mixed in all three worlds; in two of them both read the number of direct aftershocks worse. But their forecasts are much better, by 0.05 to 0.20 nats an event, because ETAS-I throws recorded earthquakes away.

**But ETAS-I is no longer the one to beat.** [ADR-0103](adr/0103-fitted-etas-i-and-missing-events.md) found that plain ETAS, *if its fit is told the curve*, forecasts better than ETAS-I. Told exactly the right curve, which no real user has, it also forecasts better than P1 in all three worlds, by 0.007 to 0.015 nats an event (P2: 0.014 to 0.028).
That is a small lead. For P1 it lies inside the ±0.02 our design calls irrelevant in two worlds, and is not settled in the third. And it is a lead in the forecast only: **this plain ETAS has about the same bias**.

*After the run, and outside the plan,* we compared with plain ETAS told a curve that is wrong by 0.3, in two of the three worlds. It was never found the worse one. **The third world was not tried.** It is the one where a low curve hurt ETAS-I most, so there the answer could differ.

**Against plain ETAS that is *not* told any curve,** P1 forecasts better in all three worlds, by 0.014 to 0.058 nats an event (clearly relevant in one), and is less biased in two (mixed in the third). But that plain ETAS takes the catalogue as complete. The usual remedy, fitting only above a higher magnitude, was not tried, so this is no win over common practice.

**Our advice: leave it out of the first real fit.** By the plan's rule both forms are *dropped in favour of ETAS-I*: they should neither replace it nor stand beside it. The way of counting remains usable as a check that needs no curve.

**What you have to decide.**

1. **Accept [ADR-0107](adr/0107-positive-targets.md)?** It changes nothing in the first fit's protocol (ADR-0097). **Decided 2027-01-02: yes.**
2. **Would you open the paper?** [doi 10.1785/0120260082](https://doi.org/10.1785/0120260082) is marked open access, but its site refuses our requests. Four questions in § 7 decide whether our reading is theirs. If it is not, this test has to be repeated.

---

## 1. What was fitted

Two plain ETAS models are in play, and which one is meant decides most answers. ADR-0103 calls **N** "E0c".

| Name | Events counted | Events that trigger | Needs a curve? |
|---|---|---|---|
| **N**, plain ETAS *not told* the curve | all recorded | all recorded | no |
| **E0**, plain ETAS *told* the curve | above the curve | all recorded | yes |
| **E1**, this project's recorded-event form of ETAS-I (ADR-0078), not the published method | above the curve | above the curve, weighted for missed ones | yes |
| **E1 low / E1 high** | as E1, with a curve 0.3 below / above the truth | the same | a wrong one |
| **P1** | larger than the last recorded event | all recorded | **no** |
| **P2**, closest to the authors' abstracts | each event once for every earlier event whose next larger one it is | all recorded | **no** |
| **P1w / P1w low** | as P1 | as E1 / as E1 low | for the sources only |
| **PW**, as `mc="positive"` in the pinned `etas` package: another estimator | as P1 | P1's events only, weighted | no |
| **P1 true** | as P1 | every event, missed ones too. Impossible on real data | no |

Worlds: **A** is ADR-0073's parameters (`α`/`β` = 0.43). **P** is near published Californian exponents (`α`/`β` = 0.41, branching ratio 0.95). **B** is A with `α`/`β` = 0.9. **A0** and **B0** have nothing missing. In **S** an event is hidden only by others within 50 km.
Each catalogue is fitted on 1,200 days and scored one step ahead on the next 600. Of all events 14 % (A), 19 % (P) and 37 % (B) go missing. There are 30 catalogues each of A, P and B, 12 each of A0 and B0, 16 of S.
[The plan](../experiments/_etas-positive/plan.md) was committed before the code, and amended once, before any counted catalogue was drawn. **When it was amended, the direction of P1's bias was roughly known**, from reviewers' trial fits on other catalogues; the amendment changed the rules for *replace* and *stand beside*. The run took 2.34 processor hours and finished.

## 2. Is the construction right? All five marks passed

| Mark | Found |
|---|---|
| V1, no event above the last recorded one is missing in A, P and B | 0 of 51,978. A check of the code: the simulator guarantees it |
| V2, the score is centred on the true law if no parent is missed | expected over observed 1.003, 0.987 and 0.988 for P1 (limit 3 standard errors, largest 1.3); largest of 54 slopes 3.4 standard errors, limit 4 |
| V3, the same where nothing is missing | passed; largest slope 2.2 |
| V4, agrees with a separately written slow program | to 1e-6, as tests |
| V5, fits succeed | 0 of 1,077 failed; 75 of 75 second starts ended in the same place |

## 3. Bias

Mean error, fitted less true, with its 95 % interval over catalogues. *`ln n100`* is the log of the direct aftershocks expected within 100 days: +0.10 means about 10 % too many.
Unmarked: *recovered* (interval within ±0.10). **?** open. **✗** biased (interval outside ±0.10). PW and P1 true ran on 12 catalogues a world.

| | A: `α` | A: `ln n100` | P: `α` | P: `ln n100` | B: `α` | B: `ln n100` |
|---|---|---|---|---|---|---|
| N | −0.33 [−0.36, −0.29] ✗ | −0.13 [−0.15, −0.11] ✗ | −0.27 [−0.30, −0.24] ✗ | −0.08 [−0.10, −0.07] | −0.55 [−0.62, −0.49] ✗ | −0.55 [−0.58, −0.51] ✗ |
| E0 | +0.11 [+0.08, +0.14] ? | +0.06 [+0.05, +0.08] | +0.14 [+0.12, +0.17] ✗ | +0.10 [+0.08, +0.12] ? | +0.06 [+0.02, +0.10] | +0.10 [+0.05, +0.14] ? |
| E1 | +0.08 [+0.06, +0.11] ? | +0.01 [0.00, +0.03] | +0.11 [+0.08, +0.14] ? | +0.02 [+0.01, +0.03] | +0.04 [0.00, +0.07] | +0.04 [0.00, +0.08] |
| E1 low | −0.06 [−0.09, −0.03] | −0.06 [−0.08, −0.04] | −0.02 [−0.05, +0.01] | −0.04 [−0.05, −0.02] | −0.14 [−0.17, −0.11] ✗ | −0.24 [−0.27, −0.20] ✗ |
| E1 high | +0.11 [+0.08, +0.14] ? | +0.02 [0.00, +0.04] | +0.14 [+0.10, +0.18] ? | +0.02 [0.00, +0.04] | +0.05 [+0.02, +0.09] | +0.07 [+0.03, +0.12] ? |
| P1 | +0.14 [+0.09, +0.19] ? | +0.09 [+0.06, +0.11] ? | +0.12 [+0.06, +0.19] ? | +0.11 [+0.08, +0.14] ? | +0.03 [−0.03, +0.09] | +0.09 [+0.03, +0.15] ? |
| P2 | +0.15 [+0.08, +0.22] ? | +0.09 [+0.06, +0.12] ? | +0.08 [+0.02, +0.14] ? | +0.11 [+0.08, +0.14] ? | +0.01 [−0.07, +0.08] | +0.06 [−0.03, +0.14] ? |
| P1w | +0.10 [+0.05, +0.15] ? | +0.03 [+0.01, +0.06] | +0.08 [+0.02, +0.14] ? | +0.03 [0.00, +0.06] | 0.00 [−0.06, +0.07] | +0.03 [−0.03, +0.10] |
| P1w low | +0.11 [+0.06, +0.15] ? | +0.06 [+0.04, +0.09] | +0.09 [+0.03, +0.15] ? | +0.07 [+0.04, +0.10] ? | +0.01 [−0.05, +0.07] | +0.05 [−0.01, +0.12] ? |
| PW | +0.15 [+0.07, +0.24] ? | +0.01 [−0.06, +0.07] | +0.15 [0.00, +0.30] ? | +0.07 [+0.02, +0.12] ? | +0.09 [−0.03, +0.21] ? | +0.15 [+0.02, +0.29] ? |
| P1 true | −0.04 [−0.16, +0.05] ? | +0.01 [−0.02, +0.04] | −0.02 [−0.13, +0.09] ? | +0.01 [−0.04, +0.05] | −0.04 [−0.14, +0.05] ? | −0.04 [−0.14, +0.06] ? |

The background rate was recovered by every fit but two: PW has it too high, by +0.27 (A), +0.37 (P) and +0.09 (B) in the log; E1 high is open in P, at +0.06.

**Whose mean errors are smaller?** The plan's mark Q: *less biased* needs two of the three parameters better and none worse.
*Mixed or open* can still hold one clear difference: P1 reads `ln n100` worse than E1 in P, than E0 in A, and than E1 high in A and P; P2 has less bias in `α` than E0 in P.

| | A | P | B |
|---|---|---|---|
| P1 against N | less biased | mixed or open | less biased |
| P1 against E0 | mixed or open | mixed or open | mixed or open |
| P1 against E1 | more biased | mixed or open | mixed or open |
| P1 against E1 low | mixed or open | more biased | less biased |
| P1 against E1 high | mixed or open | mixed or open | mixed or open |
| P2 against N | less biased | mixed or open | less biased |
| P2 against E0 | mixed or open | mixed or open | mixed or open |
| P2 against E1 | mixed or open | mixed or open | mixed or open |
| P2 against E1 low | mixed or open | mixed or open | less biased |
| P2 against E1 high | mixed or open | mixed or open | mixed or open |
| P1w against E1 | mixed or open | mixed or open | mixed or open |
| P1w low against E1 low | mixed or open | mixed or open | less biased |

- **Missed parents carry the bias.** P1 less P1 true, on the same 12 catalogues (computed after the run): `α` +0.13, +0.16 and +0.10, `ln n100` +0.08, +0.11 and +0.14 in A, P and B, each about 7 standard errors or more from zero. E0 uses the same recorded sources and has about the same bias.
- **Correcting for them needs the curve again.** P1w, with the right curve for its sources, has less bias in `ln n100` than P1 (+0.03 in each world). With the curve too low it was *less biased* than E1 low in one world. Two were needed: **not shown to help**.
  Against P1 itself, even the low curve reduced the bias in two worlds of three. It did not improve the forecast.
- **E1 low does well in A and P by luck, as far as we can tell.** Too low a curve pushes `α` down; something pushes it up by about 0.1 in E0, E1 and P1 alike. In B the first is larger and it shows.
- **Precision.** P1 counts 314 to 404 events a catalogue, and P2 the equivalent of 203 to 263. The spread of `α` between catalogues is for P1 1.7 to 2.1 times that of E1. With nothing missing, neither fit is *biased* by the ±0.10 rule, though 4 of their 12 intervals are wide enough to stay *open*.
- **`β` needs no curve:** it came out at 2.34 ± 0.02 (A, truth 2.30), 2.31 ± 0.02 (P, 2.32) and 2.31 ± 0.02 (B, 2.30). In A0 it is 2.35 ± 0.01, which looks high with nothing missing. A reviewer's 600 independent draws put the formula's own bias at 0.3 % and the error expected of 12 catalogues at 0.024, so this is about 2 standard errors and may be chance.
- **Bounds.** Many fits end on a bound: in A 15 of 30 for P1, 10 for E1, 12 for E0; in B 12, 13 and 13; in P 6, 8 and 8. In A and B the floor of `d` is the true value, so `d` can err one way only. A reviewer left those catalogues out: P1 and P2 would still be dropped.

## 4. Forecasts on the later span

Nats an event, all models on the same events (those above the right curve), each with its own sources. The design calls a difference relevant beyond ±0.02.
By that rule P1's loss to E0 is *not* relevant in A and P and open in B; its gain over N is not relevant in A, open in P and relevant in B; its gain over E1 high is relevant in all three.

| | A | P | B |
|---|---|---|---|
| P1 over N | +0.0143 [+0.0089, +0.0195] | +0.0225 [+0.0155, +0.0295] | +0.0578 [+0.0383, +0.0803] |
| P1 over E0 | −0.0074 [−0.0106, −0.0045] | −0.0090 [−0.0146, −0.0044] | −0.0145 [−0.0204, −0.0085] |
| P1 over E1 | −0.0032 [−0.0061, −0.0005] | +0.0027 [−0.0069, +0.0117] | −0.0134 [−0.0202, −0.0067] |
| P1 over E1 low | −0.0027 [−0.0058, +0.0002] | +0.0030 [−0.0045, +0.0099] | −0.0067 [−0.0127, −0.0009] |
| P1 over E1 high | +0.1840 [+0.1096, +0.2758] | +0.1977 [+0.1450, +0.2565] | +0.0620 [+0.0361, +0.0921] |
| P2 over N | +0.0077 [+0.0015, +0.0134] | +0.0144 [+0.0063, +0.0226] | +0.0449 [+0.0234, +0.0681] |
| P2 over E0 | −0.0140 [−0.0201, −0.0089] | −0.0171 [−0.0246, −0.0102] | −0.0275 [−0.0377, −0.0179] |
| P2 over E1 | −0.0098 [−0.0151, −0.0054] | −0.0054 [−0.0161, +0.0050] | −0.0264 [−0.0376, −0.0158] |
| P2 over E1 low | −0.0093 [−0.0142, −0.0049] | −0.0050 [−0.0136, +0.0030] | −0.0197 [−0.0300, −0.0099] |
| P2 over E1 high | +0.1774 [+0.1046, +0.2677] | +0.1897 [+0.1369, +0.2486] | +0.0490 [+0.0213, +0.0809] |
| E1 over E0 | −0.0042 [−0.0067, −0.0018] | −0.0117 [−0.0181, −0.0059] | −0.0011 [−0.0030, +0.0007] |
| E1 high over E1 | −0.1872 [−0.2775, −0.1138] | −0.1951 [−0.2525, −0.1434] | −0.0754 [−0.1046, −0.0500] |

Counted instead on events larger than the last recorded one, which needs no curve, no sign changes among the differences that were resolved on both.
**The large numbers belong to E1 high, not to P1.** E1 high drops recorded events under its curve, as ADR-0103 found. E0 keeps them.

### After the run: plain ETAS told a *wrong* curve

Not in the plan. The declared run has E0 with the right curve only, which no user has. ADR-0103 stored fits of E0 with the two wrong curves on 25 of the same catalogues of A and of P; we only scored them.

| | A: bias | A: nats an event | P: bias | P: nats an event |
|---|---|---|---|---|
| P1 against E0 low | more biased | −0.0044 [−0.0081, −0.0009] | more biased | −0.0026 [−0.0088, +0.0026] |
| P1 against E0 high | mixed or open | −0.0068 [−0.0102, −0.0037] | mixed or open | −0.0082 [−0.0140, −0.0035] |
| P2 against E0 low | more biased | −0.0107 [−0.0173, −0.0050] | more biased | −0.0118 [−0.0202, −0.0042] |
| P2 against E0 high | mixed or open | −0.0132 [−0.0201, −0.0074] | mixed or open | −0.0173 [−0.0254, −0.0100] |

P2 against E0 low in P is borderline: its verdict changes with the resampling seed in 7 of 40. E0 low is less biased than E0 with the *right* curve, so here too two errors probably cancel, as for E1 low in § 3. Its lead in bias should not be expected elsewhere.

So no case was found, in A or P, where the positive fit beats plain ETAS told a curve that is 0.3 wrong. **World B was not tried**, and there ETAS-I with a low curve did badly. That is the gap in this answer. Nor was a curve tried that is wrong by more than 0.3, or wrong in shape.

## 5. When detection differs from place to place

The method assumes that whatever hid a small event hid everything of its size, everywhere. In S that fails: 114 of 10,281 events above the last recorded one were missing (1.1 %). The plan's first version set a warning at 1 %; the amendment only describes the share.
On the same events, P1's `ln n100` moved by −0.042 (4.5 standard errors) and its `α` by −0.061 (2.99, just under the limit of 3); P2's `ln n100` by −0.036 (3.4). By the plan's rule **this harms the method**. The move happened to run against its bias, so its errors in `α` and `ln n100` are smaller in S than in A. That is two errors cancelling, and no merit.
E1 did not move, because it applied A's curve everywhere. It paid for that in the forecast: P1 beat it by 0.108 [0.042, 0.199] nats an event, probably again because E1 throws recorded events away. Plain ETAS told a curve was not fitted in S.

## 6. What was expected, and what came

Written before the run: P1's `α` and `n100` too high by 0.1 to 0.2 in A and P (**mostly came**, at the low end: 0.09 to 0.14); P1 no sounder than E1 with the right curve (**came**); E1 low less sound than E1 (B; A only just, the verdict changes with the resampling seed; **not P**); the forecast hardly moves (**came** against E1 in A and P, open in B; **wrong** against E1 high, and against N in B);
PW biased even where nothing is missing (**not tested**: the amendment took PW out of those worlds).

## 7. What this does not show

- **Whether the published method works.** Four things to look for in the paper: does an event that ends several intervals count several times? Do the other recorded events still trigger? How large is the margin above the last event? Is anything done about undetected parents?
- **Anything about real earthquakes.** Three sets of parameters, one sharp law of detection with the right shape, an even background, no location or magnitude errors, and about 900 recorded events a fit.
  Real detection is gradual: some events below the curve are recorded. Every margin here was one magnitude bin.
- **Size.** The first real fit has 23,170 targets. Precision will improve there and the bias from missed parents need not. That was not tested.
- **Independence.** E0, E1 and the positive fits share one scoring engine. It was checked against the slow program.

## 8. Repeating it

```bash
uv run python -m rupture.pipelines.etas_positive run --work data/interim/etas-positive        # 2.3 processor hours
uv run python -m rupture.pipelines.etas_positive_judge --work data/interim/etas-positive --out docs/evidence/etas_positive.json
uv run python -m rupture.pipelines.etas_positive_followup --work data/interim/etas-positive --fitted-recovery data/interim/fitted-recovery --out docs/evidence/etas_positive_followup.json
```

The third command reads the fits of ADR-0103, one file a catalogue, which are not in git: its run has to be repeated first.

Evidence: [`etas_positive.json`](evidence/etas_positive.json), with every catalogue's fits and scores, and [`etas_positive_followup.json`](evidence/etas_positive_followup.json) for the comparison made afterwards.
Background: [what could be read](../experiments/_etas-positive/sources.md), [the derivation](../experiments/_etas-positive/derivation.md).
