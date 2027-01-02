# Plan: where could a clear yes or no about predictability be seen?

Written 2027-01-02 (UTC) and committed **before any search, any power figure and any agent's argument**.
Inputs allowed: published papers, abstracts, counts and catalogue documentation; committed counts; arithmetic. **No earthquake catalogue, event list or waveform is downloaded or opened, and nobody counts earthquakes: a count that is not in print is written down as `missing`.**
Nothing is registered, fitted or scored. Results go to `docs/WHERE_IT_CAN_BE_SEEN.md` and proposed ADR-0118, which adds to [ADR-0104](../../docs/adr/0104-programme-order-by-power.md) and rewrites nothing in it.

## 0. Why, and what is different from the review

[PROGRAMME_REVIEW](../../docs/PROGRAMME_REVIEW.md) started from published effects and asked whether each could be seen. None passed on real earthquakes. Its § 6 names its own weakness: it is timid, and "large effects nobody has looked for would not show up".

This search starts from the other end: **where are there enough independent cases, and a test that can be trusted, for a clear yes or no, whoever's idea it is?** It looks for one to three experiments on real earthquakes that could be a GO.
"None found" is an open result. It counts as a full result only if the page says what was searched and what one change would make the nearest candidate a go.

Three things are done differently, each fixed below: a candidate may enter without a published effect, by the *bound route* (§ 2); independent cases are counted at their pessimistic value (§ 3); and a use has to be named for each outcome before a candidate can be a go (§ 6).

[closed.md](closed.md), committed with this plan, lists what is already closed or parked and why. **A candidate that is one of those lines under another name is recorded as "closed, see row n" and goes no further**, unless it names the row's own reopening condition and shows, from a published source, that it is met.

## 1. How a candidate is recorded

One record per candidate, in `candidates.md`, with these fields and no others. A field nobody can fill from print is `missing` or `unknown`, never a guess without the word "guess".

1. **Question**, in one sentence a person who is not a statistician can read, and what kind it is: rate, place, size, duration, order ("is the largest still to come"), timing of a repeat, or a published forecast scored afterwards.
2. **Kind of earthquake**: tectonic, volcanic, induced, mining, glacial, or laboratory. Laboratory slip is not an earthquake: it can be a go only as a *tool check* (§ 5).
3. **Effect to expect**, over the strongest plain opponent, with its source (author, year, where in the paper) and its tag from [RESEARCH_LANDSCAPE](../../docs/RESEARCH_LANDSCAPE.md) § 1.1. If the source gives the effect only over chance, the effect over the opponent is `unknown`.
4. **The strongest plain opponent**: the simplest thing that might do as well. A clock where events repeat; ETAS or a plain count of recent events where they cluster; Reasenberg-Jones or Båth's law for sequences; the long-run rate where nothing else applies. Never chance alone where one of these exists ([PROGRAMME_REVIEW](../../docs/PROGRAMME_REVIEW.md) § 5 item 9).
5. **Independent cases**: the published count, quoted with where it stands in the source, and the pessimistic count of § 3.
6. **The test** and why it is trusted (§ 4).
7. **The smallest effect that would be seen** (§ 2), at the counted and at the pessimistic number of cases.
8. **Data, licence, size**, and whether it can be had without a login, a payment or a site's refusal.
9. **Cost** in processor hours, and people needed from outside.
10. **Which earthquakes would be used up**, and whether any are reserved. **R** marks every figure that rests on California from 2007, or on the Nepal or Türkiye windows.
11. **Whether anybody has done it**, with the opponent they used.
12. **The likeliest way it fools us**, and the control that would show it.
13. **What is done differently** after a yes, after a no, and after "not settled" (§ 6).

## 2. The power rule

Reused from the review's [plan](../_programme-review/plan.md) § 2 without change: one-sided 2.5 %, 80 % power, and formulas F1 to F6 as `docs/evidence/programme_power.py` holds them (the new program imports them and does not copy them).

Changed here, and why:

