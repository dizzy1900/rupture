# ADR-0116: The forecast ledger judges place only, counts as disclosed only what follows in the chain, and lets a registration say what quitting means

- **Status:** proposed
- **Date:** 2027-01-01 (UTC)
- **Amends:** [ADR-0081](0081-prospective-forecast-ledger.md), decision items 2, 3, 7, 8, 11 and 13, its section "The score", and the first two points of "What is still weak". Everything else in it stands, and **the ledger stays off**
- **Related:** [ADR-0064](0064-data-vintage-and-the-second-clock.md), [ADR-0072](0072-comcat-stored-history-as-a-vintage.md)
- **Results:** [LEDGER_WEAKNESSES](../LEDGER_WEAKNESSES.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_ledger-weaknesses/plan.md), committed before the fixes, [its review](../../experiments/_ledger-weaknesses/plan-review.md), [what was built otherwise](../../experiments/_ledger-weaknesses/amendment-2027-01-01.md) and [the recalculation](../../experiments/_ledger-weaknesses/recalculation.md); [evidence](../evidence/ledger_weaknesses.json)
- **What has run:** attacks on SYNTHETIC rehearsal ledgers, a calculation on SYNTHETIC magnitudes and scores, and the rehearsals of ADR-0081 on committed fixtures again. No real earthquake row was read beyond those fixtures; no ledger has ever been registered, so the rule could still change.

## Context

ADR-0081 named two faults to be settled before any launch. Both were first written as tests that succeed against the old rule (commit `b9147a4` and the one after it).

1. The verifier counted every file in `chain/` as disclosed. An operator could hide a second version of a forecast and, when it was found out, drop it in as a stray file. A reading with `--before N` then showed "supported".
2. The score covered magnitude bins of any registered width. A copy of the reference that knew only how magnitudes are rounded won practically always at widths of 0.01 and 0.02 with mb or Mw given to one decimal. At the usual 0.1, with mb, it won 3.6 % of the time over 33 region-months and 7.6 % over 108, where the error budget is 3.0 %.

## Decision proposed

1. **Disclosed means: in the unbroken run from entry 1, without a fault of form.** A logged entry that is not disclosed voids every reading, shortened ones too. Other files in `chain/` are named, whether logged or not; exact copies of an entry and hidden files of other programs are harmless.
2. **A shortened page says what it is not:** the entries left out by kind, the stray files, how the whole ledger reads and each verdict there. A left-out second forecast costs its month, and a scoring that goes on in the left-out part is not called stopped.
3. **A void hides no loss.** The void page names each claim that had been lost before the fault, and always says of the others that this cannot be told. It never says that one had been won.
4. **Entries have a closed list of fields, with checked values,** and forecasts only for registered regions and models. Free texts stay free.
5. **The score is space only:** the log ratio of the two normalised forecasts summed over all magnitudes, in the cells of the target events. The score with magnitude bins is still printed, and decides nothing.
6. **New constants of the rule:** cells of 0.1 degrees; under the `strict` magnitude policy a floor of at least 4.08, the lowest Mw to which both mb and Ms are converted; at most 108 region-months in a claim; a month is won only above 0.00001 nats. The even share of every cell, a constant already, is now checked.
7. **A score without a proof of time loses its month** once the log holds it or it is overdue. Before, taking one token away turned a printed loss into "undecided".
8. **A registration may state `stop_before_look`:** `"undecided"`, which is the default and today's reading, or `"not supported"`. It covers closing, replacing and falling silent, also when the empty months are scored afterwards and the count is not reached. A cohort has left when its last two months or more have no forecast sealed in time; one missed month at the end is a loss and no stop. The page prints the choice and what it means. **Advised: make "not supported" the only reading. The owner decides.**
9. **A claim that fails only because the checker brought no certificate or no listing** reads "not checked", not "not supported". One that waits only for a token not yet overdue reads "not judged yet".
10. **The contents of the ledger's directory that were tried no longer hang or crash the verifier:** dead links, folders, pipes, ill-typed fields. Each size in a registration has a limit, though together they can still ask for days of work: 600 slots, 100 claims, 100 models, 20 regions, 500,000 cells, no region twice in a claim. A large payload can still need much memory.

The rule at this commit has sha256 `683f2fd732bbdeb0d3848c3edc8f1adc3d06f1c6aa993b592e3972ecb445c38c`.

## Why space only, and not fixed bins with a control

The alternative was bins of 0.1 and, for every rival, a control with the challenger's own magnitudes. Against such a control the magnitudes cancel, so it is the space-only score, asked beside the old one. It can only refuse more forecasters, and every claim it refuses in addition had passed on space. This was settled by argument before any number.

The price: **the ledger can no longer test a claim about magnitudes.** With a true b of 0.8 against a reference of 1.0 the old rule supported such a forecaster at most 0.4 % of the time within 108 region-months; with 1.2 at most 11 %; with 1.5, 25 % at 33 and 92 % at 108 (the last two calculated after the judging run). M would reward this skill no more than S does. A forecaster better in space loses nothing when magnitudes are equal, and gains when its own law of magnitudes is a little wrong.

## Consequences

- The planning figures of ADR-0081 (section "How long until it can say anything") rest on committed months scored with magnitude bins. They were not recomputed and are a guide only.
- The rehearsals were run again with this rule. ADR-0081 has a dated note with what changed.
- **The price of advising "not supported" for every stop:** a repair of the rule during a term needs a new registration, so it costs every running claim or waits for the end.
- **Not closed:** a depth range or a magnitude scale that leaves out earthquakes in one place more than in another, which a copy won with in every month of a SYNTHETIC test; a magnitude threshold that differs from place to place by more than about 0.1 to 0.3, depending on the number of months; places rounded more coarsely than a cell, or not evenly into it; a wrong or weak reference; and the rest of ADR-0081's list. See [LEDGER_WEAKNESSES](../LEDGER_WEAKNESSES.md) § 5.
- Attacks tried after the fixes, and what they found, are in its § 6. None of this shows that the ledger is safe.
