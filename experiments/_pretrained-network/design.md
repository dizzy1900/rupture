# What was tried before the freeze (SYNTHETIC)

Everything here was looked at on catalogues of the training range only. No network, prior or setting was run on a judged world.

**Designs of the network: four.** (1) A reader that only averages. (2) The same, with sixteen laws to compare the events with, and the table also trained without the reacting part, because the first let the reacting part cover for a bad table. (3) A second and third look at the same events, to correct the table cell by cell. (4) The one used: the reader first guesses six numbers of a law (ETAS, and a delay that may grow with size), corrects them three times, and then may leave that law cell by cell.
Designs 1 to 3 lost 0.014 to 0.020 nats to the truth on plain laws with 500 to 1,100 events, where fitted ETAS lost about 0.005 in the two dozen looked at. Design 4 lost 0.010 after three minutes of training.
**So the network holds the form of ETAS, and of laws like *clock*, in its make.** The plan's short description (§ 2) did not say so. It has 172,805 numbers, not about 50,000.

**Training: one run**, 10,000 steps, 328 million events (corrected after the result: this said 128), 1.3 processor hours. Nothing was chosen after it but the settings of (a) and (c).

**The plain models:** sizes of the mixtures by the density of 100 further laws; number of draws by speed at equal score. **One departure from the plan, before the freeze:** `adaptive-prior` stands on the average law of `form-prior`, not on the most probable one, because that scored higher with few events (+0.003 ± 0.001 at 125). It makes the opponent stronger.

**A look at where things stood** (40 validation catalogues a cell, mean above fitted ETAS, nats an event):

| Laws | Events | `etas-prior` | `form-prior` | `adaptive-prior` | (b) | (b) less `etas-prior` |
|---|---|---|---|---|---|---|
| plain ETAS | 125 | 0.0239 | 0.0232 | 0.0088 | 0.0220 | −0.0019 ± 0.0006 |
| plain ETAS | 500 | 0.0016 | 0.0013 | −0.0006 | −0.0002 | −0.0018 ± 0.0005 |
| plain ETAS | 2,000 | 0.0003 | 0.0001 | 0.0000 | −0.0008 | −0.0012 ± 0.0004 |
| whole range | 125 | 0.0464 | 0.0531 | 0.0316 | 0.0598 | +0.0134 ± 0.0038 |
| whole range | 500 | 0.0046 | 0.0084 | 0.0125 | 0.0188 | +0.0142 ± 0.0044 |

So inside the range, where the plain models cannot say all that is true, (b) was ahead of all three before any judged world was seen; and where ETAS is true it pays 0.001 to 0.002.

**Settings of (a) and (c)** ([settings.json](settings.json)): six for each, 12 validation catalogues at 125, 500 and 2,000 events. The penalty made no difference to the choice. (c) was best with the smallest steps at every size. (a) was best with the smallest at 125 and 500 and the largest at 2,000, so it is given the best for each size.
**(a) is a poor fit all the same:** 0.015, 0.019 and 0.003 nats *below* fitted ETAS there. Steps of 0.01, or up to 80 steps, did not help at 2,000; smaller steps (0.0001, 0.00003) were much worse at 125 and 500. It is a weak yardstick, which is why "earlier" also has to beat `learned` and `adaptive`.

## The attack on the code, before the freeze

An agent that wrote none of it found twelve things and no leak. What was done:

- **A plain opponent was missing.** (b) averages over laws *and* reacts; `form-prior` only averages and `adaptive-prior` only reacts, so (b) could win by adding two things plain models already do. **Added: `reacting-prior`**, every draw of the law with every strength of the reaction, in one posterior, with the same prior file and nothing tuned. It is now the fourth model (b) must clearly beat to be "more than being told". **This departs from the plan, makes the bar higher, and was settled before any judged world was run.** On the same catalogues of the whole range (24 at 125 events, 16 at 500), (b) was 0.0071 ± 0.0032 and 0.0063 ± 0.0035 above `form-prior`, and 0.0040 ± 0.0017 and 0.0030 ± 0.0016 above `reacting-prior`: about half of the lead goes.
- **A failed answer** was filled in only for the first model of a pair; one failed opponent in 200 could undo a win. Now every label is filled in both ways of the plan before any difference is taken. If `etas`, `etas-best` or the truth fails there is no verdict.
- **A refused model** kept its verdicts. Now it gets none and is nobody's opponent.
- **Hashes:** the older practice files the models stand on are now under hash A. The blind file is checked against its pushed hash before it is used. The run refuses code the amendment does not name, and no judged world runs before the freeze is committed.
- **The plan's answers** (section 5) are now worked out by the program, in the plan's words, and tested on made tables. Verdicts are refused while catalogues are missing.
- P4's ranks and verdict are in the program. Its networks (a) and (c) run on the first 30 of its 200 catalogues, for time.
- Left as it is: (a) is a weak yardstick (above).

What a failed answer scores, harm in few catalogues, and the rest are in [pretrained_run.py](../../src/rupture/pipelines/pretrained_run.py), tested in `tests/unit/pipelines/test_pretrained_run.py`.