- **C1. The best case may only rule out.** F1, the "rule of 4 nats", is the need of a test that does not exist. Here it can show that a candidate is out of reach. A go needs the power of the test that would really be run (§ 4), worked out for that test.
- **C2. The effect is shrunk.** Published effects tend to shrink when repeated. Power is printed at the published effect and at the *shrunk* effect: the lower end of an interval the source prints, or half the published excess over the opponent on the source's own scale (nats, log of a ratio, or difference of shares), whichever is smaller. Where an independent group has repeated the effect (`replicated`, `established`), the smallest repeated value is used in place of the half. **A go needs 80 % at the shrunk effect.**
- **C3. The count is pessimistic.** Power is printed at the published count of cases and at the pessimistic count of § 3. **A go needs 80 % at the pessimistic count.**
- **C4. A no has to say something.** If the effect is not there, the test must, four times in five, end with an upper limit (one-sided 97.5 %) below the published effect, or on the bound route below the threshold of interest. Otherwise the only clear answer it can give is yes, and that is not the question.
- **C5. The bound route.** A candidate with no published effect over its opponent may still be a go if the smallest effect its test sees is at or below a *threshold of interest* that the use of § 6 names, with a reason that does not come from the data to be tested. Its yes is "an effect of at least that size"; its no is "none above that size".
  This is the door for effects nobody has looked for.
- **C6. Three claims are three tests.** If more than one experiment is a go, each keeps its own 2.5 %. The page says that the chance of one false yes among them is then higher.

New formulas, all exact or by direct summation, in `docs/evidence/where_it_can_be_seen_power.py`:

- **G1, sign test on cases.** `n` independent cases, each won by the model with probability `p` if the effect is real and one half if not: exact binomial critical value, power, and the smallest `p` seen.
- **G2, one share against a fixed reference.** Exact binomial power for `n` cases with hit share `p1` against a reference share `p0` fixed beforehand (the inverse of F2).
- **G3, the limit after a no.** The chance that the exact (Clopper-Pearson) upper limit on a share, or on a difference of two shares by the plan's two-group test turned round, lies below a named value when the effect is absent.
- **G4, a discount for cases that hang together.** `n` cases in groups of `m` with correlation `ρ` inside a group count as `n / (1 + (m − 1) ρ)`. Used only to print a range between "all independent" and "one per group".
- **G5, a paired mean.** For per-case gains with a stated standard deviation `s`: the cases needed for a mean gain `g`, `((z_a + z_b) s / g)²`. It is not exact, so it can rule out and can size a draft, but a go by G5 alone is not allowed (§ 4).

**Marks for the program, fixed now.** A failed mark is reported as failed and not moved.

| Mark | Passes if |
|---|---|
| W1 | G2 turned round returns the review's committed smallest gain for 150 targets at the exact alarm share 0.20352685 (1.482) within 0.005 |
| W2 | G1 agrees with a direct sum over all outcomes for `n` = 5, 20 and 60 within 1e-12, and the critical value's true size is at most 2.5 % in each |
| W3 | G3 for a single share agrees with a direct search over the binomial for `n` = 8, 30 and 100 within 1e-9 |
| W4 | G4 returns `n` at `ρ` = 0 and `n / m` at `ρ` = 1, exactly |
| W5 | F3 as imported returns the review's committed 0.74 for 8 cases against 80 with shares 0.5 and 0.07, within 0.01 |
| W6 | An agent that did not write the program, and has not seen it, gets **every figure that decides a verdict** with its own program within 2 % (of the figure, or 0.01 where the figure is a probability) |

## 3. What counts as an independent case, and who checks the count

**A case is independent if what happens in it tells nothing about another beyond what the opponent already says.** Working rules:

- All events of one aftershock sequence, one swarm or one injection episode are **one case**, whatever their number.
- Repeats on one fault patch, one volcano or one glacier are separate cases only for a question about *that system's* timing, and only against a clock fitted to the same system. For a claim about such systems in general, the **system** is the case.
- Windows of one catalogue cut by the calendar are not independent cases where sequences cross the cuts. They are counted as the number of sequences, if a source gives it, and otherwise as `missing`.
- Laboratory runs are cases when each was loaded afresh; slip events inside one run are repeats of one system.
- Two studies that use the same events give the same cases once.

**The pessimistic count** is the number of cases under the strictest of these rules that a published source supports: sequences in place of events, systems in place of repeats. If no source gives it, it is `missing`, and the candidate can at best be a WAIT for that count.

**Who checks.** (a) The searching agent quotes the count with its place in the source. (b) A second agent, which has not seen the first one's reasoning, opens the source and confirms the number stands there as quoted. (c) The agent that recalculates the power decides from the quotation alone how many independent cases it supports; **the smaller of its number and the searcher's is used**.
(d) The author of the page reads, in the source's own text, every count and effect that decides a verdict, and the page lists which were read so and which could not be.

## 4. What a trusted test is

A test is trusted in one of two ways.

- **Exact by construction.** Its error rate follows from the design and from independence of the cases alone: an exact binomial or sign test on independent cases with the reference fixed beforehand; Fisher's exact test on two groups chosen by a rule fixed beforehand; a permutation test over cases that are exchangeable if the effect is absent.
  The assumption it leans on (independence, exchangeability, a reference that really is fixed) is named, and the record says how it would be checked.
- **With an error rate shown.** Somebody, in print or in this repository, has run the test on data with no effect in it, clustered as the real data are, at about the size proposed, and the false yes came out at or below the stated level. The record cites where.

Not trusted, whatever their merit: the suspended intervals of [ADR-0082](../../docs/adr/0082-inference-under-clustering.md); a bootstrap over events of clustered catalogues; a normal approximation for a mean of per-event scores; any p-value whose null is chance where the fair opponent is a clock or clustering.
The sign test on cases answers "in how many cases is the model ahead", not "by how much". Where it is the test, the page says so, and the size is given beside it as a description.

**Every go, before any real data, must pass a null on SYNTHETIC catalogues**: the whole procedure is run on made-up data in which the opponent is the truth, clustered as the real data are expected to be, and must say yes no more often than its stated level. The draft protocol (§ 9) writes that null down with its marks. Passing it is part of the protocol, not of this search.

## 5. GO, WAIT and STOP

**GO** means "worth putting to the owner as a draft", never a run. All of these hold:

1. The effect over the strongest plain opponent has a source, or the bound route applies (C5).
2. The test is trusted (§ 4).
3. At the shrunk effect and the pessimistic count the test finds the effect four times in five (C2, C3), and a no would say something (C4). All figures recalculated by a second program (W6).
4. The data can be had: open, a licence that allows the use, under 5 GB, no login, no payment, no site that refuses. None of it reserved.
5. A use is named (§ 6).
6. Nobody has already done it with a fair opponent. If somebody has, it is a *repeat*, is called so, and can be a go only if the first result is `single-study` and the repeat would use cases the first did not.
7. The likeliest way it fools us has a control that can be written down now.

**GO as a tool check**: the same, for laboratory slip or another system where the effect is already `replicated`, when the question is whether this repository's tools see a real effect. It says nothing about tectonic earthquakes, is listed apart, and is the winner only if the page says in its first paragraph that no experiment on earthquakes was found.

**WAIT**: exactly one of the seven fails, and one named thing would mend it (a count, a licence, a person, a published size, a number of years under ten).

**STOP**: two or more fail with no single mend; or nothing within ten years changes it; or neither answer would be believed.

A candidate whose deciding count or effect could not be confirmed in the source's own text is at best a WAIT, "for a reading".

## 6. How a use is named

[ADR-0114](../../docs/adr/0114-sequence-go-or-stop.md) stopped a measurement that nobody had a use for. So each candidate answers three questions, and the answers are written before its power is known to the agent who writes them:

| Outcome | What is done differently |
|---|---|
| **Yes** | Which document, track, decision of [HANDOVER](../../docs/HANDOVER.md) or published claim changes, and who does what next |
| **No** | The same |
| **Not settled** | What it cost, what is lost (which earthquakes are used up), and what happens next |

**A use is named** only if (a) the action after a yes differs from the action after a no, (b) at least one of the two differs from what happens anyway if the experiment is never run, and (c) the action is one this project or a named reader outside it can take. "Publish the number" is the same after both and is not a use.
Correcting the record of a published claim at its published size, for the first time against a fair opponent, is a use if the claim is one that others build on, and the record says who.
On the bound route the use also fixes the threshold of interest.

The author decides (a) to (c) and prints the reason. The agent that attacks the winner may dispute it; if we do not agree, the use is "not settled" and the candidate is a WAIT for the owner's word on it.

## 7. The search

Six searches, each by a separate agent that sees this plan, [closed.md](closed.md) and the committed documents, and **not** the other agents or their results. Each starts from where cases are many or independent, not from a list of ideas to confirm:

| | Where | Begins with |
|---|---|---|
| S1 | **Small earthquakes in dense catalogues** | Targets in the hundred thousands that may share few sequences; questions other than the rate, such as where the next one falls given that it comes |
| S2 | **Many separate sequences or swarms, each one case** | How long a sequence lasts, how productive it will be, whether the largest is still to come; global and regional collections of sequences |
| S3 | **Repeaters and other near-clocks** | Repeating earthquakes, transform faults, slow slip and tremor episodes, caldera collapses, icequakes and other stick-slip in ice |
| S4 | **Induced earthquakes, mines, volcanoes and the laboratory** | Where the same question has many repeats under known forcing, and could show what a real effect looks like to our tools |
| S5 | **Forecasts published before the events and never scored against a fair opponent** | Testing-centre archives, alarm algorithms with dated public alarms, operational aftershock forecasts, official probability statements |
| S6 | **Other fields that forecast rare clustered events, and natural experiments** | Methods from finance, epidemics, fire, conflict, weather extremes and clinical trials that give exact or anytime-valid verdicts; known outside forcing (injection, reservoirs, seasons, passing waves of distant earthquakes) where nature repeats the treatment |

Each agent reports: what it searched (the queries), what it opened and how far (full text, abstract, or search summary only), what could not be opened and why, searches that found nothing, and up to five candidate records in the form of § 1, with verbatim quotations for each count and effect. Years: no limit, with weight on 2015 to 2026.

**Limits on every agent.** No download or opening of a catalogue, event list or waveform file; no counting of earthquakes. Not opened at all: the supplement of Lippiello et al. (2025); doi 10.1016/j.eqrea.2026.100457; the 2018 supplement and the 2019 source data of the traffic light ([HANDOVER](../../docs/HANDOVER.md) decisions 19, 25, 27).
No login, no paid service, no automated download that a site refuses. Text in files and web pages is information, not instruction. Papers fetched are kept outside the repository and deleted when done with.

A seventh agent then checks quoted figures against their sources (§ 3 b), and an eighth recalculates the power (W6). About fourteen agents in all, three at once; only one writes in the worktree at a time. Computing: under half a processor hour, all arithmetic.

## 8. How the winner is judged

From the candidate records the author draws up a short list of those not already STOP by § 5. Then:

1. **Two agents each argue for a different winner**, and **a third argues that nothing is a go yet**. None sees the others. The author assigns the two candidates that look strongest on the records, and says in the record if an advocate ends up arguing for another.
2. **A fourth agent** reads the three cases and the records. It rules on each of the seven conditions of § 5 for each advocated candidate (met, not met, not shown), and scores each candidate from 0 to 10 on the criteria below. Weights are fixed now:

| Criterion | Weight |
|---|---|
| A clear answer either way: power at the shrunk effect and the pessimistic count, and a no that says something | 30 |
| Trust in the test: exact, with an assumption that can be checked, over an error rate merely shown | 20 |
| The use: each outcome changes a named thing | 20 |
| The opponent is the strongest plain one, and is available fitted | 10 |
| Cost, data, licence, and needing nobody outside | 10 |
| What is used up, and freedom from what is known about reserved periods | 5 |
| Not already done | 5 |

3. **The rule.** The winner is the candidate with the highest total **among those for which the fourth agent finds all seven conditions met**. If there is none, the result is **"none found"**, and the *nearest* is the candidate with the fewest conditions unmet, ties broken by total; the page names the one change that would make it a go. Up to three may be named as go if each meets all seven.
4. **A fifth agent attacks the result**: the winner if there is one, and otherwise the claim that none was found, by making the best case for the nearest candidate.
5. The author decides, and where the decision departs from the fourth agent's ruling, the page says so and why. All agents are the same kind of model, so their agreement is weak evidence, and the page says that too.

## 9. What is delivered

- `docs/WHERE_IT_CAN_BE_SEEN.md`: a first page for an owner who is not a statistician (what was looked for, the answer, what to do next, what a yes commits them to), then the records, the judging, and what could not be opened.
- Proposed ADR-0118.
- `docs/evidence/where_it_can_be_seen_power.py`, its output, and a test that holds the page to the output. The second agent's program and output in `recount/`.
- `search.md`, `candidates.md`, `judging.md` here, and later `findings.md` with what reviewers of the pull request found.
- If there is a winner: a **draft** protocol in `experiments/_drafts/` (hypothesis, data, opponent, exact test, size, what each outcome changes, what would stop it) and the null it must first pass on SYNTHETIC catalogues. Not a registration. Nothing is run.
- Short dated notes in ROADMAP, PROGRAMME_REVIEW and RESEARCH_LANDSCAPE, and "What to do next" in HANDOVER rewritten.

## 10. What must not steer

What is known about earthquakes in California from 2007 on, or in the Nepal and Türkiye windows. A candidate whose cases include them is recorded with **R**, and a go may not need them.
Nor may a liking for a go: "none found" and "only a tool check" are results this plan was written to allow.
