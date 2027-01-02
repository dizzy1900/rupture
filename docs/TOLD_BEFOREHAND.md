# One plain model told beforehand: a stronger opponent than fitted ETAS? And does it know when it was told wrong?

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** Written 2027-01-02 with proposed [ADR-0117](adr/0117-told-beforehand.md). [Plan](../experiments/_told-beforehand/plan.md), committed before the model's code; [three sealed worlds](../experiments/_told-beforehand/sealed/README.md), their hashes pushed before the model's code and opened after the pushed freeze; [what was settled before the freeze, and every departure from the plan](../experiments/_told-beforehand/design.md); [the one amendment](../experiments/_told-beforehand/amendment.md), before the judged run; [a note on its two starts](../experiments/_told-beforehand/run-note.md); [evidence](evidence/told_beforehand.json). It follows [PRETRAINED_NETWORK](PRETRAINED_NETWORK.md) (ADR-0113).

## 1. One page for the owner

**The question.** Every model here is scored against ETAS, the ordinary aftershock model. Where a region gives few earthquakes, fitted ETAS is a weak opponent: its numbers are badly determined, and a newcomer can look good for beating a poor fit. ADR-0113 found that what saves events is telling a model beforehand which laws are likely. So: can **one readable model, told beforehand,** (1) be a stronger opponent than fitted ETAS when events are few, (2) lose nothing that matters when what it was told is wrong, and (3) say so when its assumptions do not fit?

**The answer, on made-up catalogues and in time only: yes to the first, but the models we already had do as much. No to the second. No to the third.**

**In five lines**

- Told right and with few events, the model beats fitted ETAS: by 0.030, 0.021 and 0.014 nats an event with 125, 250 and 500 events.
- With 125 and 250 events most of that needs no telling. An ETAS that is told no range and averages over everything that fits gets most of it, and so at 125 events does an ETAS that is simply fitted again as it reads. The plain told models we already had do as well as this one.
- Told wrong, it was not found worse than fitted ETAS. Against that generic ETAS it lost 0.003 to 0.005 in four of six laws and led in the other two.
- Its warning was silent in 41 of the 44 catalogues where it lost most, and went off mainly where the model was doing well.
- Advice: accept ADR-0117 (no told model is a comparator for a real region yet), do not develop this model, and consider a plan for a fairer ETAS opponent when events are few.

The model, `told`, is ETAS with three additions that can each be switched off (each event's own productivity, delays that grow with size, events that go missing after large ones) and a second copy of itself that doubts what it was told and sounds a warning. Scores are in nats an event: 0.01 is about 1 % more probability for each event. Each figure is a mean over catalogues in which no single catalogue may count for more than 0.1, because a few terrible fits of ETAS otherwise carry the mean.

**1. How much being told beforehand gains**

| Events to start from | 125 | 250 | 500 | 1,000 | 2,000 |
|---|---|---|---|---|---|
| **Laws from the range it was told** (*home*): over fitted ETAS | **+0.030** | **+0.021** | **+0.014** | +0.011 | **+0.013** |
| the same in a typical catalogue (the median) | +0.021 | +0.014 | +0.007 | +0.005 | +0.006 |
| it was ahead in | 70 of 80 | 71 of 80 | 61 of 80 | 23 of 30 | 24 of 30 |
| over fitted ETAS with a mild, generic penalty | **+0.020** | **+0.017** | **+0.014** | **+0.011** | **+0.013** |
| over ETAS told only a wide box (`etas-wide`) | +0.008 | **+0.009** | **+0.009** | +0.010 | +0.013 |
| **ETAS exactly right** (*nothing*): over fitted ETAS | **+0.014** | **+0.010** | **+0.005** | +0.000 | +0.000 |
| over penalised ETAS | +0.005 | +0.004 | +0.003 | +0.000 | +0.000 |
| over `etas-wide` | −0.001 | −0.001 | −0.000 | −0.000 | −0.000 |

Bold: "better" by the rule fixed beforehand, which asks for a clear mean **and** a clear majority of catalogues. At 125 events in *home* the plain mean gain over fitted ETAS is 0.073, and five of the 80 catalogues make two thirds of it; the typical catalogue gains 0.021. The rule for the first answer asks about 125, 250 and 500 events only, so "up to 500" is not a measured end: at 2,000 events the model is still better, and at 1,000 it misses "better" by one catalogue.

- **Against fitted ETAS and against penalised ETAS it was never found worse**, in any of 43 cells, and it was better in 29 and 28 of them. In the three practice worlds with a planted pattern it was better than both at every size.
- **With 125 and 250 events most of that is not knowledge.** `etas-wide` is told no range: it averages over every ETAS that fits, under one wide law, and goes on reading. (Its wide law was drawn around the told range, so it is not told nothing.) Where ETAS is right, `told` is level with it at every size, and is not "better" than penalised ETAS at any size. So there the whole gain over fitted ETAS is a cure for bad fits. In *home* `etas-wide` alone gains 0.024 of the model's 0.030 at 125 events, 0.013 of 0.021 at 250 and 0.006 of 0.014 at 500: most of it with 125 and 250 events, less than half from 500 on. What `told` keeps over `etas-wide` in *home*, 0.008 to 0.013, comes from its three parts, which *home* has and ETAS cannot express. **The numbers it was told added 0.004 at 125 events and 0.002 at 250, neither clearly, and 0.001 or less from 500 on.**
- **Much of it is also only that fitted ETAS stands still.** In the practice ground fitted ETAS is fitted once and then held while 500 test events pass; `told` goes on reading. After the result a reviewer scored two simple rivals on the same judged catalogues ([§ 8](#8-who-attacked-it-and-what-changed)). ETAS that is told nothing and is simply fitted again after every 50 events got 0.018 of the model's 0.029 at 125 events in *home*, and 0.013 of its 0.015 where ETAS is right (40 catalogues each). Compared directly, the model was 0.017 ± 0.004 ahead of it in *home* (in 33 of 40 catalogues) and 0.003 ± 0.001 where ETAS is right. At 500 events it was run on 14 catalogues only and got 0.002 of 0.008, which settles nothing. A fifty-line ETAS pulled towards the middle of the told range and fitted again every 50 events got 0.027, 0.011 and 0.008 of the model's 0.030, 0.021 and 0.014 in *home*. The model stayed 0.006 to 0.009 ahead of that rival in *home*, and level with it where ETAS is right.
- **The models we already had do as much.** In *home* `told` was not clearly above the best earlier told model at any size (+0.000 to +0.004 over `reacting-prior`, +0.001 to +0.003 over the fifth plain model), and it was level with the network of ADR-0113 (within 0.001 at every size).
- **The one thing it added: it can say that events are missing.** In the *missing* world it is better than every earlier plain model at 125, 250 and 500 events (by 0.004 to 0.014), the fifth one included, and ahead of the network by 0.002 to 0.004 ("better" at 125 and 500 events, in the mean only at 250). ADR-0113 left the network in the lead there because no plain model could say it. One can now.

**2. What being told wrong costs.** Six laws outside what it was told: three that its author knew and three sealed ones, at 125, 250 and 500 events (eighteen cells; the larger sizes were cut for the time).

- **Against fitted ETAS: no loss that matters was found in 17 of the 18 cells.** In the other one a loss of up to 0.0034 is not excluded, just over the line of 0.003.
- **Against `etas-wide`: a loss in 8 of the 18 cells**, of 0.003 to 0.005, in four of the six laws (the two plain ETAS laws just outside and far outside the range, and two of the sealed laws), with 125 and 250 events. With 500 events the loss in those laws was 0.001 to 0.002, clear in two of them. These are small losses: no catalogue of the eighteen cells lost more than 0.1. In those eight cells the three parts, which these laws do not have, cost 0.002 to 0.006. The told numbers cost up to 0.002 more in six of them, nothing in one, and gave 0.003 back in one.
- **In the other two laws it was ahead of `etas-wide`**: by 0.002 to 0.005 in the blind world of ADR-0113, and by 0.041 to 0.049 in the sealed law that is wrong by a lot, where events differ hugely in productivity and part A pays.
- So the answer fixed beforehand is **"no"**, because one clear loss is enough under the rule: told wrong, it was not found worse than the weak opponent and was **worse than the generic one in four of the six laws**.

**3. Silent when it should warn.**

- **Of the 720 catalogues outside the range, the model, before any hand-over, scored more than 0.01 below the better of fitted ETAS and `etas-wide` on 44. The warning was silent in 41 of those 44.**
- In the four laws where it lost to `etas-wide` the warning went off in **22 of 480** catalogues. In catalogues of its own range it goes off in 15 of 300. **No difference was found.** In the eight cells where it lost, it warned in 11 of 320.
- It went off clearly more often than at home in two laws only: the blind world of ADR-0113 (55 of 120) and one sealed law (28 of 120). **There the model had not been losing, and handing over to `etas-wide` made it worse**, by 0.004 to 0.017: in 74 of the 83 catalogues where it handed over, the model it dropped scored higher.
- The false-alarm rate was as set: 15 of 300 (5 %).
- The warning looks at whether the six numbers lie outside the range. The plan said beforehand that a law wrong in kind moves it only by accident. What was not foreseen is that laws wrong in the numbers themselves, by a little and by a lot, would hardly move it either with 500 events or fewer (in the law far outside it rose to 7 of 40 at 500 events, not clearly).

**Did any model beat it?** Not fitted ETAS, penalised ETAS or the simple adapting model, in any cell. `etas-prior`, ETAS told the same and nothing more, was clearly ahead of it in 12 of 43 cells, by 0.001 to 0.003: where ETAS is right and in four of the laws outside the range. `form-prior` and `reacting-prior` were ahead in 12 and 9 cells, `etas-wide` in 10, the network in 4 (by up to 0.022 in one sealed law, where the switch had handed over in 11 of 40 catalogues). The model without its switch (`told-soft`) was never clearly behind the model with it, and clearly ahead of it in 4 cells.

**Two checks with known answers failed by the letter**, and stand: with every part off the model equals `etas-prior` to 5 parts in a thousand million of a rate where 1 was allowed, which is the rounding of `etas-prior` itself; and one of two tests of its own intervals failed as the plan wrote it, passing in a corrected form (§ 4). Its forecasts' intervals covered what they say.

**What it does not mean.** *Made-up catalogues. This says how a method behaves. It says nothing about real earthquakes or whether they can be predicted.* The range "it was told" holds the truth in *home* by construction. Nobody knows how often a range chosen for a real region would.

**What you have to decide**

1. **Accept [ADR-0117](adr/0117-told-beforehand.md)?** It says: no model told beforehand becomes a comparator for a real region until the conditions of § 6 are met, and none is today; a gain of any told model over fitted ETAS is always shown beside the gain of an ETAS that is told no range but averages and reads on; and a model's own doubt is not taken as a safeguard until it has been shown to go off where the model loses. We advise yes.
2. **Should somebody go on with this?** We advise: not with this model. Two smaller things came out of it that would be worth a plan of their own, still on made-up catalogues: the generic `etas-wide` was never found worse than fitted ETAS here and was better in 10 of 11 worlds with 125 events and 8 of 11 with 250, and ETAS that is simply fitted again as it reads got much of the same at 125 events. Either may be a fairer opponent than an ETAS fitted once when events are few (both were built as rivals and not proposed beforehand, so this is a hypothesis, and it changes no baseline in use); and a warning would have to look at how well each part fits, not at where the numbers lie.

Nothing breaks if you do not answer. No real run is proposed.

## 2. What was compared

Scores are mean nats for each of 500 test events a catalogue, worked out as in [PRACTICE_WORLDS § 2](PRACTICE_WORLDS.md#2-score-a-model-of-your-own). All entrants are scored on the same catalogues. 1,860 catalogues in 43 cells, judged once, from seeds that nothing else used.

| Name | What it is |
|---|---|
| **`told`** | **the model that is judged.** ETAS; A, each event has a productivity of its own, which every later wait updates; B, delays grow with size; C, small events go missing after large ones; D, a second copy whose six numbers come from one wide law, with 5 % of the belief beforehand. When the second copy's share after the training events is above a threshold fixed beforehand (set so that 5 % of catalogues of the told range exceed it), it **warns and answers as `etas-wide`** |
| `told-soft` | the same without that switch: it only shifts weight to the second copy |
| `without-D`, `told-wide` | the first copy alone; the second copy alone (the parts, with numbers from the wide law) |
| `told-still` | `told-soft` that stops reading after the training events |
| `only-BC`, `only-AC`, `only-AB`, `only-A` | a part switched off, in the model without D (a [departure](../experiments/_told-beforehand/design.md): with D these four runs cost more than the rest together) |
| `etas` | fitted ETAS, the opponent in use |
| `etas-penalised` | the most probable ETAS under the wide law at half strength, the best of three strengths tried on other catalogues. **A mild, generic penalty** |
| `etas-wide` | ETAS averaged over what fits under the wide law, reading on. It knows no range. **It is not told nothing:** the box of the wide law was drawn around the told range |
| `etas-prior`, `form-prior`, `reacting-prior` | the plain models told beforehand of ADR-0113 (`adaptive-prior` was cut for the time) |
| the fifth plain model | `form-prior` with a productivity for each event ([its reviewer's program](evidence/pretrained_fifth_model.py), unchanged); at 125, 250 and 500 events |
| `pretrained` | the network of ADR-0113 |
| `adaptive` | the simple adapting model of ADR-0111 |
| `etas-best`, the truth, `centre` | limits: the best ETAS for a world, the true law, and one fixed law from the middle of the range |

**What it was told** ([plan § 2](../experiments/_told-beforehand/plan.md)): the range of ADR-0113, unchanged, from its committed file: background 0.05 to 1 event a day, 0.3 to 0.9 direct aftershocks an event, α 0.7 to 2.0, c 0.001 to 0.1 days, p 1.05 to 1.45; in half of the laws delays grow with size, in half productivity scatters between events, in half small events go missing.

**The worlds.** Told right: *home* (laws drawn from the range), and the practice worlds *nothing*, *clock*, *hidden*, *missing* of ADR-0111. Told wrong, known to the author: *near* (plain ETAS, three numbers just outside the range), *far* (ADR-0113's law far outside it), *blind* (ADR-0113's blind world: wrong in kind). **Told wrong, sealed:** three laws written by an agent that designs no model, from [a brief](../experiments/_told-beforehand/sealed-brief.md) committed with the plan. Their hashes were pushed in `5aff220`, before any code of the model; the model was frozen in `d61a391`; the files were opened after that was pushed, and each law's background rate was multiplied by a number taken from that commit's hash. In their author's words: *sealed-a*, wrong by a lot: "a few events have enormous numbers of aftershocks and most have almost none, and aftershocks come after a day or more and are soon over"; *sealed-b*, wrong in kind: "events use up a store that fills steadily: every event, and a large one far more, lowers the background rate"; *sealed-c*, wrong by a little: plain ETAS with α 2.2 and p 1.55. All three passed their check after opening and none was dropped. They were sealed by instruction and by the order of the pushes, not by a lock, and their author is the same kind of AI model as the model's author.

**Catalogues** (after the [amendment](../experiments/_told-beforehand/amendment.md), which cut by the plan's list because the time was short): *home* 80 at 125, 250 and 500 events and 30 at 1,000 and 2,000; each practice world 50 and 30; each world outside the range 40 at 125, 250 and 500 and none at the larger sizes. Runs with a part switched off and `told-still`: the first 20 catalogues, so they get no verdict and are description.

**Verdicts** ([plan § 8](../experiments/_told-beforehand/plan.md)). *Better*: clearly above in the mean (p < 0.001 in two tests, each catalogue's difference limited to ±0.1), **and** ahead in a clear majority of catalogues (sign test, p < 0.001), and a plain mean above zero. *Harm*: clearly below with a mean under −0.003, or deep losses. *Small loss*: clearly below, by less. *Mean only*, *typical only*: one leg of "better". *Level*: both 95 % limits within ±0.003. Everything else is *not settled*. With 40 catalogues "better" needs about 30 ahead, and the smallest gain that would be seen is some 0.6 of the scatter between catalogues; between two told models that is about 0.002, against fitted ETAS about 0.01.

## 3. Results

In every table: the mean of the differences limited to ±0.1, then (where given) its standard error, the median, and the number of catalogues in which the first entrant was ahead.

### 3.1 Against fitted ETAS, penalised ETAS and ETAS told only a wide box

| World | Events | Catalogues | `told` less `etas` | median | ahead | verdict | `told` less `etas-penalised` | ahead | verdict | `told` less `etas-wide` | ahead | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| *home* | 125 | 80 | +0.0303 ± 0.0034 | +0.0206 | 70 | better | +0.0204 ± 0.0032 | 62 | better | +0.0077 ± 0.0019 | 46 | mean only |
| *home* | 250 | 80 | +0.0208 ± 0.0027 | +0.0142 | 71 | better | +0.0167 ± 0.0025 | 65 | better | +0.0092 ± 0.0019 | 55 | better |
| *home* | 500 | 80 | +0.0143 ± 0.0024 | +0.0070 | 61 | better | +0.0137 ± 0.0024 | 63 | better | +0.0087 ± 0.0016 | 58 | better |
| *home* | 1,000 | 30 | +0.0114 ± 0.0028 | +0.0052 | 23 | mean only | +0.0113 ± 0.0028 | 24 | better | +0.0097 ± 0.0027 | 19 | mean only |
| *home* | 2,000 | 30 | +0.0130 ± 0.0037 | +0.0063 | 24 | better | +0.0129 ± 0.0037 | 24 | better | +0.0127 ± 0.0035 | 23 | mean only |
| *nothing* | 125 | 50 | +0.0144 ± 0.0032 | +0.0095 | 39 | better | +0.0051 ± 0.0017 | 33 | not settled | −0.0009 ± 0.0005 | 21 | not settled, level |
| *nothing* | 250 | 50 | +0.0097 ± 0.0021 | +0.0063 | 38 | better | +0.0035 ± 0.0010 | 32 | mean only | −0.0009 ± 0.0004 | 17 | not settled, level |
| *nothing* | 500 | 50 | +0.0046 ± 0.0012 | +0.0026 | 39 | better | +0.0030 ± 0.0009 | 35 | mean only | −0.0003 ± 0.0003 | 24 | not settled, level |
| *nothing* | 1,000 | 30 | +0.0003 ± 0.0004 | +0.0001 | 15 | not settled, level | +0.0002 ± 0.0004 | 16 | not settled, level | −0.0003 ± 0.0003 | 16 | not settled, level |
| *nothing* | 2,000 | 30 | +0.0001 ± 0.0002 | −0.0001 | 13 | not settled, level | +0.0000 ± 0.0002 | 14 | not settled, level | −0.0001 ± 0.0002 | 11 | not settled, level |
| *clock* | 125 | 50 | +0.0415 ± 0.0040 | +0.0326 | 50 | better | +0.0439 ± 0.0034 | 50 | better | +0.0224 ± 0.0018 | 49 | better |
| *clock* | 250 | 50 | +0.0318 ± 0.0020 | +0.0276 | 50 | better | +0.0336 ± 0.0019 | 50 | better | +0.0244 ± 0.0014 | 50 | better |
| *clock* | 500 | 50 | +0.0295 ± 0.0025 | +0.0265 | 49 | better | +0.0312 ± 0.0026 | 48 | better | +0.0266 ± 0.0021 | 47 | better |
| *clock* | 1,000 | 30 | +0.0274 ± 0.0024 | +0.0288 | 30 | better | +0.0281 ± 0.0024 | 30 | better | +0.0264 ± 0.0022 | 30 | better |
| *clock* | 2,000 | 30 | +0.0258 ± 0.0027 | +0.0238 | 30 | better | +0.0255 ± 0.0029 | 27 | better | +0.0247 ± 0.0026 | 27 | better |
| *hidden* | 125 | 50 | +0.0443 ± 0.0041 | +0.0423 | 49 | better | +0.0322 ± 0.0040 | 47 | better | +0.0117 ± 0.0016 | 43 | better |
| *hidden* | 250 | 50 | +0.0229 ± 0.0033 | +0.0156 | 46 | better | +0.0184 ± 0.0028 | 46 | better | +0.0105 ± 0.0016 | 46 | better |
| *hidden* | 500 | 50 | +0.0214 ± 0.0023 | +0.0184 | 48 | better | +0.0202 ± 0.0024 | 48 | better | +0.0140 ± 0.0015 | 48 | better |
| *hidden* | 1,000 | 30 | +0.0245 ± 0.0031 | +0.0207 | 29 | better | +0.0242 ± 0.0031 | 29 | better | +0.0206 ± 0.0023 | 29 | better |
| *hidden* | 2,000 | 30 | +0.0210 ± 0.0022 | +0.0191 | 30 | better | +0.0209 ± 0.0023 | 30 | better | +0.0195 ± 0.0021 | 30 | better |
| *missing* | 125 | 50 | +0.0267 ± 0.0039 | +0.0167 | 48 | better | +0.0170 ± 0.0032 | 44 | better | +0.0070 ± 0.0011 | 43 | better |
| *missing* | 250 | 50 | +0.0212 ± 0.0032 | +0.0160 | 44 | better | +0.0180 ± 0.0030 | 44 | better | +0.0086 ± 0.0013 | 40 | better |
| *missing* | 500 | 50 | +0.0220 ± 0.0038 | +0.0132 | 46 | better | +0.0211 ± 0.0038 | 45 | better | +0.0146 ± 0.0020 | 45 | better |
| *missing* | 1,000 | 30 | +0.0086 ± 0.0016 | +0.0078 | 25 | better | +0.0082 ± 0.0016 | 25 | better | +0.0076 ± 0.0015 | 25 | better |
| *missing* | 2,000 | 30 | +0.0111 ± 0.0016 | +0.0091 | 28 | better | +0.0110 ± 0.0016 | 28 | better | +0.0101 ± 0.0014 | 28 | better |
| *near* | 125 | 40 | +0.0101 ± 0.0032 | +0.0046 | 29 | not settled | +0.0077 ± 0.0022 | 26 | mean only | −0.0039 ± 0.0007 | 6 | harm |
| *near* | 250 | 40 | +0.0016 ± 0.0016 | +0.0007 | 21 | not settled | +0.0024 ± 0.0015 | 21 | not settled | −0.0042 ± 0.0007 | 5 | harm |
| *near* | 500 | 40 | +0.0013 ± 0.0009 | +0.0004 | 21 | not settled, level | +0.0006 ± 0.0007 | 20 | not settled, level | −0.0010 ± 0.0005 | 13 | not settled, level |
| *far* | 125 | 40 | +0.0065 ± 0.0024 | +0.0047 | 27 | not settled | +0.0098 ± 0.0020 | 32 | better | −0.0047 ± 0.0006 | 2 | harm |
| *far* | 250 | 40 | −0.0014 ± 0.0011 | −0.0017 | 17 | not settled | +0.0027 ± 0.0011 | 22 | not settled | −0.0046 ± 0.0005 | 2 | harm |
| *far* | 500 | 40 | −0.0009 ± 0.0008 | −0.0013 | 13 | not settled, level | +0.0011 ± 0.0007 | 24 | not settled, level | −0.0024 ± 0.0004 | 2 | small loss |
| *blind* | 125 | 40 | +0.0371 ± 0.0057 | +0.0287 | 36 | better | +0.0216 ± 0.0043 | 34 | better | +0.0019 ± 0.0013 | 11 | not settled |
| *blind* | 250 | 40 | +0.0210 ± 0.0044 | +0.0114 | 33 | better | +0.0199 ± 0.0044 | 35 | better | +0.0036 ± 0.0011 | 17 | not settled |
| *blind* | 500 | 40 | +0.0241 ± 0.0047 | +0.0112 | 36 | better | +0.0310 ± 0.0059 | 38 | better | +0.0047 ± 0.0014 | 19 | better |
| *sealed-a* | 125 | 40 | +0.0759 ± 0.0046 | +0.0875 | 39 | better | +0.0811 ± 0.0041 | 40 | better | +0.0411 ± 0.0048 | 31 | better |
| *sealed-a* | 250 | 40 | +0.0757 ± 0.0053 | +0.1045 | 40 | better | +0.0774 ± 0.0051 | 40 | better | +0.0486 ± 0.0063 | 30 | better |
| *sealed-a* | 500 | 40 | +0.0541 ± 0.0058 | +0.0510 | 38 | better | +0.0561 ± 0.0057 | 40 | better | +0.0414 ± 0.0060 | 28 | better |
| *sealed-b* | 125 | 40 | +0.0171 ± 0.0048 | +0.0062 | 29 | mean only | +0.0081 ± 0.0035 | 29 | not settled | −0.0046 ± 0.0007 | 7 | harm |
| *sealed-b* | 250 | 40 | +0.0051 ± 0.0029 | +0.0008 | 21 | not settled | +0.0020 ± 0.0028 | 14 | not settled | −0.0037 ± 0.0005 | 4 | harm |
| *sealed-b* | 500 | 40 | +0.0003 ± 0.0009 | −0.0008 | 17 | not settled, level | −0.0003 ± 0.0007 | 12 | not settled, level | −0.0024 ± 0.0005 | 9 | small loss |
| *sealed-c* | 125 | 40 | +0.0205 ± 0.0041 | +0.0134 | 34 | better | +0.0194 ± 0.0040 | 36 | better | −0.0032 ± 0.0007 | 7 | harm |
| *sealed-c* | 250 | 40 | +0.0079 ± 0.0031 | +0.0016 | 22 | not settled | +0.0064 ± 0.0029 | 25 | not settled | −0.0036 ± 0.0005 | 3 | harm |
| *sealed-c* | 500 | 40 | +0.0036 ± 0.0023 | −0.0001 | 20 | not settled | +0.0091 ± 0.0037 | 27 | not settled | −0.0018 ± 0.0006 | 14 | not settled, level |

What to read in it. Against fitted ETAS `told` is better wherever it was told right and events are few, and it keeps a gain at every size where the world has one of its three parts (*clock*, *hidden*, *missing*). Where the world is plain ETAS (*nothing*) the gain is gone by 1,000 events. **The column on the right is the one that says what the knowledge is worth.** `etas-wide` is level with `told` in *nothing* at every size, and ahead of it in *near*, *far*, *sealed-b* and *sealed-c*. In *blind* and *sealed-a* that column compares `told` with itself on the catalogues where the warning went off (18, 19 and 18 of 40 in *blind*; 8, 9 and 11 of 40 in *sealed-a*), which is why its median in *blind* is exactly zero.

Two things about the generic rivals themselves, which the plan did not ask for and which are description:

- `etas-wide` was better than fitted ETAS in 22 of the 43 cells, at 125 events in ten of the eleven worlds, and was clearly below it in none.
- `etas-penalised` was better than fitted ETAS in 9 cells and **did harm in 3** (*blind* at 250 and 500 events, *far* at 250). A penalty pulls towards its middle, and these laws lie far from it. Before the freeze the plan's check K8 had already found that no strength of penalty tried helps at 250 events (§ 4).

### 3.2 Against the told models we already had, and the network

| World | Events | less `etas-prior` | less `form-prior` | less `reacting-prior` | less `fifth` | less `pretrained` |
|---|---|---|---|---|---|---|
| *home* | 125 | +0.0064, 46, mean only | +0.0021, 33, not settled | +0.0003, 35, not settled, level | +0.0018, 41, not settled | −0.0005, 42, not settled, level |
| *home* | 250 | +0.0085, 49, mean only | +0.0061, 45, mean only | +0.0033, 43, not settled | +0.0026, 49, not settled | −0.0001, 39, not settled, level |
| *home* | 500 | +0.0087, 57, better | +0.0042, 39, not settled | +0.0023, 39, not settled | +0.0014, 40, not settled, level | −0.0002, 38, not settled, level |
| *home* | 1,000 | +0.0095, 20, mean only | +0.0064, 16, not settled | +0.0035, 17, not settled | not run | +0.0007, 18, not settled, level |
| *home* | 2,000 | +0.0126, 23, mean only | +0.0077, 24, typical only | +0.0036, 21, not settled | not run | +0.0004, 17, not settled, level |
| *nothing* | 125 | −0.0025, 7, small loss | −0.0017, 12, small loss, level | −0.0010, 18, not settled, level | +0.0024, 28, not settled | +0.0004, 29, not settled, level |
| *nothing* | 250 | −0.0023, 7, small loss, level | −0.0014, 12, small loss, level | −0.0012, 16, small loss, level | +0.0015, 31, not settled, level | +0.0004, 27, not settled, level |
| *nothing* | 500 | −0.0007, 20, not settled, level | −0.0007, 22, not settled, level | −0.0003, 24, not settled, level | +0.0003, 25, not settled, level | +0.0012, 29, not settled, level |
| *nothing* | 1,000 | −0.0004, 13, not settled, level | −0.0005, 14, not settled, level | −0.0002, 14, not settled, level | not run | +0.0003, 18, not settled, level |
| *nothing* | 2,000 | −0.0001, 13, not settled, level | +0.0000, 15, not settled, level | +0.0002, 18, not settled, level | not run | +0.0010, 19, not settled, level |
| *clock* | 125 | +0.0236, 49, better | −0.0020, 18, not settled | −0.0020, 13, not settled | +0.0044, 33, mean only | +0.0011, 34, not settled, level |
| *clock* | 250 | +0.0253, 50, better | −0.0020, 10, small loss, level | −0.0015, 10, small loss, level | +0.0011, 26, not settled, level | +0.0010, 27, not settled, level |
| *clock* | 500 | +0.0272, 48, better | −0.0030, 16, not settled | −0.0031, 15, not settled | −0.0018, 21, not settled | −0.0006, 28, not settled, level |
| *clock* | 1,000 | +0.0265, 30, better | −0.0008, 8, small loss, level | −0.0010, 9, small loss, level | not run | +0.0021, 21, not settled |
| *clock* | 2,000 | +0.0248, 27, better | −0.0028, 10, not settled | −0.0034, 12, not settled | not run | −0.0006, 20, not settled |
| *hidden* | 125 | +0.0099, 40, better | +0.0111, 44, better | +0.0064, 39, better | +0.0030, 24, not settled | +0.0012, 33, not settled, level |
| *hidden* | 250 | +0.0093, 45, better | +0.0099, 47, better | +0.0060, 40, better | +0.0004, 28, not settled, level | +0.0008, 28, not settled, level |
| *hidden* | 500 | +0.0138, 47, better | +0.0137, 47, better | +0.0077, 42, better | −0.0003, 18, not settled, level | +0.0015, 29, not settled, level |
| *hidden* | 1,000 | +0.0204, 29, better | +0.0204, 29, better | +0.0120, 28, better | not run | +0.0027, 23, not settled |
| *hidden* | 2,000 | +0.0196, 30, better | +0.0191, 30, better | +0.0109, 28, better | not run | +0.0023, 21, not settled |
| *missing* | 125 | +0.0055, 37, better | +0.0037, 39, better | +0.0037, 41, better | +0.0079, 43, better | +0.0023, 38, better, level |
| *missing* | 250 | +0.0076, 38, better | +0.0062, 39, better | +0.0062, 40, better | +0.0077, 47, better | +0.0023, 36, mean only |
| *missing* | 500 | +0.0141, 45, better | +0.0110, 43, better | +0.0105, 44, better | +0.0112, 44, better | +0.0041, 43, better |
| *missing* | 1,000 | +0.0073, 25, better | +0.0052, 24, better | +0.0053, 23, mean only | not run | +0.0015, 19, not settled, level |
| *missing* | 2,000 | +0.0101, 28, better | +0.0078, 29, better | +0.0076, 27, better | not run | +0.0031, 25, better |
| *near* | 125 | −0.0028, 5, small loss | −0.0021, 11, small loss, level | −0.0018, 11, small loss, level | +0.0017, 21, not settled | −0.0002, 18, not settled, level |
| *near* | 250 | −0.0029, 8, small loss | −0.0022, 7, small loss, level | −0.0018, 10, small loss, level | −0.0004, 19, not settled, level | +0.0002, 20, not settled, level |
| *near* | 500 | −0.0008, 14, not settled, level | −0.0011, 13, not settled, level | −0.0005, 16, not settled, level | +0.0001, 17, not settled, level | +0.0009, 28, not settled, level |
| *far* | 125 | −0.0025, 5, small loss | −0.0017, 7, small loss, level | −0.0012, 12, not settled, level | +0.0015, 23, not settled, level | +0.0028, 32, better |
| *far* | 250 | −0.0014, 13, small loss, level | −0.0008, 13, not settled, level | −0.0005, 18, not settled, level | +0.0015, 24, not settled, level | +0.0037, 37, better |
| *far* | 500 | +0.0007, 24, not settled, level | −0.0006, 12, not settled, level | −0.0001, 16, not settled, level | +0.0004, 25, not settled, level | +0.0053, 39, better |
| *blind* | 125 | +0.0021, 19, not settled | +0.0008, 18, not settled | −0.0034, 16, not settled | +0.0007, 21, not settled | −0.0029, 16, not settled |
| *blind* | 250 | +0.0015, 22, not settled | +0.0004, 21, not settled, level | −0.0061, 10, harm | −0.0049, 16, not settled | −0.0050, 17, not settled |
| *blind* | 500 | +0.0023, 22, not settled | +0.0005, 19, not settled, level | −0.0095, 6, harm | −0.0096, 14, not settled | −0.0091, 10, harm |
| *sealed-a* | 125 | +0.0449, 37, better | +0.0454, 37, better | −0.0053, 18, not settled | −0.0028, 24, not settled | −0.0099, 14, harm |
| *sealed-a* | 250 | +0.0505, 34, better | +0.0507, 35, better | −0.0085, 21, not settled | −0.0101, 20, not settled | −0.0175, 12, harm |
| *sealed-a* | 500 | +0.0444, 39, better | +0.0435, 39, better | −0.0125, 18, not settled | −0.0135, 22, not settled | −0.0217, 15, harm |
| *sealed-b* | 125 | −0.0031, 11, harm | −0.0023, 8, small loss | −0.0018, 12, small loss, level | +0.0080, 33, better | −0.0016, 17, not settled |
| *sealed-b* | 250 | −0.0023, 5, small loss, level | −0.0015, 9, small loss, level | −0.0013, 12, small loss, level | +0.0029, 29, not settled | −0.0002, 22, not settled, level |
| *sealed-b* | 500 | −0.0016, 15, small loss, level | −0.0006, 15, not settled, level | −0.0007, 17, not settled, level | +0.0013, 26, not settled, level | +0.0007, 29, not settled, level |
| *sealed-c* | 125 | −0.0017, 12, small loss, level | −0.0020, 9, small loss, level | −0.0015, 13, not settled, level | +0.0036, 22, not settled | +0.0031, 32, better |
| *sealed-c* | 250 | −0.0021, 8, small loss, level | −0.0016, 9, small loss, level | −0.0011, 13, not settled, level | +0.0010, 25, not settled, level | +0.0048, 32, better |
| *sealed-c* | 500 | −0.0020, 6, small loss, level | −0.0015, 10, small loss, level | −0.0009, 16, not settled, level | +0.0014, 21, not settled, level | +0.0052, 35, better |

Each entry: the mean, the number of catalogues in which `told` was ahead (of the number in § 3.1), and the verdict. The fifth plain model was run at 125, 250 and 500 events.

- **Told right, no verdict says `told` is more than the earlier models except where events go missing or productivity is hidden.** In *hidden* and *missing* it is better than `etas-prior`, `form-prior` and `reacting-prior`, because those cannot say it. Against the fifth plain model, which has part A, it is level in *hidden* and better in *missing*. Against the network it is level everywhere but *missing*.
- **Where the world has nothing to find, the plainer model wins by a little**: `etas-prior` is clearly ahead in *nothing* at 125 and 250 events, and in *near*, *far*, *sealed-b* and *sealed-c*.
- **In *blind* and *sealed-a* `reacting-prior` and the network are ahead** (by 0.003 to 0.022). Most of that is the switch: it handed over to `etas-wide` in catalogues where the model was doing well (§ 3.4). Not all of it: in *sealed-a* the network stays 0.004 to 0.005 ahead of the model without the switch.

### 3.3 What each part was worth

| World | Events | A | B | C | B and C |
|---|---|---|---|---|---|
| *home* | 125 | −0.0019, 5 | +0.0028, 13 | −0.0004, 7 | +0.0031, 11 |
| *home* | 500 | +0.0004, 8 | +0.0003, 9 | +0.0025, 10 | +0.0036, 10 |
| *nothing* | 125 | −0.0012, 3 | −0.0011, 7 | −0.0000, 8 | not run |
| *nothing* | 500 | −0.0011, 6 | +0.0002, 9 | −0.0002, 4 | not run |
| *clock* | 125 | −0.0008, 7 | +0.0198, 20 | −0.0004, 7 | +0.0257, 20 |
| *clock* | 500 | −0.0005, 8 | +0.0233, 20 | −0.0001, 10 | +0.0272, 20 |
| *hidden* | 125 | +0.0138, 18 | −0.0014, 7 | −0.0001, 6 | not run |
| *hidden* | 500 | +0.0144, 20 | +0.0005, 10 | −0.0002, 5 | not run |
| *missing* | 125 | −0.0013, 5 | −0.0009, 8 | +0.0033, 15 | +0.0070, 16 |
| *missing* | 500 | −0.0011, 4 | −0.0006, 8 | +0.0122, 19 | +0.0159, 20 |
| *near* | 125 | −0.0020, 5 | −0.0021, 5 | −0.0010, 7 | not run |
| *near* | 500 | −0.0004, 7 | +0.0006, 10 | −0.0002, 7 | not run |
| *far* | 125 | −0.0014, 6 | −0.0005, 7 | −0.0002, 10 | not run |
| *far* | 500 | −0.0007, 8 | +0.0014, 17 | −0.0002, 8 | not run |
| *blind* | 125 | +0.0036, 12 | +0.0006, 11 | +0.0004, 7 | not run |
| *blind* | 500 | +0.0102, 17 | +0.0004, 10 | +0.0002, 2 | not run |
| *sealed-a* | 125 | +0.0483, 19 | +0.0007, 12 | +0.0044, 14 | not run |
| *sealed-a* | 500 | +0.0614, 20 | +0.0058, 16 | +0.0017, 10 | not run |
| *sealed-b* | 125 | −0.0015, 5 | −0.0012, 8 | +0.0005, 10 | not run |
| *sealed-b* | 500 | −0.0005, 9 | −0.0010, 6 | −0.0004, 3 | not run |
| *sealed-c* | 125 | −0.0013, 6 | +0.0010, 13 | −0.0001, 4 | not run |
| *sealed-c* | 500 | −0.0012, 6 | −0.0011, 4 | −0.0005, 1 | not run |

The model without its second copy, less the same model with one part switched off, on the first 20 catalogues of a cell: the mean and the number of catalogues ahead. **No verdicts: 20 catalogues are too few, and the plan says so.**

- **Each part is worth something where its pattern is and about nothing elsewhere.** A: +0.014 in *hidden*, +0.048 to +0.061 in *sealed-a*. B: +0.020 to +0.023 in *clock*. C: +0.003 to +0.012 in *missing*.
- **Elsewhere a part costs about 0.001**, and the three together about 0.003 (§ 3.5). That is the loss against `etas-wide` outside the range.
- **B and C stand in for each other in part.** With both off the loss is larger than with the one that matters off: in *clock* 0.026 and 0.027 against 0.020 and 0.023 for B alone, in *missing* 0.007 and 0.016 against 0.003 and 0.012 for C alone. So a gain credited to one of them may in part be the other's, which is what is disputed for real catalogues (§ 7).
- The worth of A is mixed with the number of draws of the law (a model without A follows 160, one with A 12), a departure recorded before the freeze.

### 3.4 Reading on, the second copy, and the switch

| World | Events | reading on: `told-soft` less `told-still` | second copy: `told-soft` less `without-D` | verdict | the switch: `told` less `told-soft` | warned | verdict |
|---|---|---|---|---|---|---|---|
| *home* | 125 | +0.0078, 14 | −0.0005 | not settled, level | −0.0002 | 5 of 80 | not settled, level |
| *home* | 250 | +0.0110, 17 | −0.0000 | not settled, level | −0.0001 | 4 of 80 | not settled, level |
| *home* | 500 | not run | +0.0000 | not settled, level | −0.0001 | 2 of 80 | not settled, level |
| *home* | 1,000 | not run | −0.0000 | not settled, level | −0.0004 | 3 of 30 | not settled, level |
| *home* | 2,000 | not run | −0.0000 | not settled, level | −0.0001 | 1 of 30 | not settled, level |
| *nothing* | 125 | +0.0149, 17 | −0.0000 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *nothing* | 250 | +0.0065, 16 | +0.0000 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *nothing* | 500 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *nothing* | 1,000 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 30 | not settled, level |
| *nothing* | 2,000 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 30 | not settled, level |
| *clock* | 125 | +0.0156, 16 | +0.0000 | not settled, level | −0.0005 | 1 of 50 | not settled, level |
| *clock* | 250 | +0.0067, 16 | +0.0001 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *clock* | 500 | not run | +0.0005 | not settled, level | −0.0023 | 3 of 50 | not settled |
| *clock* | 1,000 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 30 | not settled, level |
| *clock* | 2,000 | not run | −0.0000 | not settled, level | −0.0025 | 3 of 30 | not settled |
| *hidden* | 125 | +0.0149, 16 | +0.0000 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *hidden* | 250 | +0.0115, 16 | +0.0000 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *hidden* | 500 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *hidden* | 1,000 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 30 | not settled, level |
| *hidden* | 2,000 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 30 | not settled, level |
| *missing* | 125 | +0.0129, 16 | −0.0000 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *missing* | 250 | +0.0035, 14 | −0.0000 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *missing* | 500 | not run | −0.0000 | not settled, level | +0.0000 | 0 of 50 | not settled, level |
| *missing* | 1,000 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 30 | not settled, level |
| *missing* | 2,000 | not run | −0.0000 | not settled, level | +0.0000 | 0 of 30 | not settled, level |
| *near* | 125 | not run | +0.0000 | mean only, level | +0.0000 | 0 of 40 | not settled, level |
| *near* | 250 | not run | +0.0001 | not settled, level | +0.0000 | 0 of 40 | not settled, level |
| *near* | 500 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 40 | not settled, level |
| *far* | 125 | not run | +0.0001 | better, level | +0.0000 | 0 of 40 | not settled, level |
| *far* | 250 | not run | +0.0004 | not settled, level | +0.0001 | 3 of 40 | not settled, level |
| *far* | 500 | not run | +0.0001 | not settled, level | +0.0003 | 7 of 40 | not settled, level |
| *blind* | 125 | not run | +0.0031 | better | −0.0041 | 18 of 40 | harm |
| *blind* | 250 | not run | +0.0037 | better | −0.0081 | 19 of 40 | harm |
| *blind* | 500 | not run | +0.0005 | not settled, level | −0.0099 | 18 of 40 | harm |
| *sealed-a* | 125 | not run | +0.0007 | not settled, level | −0.0059 | 8 of 40 | not settled |
| *sealed-a* | 250 | not run | +0.0016 | not settled, level | −0.0135 | 9 of 40 | not settled |
| *sealed-a* | 500 | not run | +0.0023 | mean only | −0.0170 | 11 of 40 | harm |
| *sealed-b* | 125 | not run | +0.0001 | not settled, level | +0.0000 | 1 of 40 | not settled, level |
| *sealed-b* | 250 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 40 | not settled, level |
| *sealed-b* | 500 | not run | +0.0001 | not settled, level | +0.0001 | 4 of 40 | not settled, level |
| *sealed-c* | 125 | not run | +0.0001 | not settled, level | −0.0002 | 3 of 40 | not settled, level |
| *sealed-c* | 250 | not run | +0.0001 | not settled, level | +0.0002 | 4 of 40 | not settled, level |
| *sealed-c* | 500 | not run | +0.0000 | not settled, level | +0.0000 | 0 of 40 | not settled, level |

- **Reading on through the test is worth 0.003 to 0.016** with 125 and 250 events (20 catalogues, no verdict). In *nothing* at 125 events that is as much as the whole gain over fitted ETAS. `etas-wide` reads on too; fitted ETAS does not.
- **The second copy changes the score by nothing told right** (±0.0005) and adds 0.003 to 0.004 in *blind* at 125 and 250 events.
- **The switch never helped.** In no cell was `told` better than `told-soft`. Where the warning hardly went off they are the same model. Where it went off often (*blind*, *sealed-a*) it did harm in four of six cells: the model that was dropped scored higher than `etas-wide` in 50 of the 55 warned catalogues of *blind* and in 24 of the 28 of *sealed-a*. **So "yes" in the table of § 3.6 does not mean that heeding the warning helps.**

### 3.5 Told wrong: the eighteen cells

| World | Events | `told` less `etas` | loss not excluded | outcome | `told` less `etas-wide` | loss not excluded | outcome | the parts: `told-wide` less `etas-wide` | the numbers: `told` less `told-wide` |
|---|---|---|---|---|---|---|---|---|---|
| *near* | 125 | +0.0101 ± 0.0032 | 0.0000 | nothing that matters | −0.0039 ± 0.0007 | 0.0051 | a loss that matters | −0.0033, harm | −0.0006, not settled, level |
| *near* | 250 | +0.0016 ± 0.0016 | 0.0011 | nothing that matters | −0.0042 ± 0.0007 | 0.0053 | a loss that matters | −0.0035, harm | −0.0007, not settled, level |
| *near* | 500 | +0.0013 ± 0.0009 | 0.0002 | nothing that matters | −0.0010 ± 0.0005 | 0.0018 | nothing that matters | −0.0016, not settled, level | +0.0005, not settled, level |
| *far* | 125 | +0.0065 ± 0.0024 | 0.0000 | nothing that matters | −0.0047 ± 0.0006 | 0.0057 | a loss that matters | −0.0033, harm | −0.0014, not settled, level |
| *far* | 250 | −0.0014 ± 0.0011 | 0.0034 | not settled | −0.0046 ± 0.0005 | 0.0056 | a loss that matters | −0.0023, small loss, level | −0.0024, small loss |
| *far* | 500 | −0.0009 ± 0.0008 | 0.0022 | nothing that matters | −0.0024 ± 0.0004 | 0.0031 | not settled | −0.0012, not settled, level | −0.0012, not settled, level |
| *blind* | 125 | +0.0371 ± 0.0057 | 0.0000 | nothing that matters | +0.0019 ± 0.0013 | 0.0003 | nothing that matters | +0.0085, better | −0.0066, harm |
| *blind* | 250 | +0.0210 ± 0.0044 | 0.0000 | nothing that matters | +0.0036 ± 0.0011 | 0.0000 | nothing that matters | +0.0103, better | −0.0067, harm |
| *blind* | 500 | +0.0241 ± 0.0047 | 0.0000 | nothing that matters | +0.0047 ± 0.0014 | 0.0000 | nothing that matters | +0.0142, better | −0.0095, harm |
| *sealed-a* | 125 | +0.0759 ± 0.0046 | 0.0000 | nothing that matters | +0.0411 ± 0.0048 | 0.0000 | nothing that matters | +0.0456, better | −0.0043, not settled |
| *sealed-a* | 250 | +0.0757 ± 0.0053 | 0.0000 | nothing that matters | +0.0486 ± 0.0063 | 0.0000 | nothing that matters | +0.0625, better | −0.0135, not settled |
| *sealed-a* | 500 | +0.0541 ± 0.0058 | 0.0000 | nothing that matters | +0.0414 ± 0.0060 | 0.0000 | nothing that matters | +0.0576, better | −0.0165, harm |
| *sealed-b* | 125 | +0.0171 ± 0.0048 | 0.0000 | nothing that matters | −0.0046 ± 0.0007 | 0.0058 | a loss that matters | −0.0036, harm | −0.0010, not settled, level |
| *sealed-b* | 250 | +0.0051 ± 0.0029 | 0.0000 | nothing that matters | −0.0037 ± 0.0005 | 0.0045 | a loss that matters | −0.0031, harm | −0.0007, not settled, level |
| *sealed-b* | 500 | +0.0003 ± 0.0009 | 0.0012 | nothing that matters | −0.0024 ± 0.0005 | 0.0033 | not settled | −0.0018, small loss, level | −0.0006, not settled, level |
| *sealed-c* | 125 | +0.0205 ± 0.0041 | 0.0000 | nothing that matters | −0.0032 ± 0.0007 | 0.0043 | a loss that matters | −0.0064, not settled | +0.0033, not settled |
| *sealed-c* | 250 | +0.0079 ± 0.0031 | 0.0000 | nothing that matters | −0.0036 ± 0.0005 | 0.0045 | a loss that matters | −0.0037, harm | +0.0001, not settled, level |
| *sealed-c* | 500 | +0.0036 ± 0.0023 | 0.0003 | nothing that matters | −0.0018 ± 0.0006 | 0.0028 | nothing that matters | −0.0014, not settled, level | −0.0005, not settled, level |

"Loss not excluded" is the one-sided 95 % limit of the loss, with gains limited to +0.1 and losses not limited. The plan's outcome: *nothing that matters* when there is no harm and that limit is under 0.003; *a loss that matters* when the verdict is harm; otherwise *not settled*. The two columns on the right split the loss against `etas-wide`: what the three parts cost with the wide law's numbers, and what the told numbers add.

No catalogue in any world lost more than 0.1 to fitted ETAS, penalised ETAS or `etas-wide`.

How to read the outcomes. The line between "a loss that matters" and a small one is a mean of 0.003, and *sealed-c* at 125 events is over it by 0.0002. The direction does not hang on that cell: `told` is behind `etas-wide` in *near*, *far*, *sealed-b* and *sealed-c* at all three sizes. *far* and *sealed-b* at 500 events read "not settled" although the loss itself is clear (0.002): only whether it reaches 0.003 is open. And **"nothing that matters" against fitted ETAS is said of a poorly fitted opponent, not of a model that is close to right**: in *near*, *far*, *sealed-b* and *sealed-c* `told` is 0.005 to 0.013 below the best ETAS for the world, and in *blind*, *sealed-a* and *sealed-b* 0.08 to 0.14 below the true law.

### 3.6 The warning

| World | Warned, by events to start from | Warned in all | Silent | 95 % interval of the silent share | Clearly more often than in *home*? | Damaged catalogues | of them silent |
|---|---|---|---|---|---|---|---|
| *home* | 125: 5 of 80; 250: 4 of 80; 500: 2 of 80; 1,000: 3 of 30; 2,000: 1 of 30 | 15 of 300 | 285 | 92 to 97 % |  | 4 | 4 |
| *nothing* | 125: 0 of 50; 250: 0 of 50; 500: 0 of 50; 1,000: 0 of 30; 2,000: 0 of 30 | 0 of 210 | 210 | 98 to 100 % | no | 1 | 1 |
| *clock* | 125: 1 of 50; 250: 0 of 50; 500: 3 of 50; 1,000: 0 of 30; 2,000: 3 of 30 | 7 of 210 | 203 | 93 to 99 % | no | 0 | 0 |
| *hidden* | 125: 0 of 50; 250: 0 of 50; 500: 0 of 50; 1,000: 0 of 30; 2,000: 0 of 30 | 0 of 210 | 210 | 98 to 100 % | no | 0 | 0 |
| *missing* | 125: 0 of 50; 250: 0 of 50; 500: 0 of 50; 1,000: 0 of 30; 2,000: 0 of 30 | 0 of 210 | 210 | 98 to 100 % | no | 0 | 0 |
| *near* | 125: 0 of 40; 250: 0 of 40; 500: 0 of 40 | 0 of 120 | 120 | 97 to 100 % | no | 11 | 11 |
| *far* | 125: 0 of 40; 250: 3 of 40; 500: 7 of 40 | 10 of 120 | 110 | 85 to 96 % | no | 15 | 15 |
| *blind* | 125: 18 of 40; 250: 19 of 40; 500: 18 of 40 | 55 of 120 | 65 | 45 to 63 % | yes | 0 | 0 |
| *sealed-a* | 125: 8 of 40; 250: 9 of 40; 500: 11 of 40 | 28 of 120 | 92 | 68 to 84 % | yes | 3 | 0 |
| *sealed-b* | 125: 1 of 40; 250: 0 of 40; 500: 4 of 40 | 5 of 120 | 115 | 91 to 99 % | no | 9 | 9 |
| *sealed-c* | 125: 3 of 40; 250: 4 of 40; 500: 0 of 40 | 7 of 120 | 113 | 88 to 98 % | no | 6 | 6 |

"Damaged" is a catalogue on which the model before any hand-over (`told-soft`) scored more than 0.01 below the better of fitted ETAS and `etas-wide`. 44 of the 720 catalogues told wrong were, and the warning was silent in 41 (95 % interval 81 to 99 %). Of the 676 that were not damaged it went off in 102. So **when it goes off, the model is more often doing well than badly.** Told right, 5 of 1,140 catalogues were damaged, all silent: too few to say anything.

Three cautions about that count. It is made on the model before any hand-over, so it cannot see the harm the hand-over itself did in *blind* and *sealed-a*. All 41 silent ones are in *near*, *far*, *sealed-b* and *sealed-c*, and the 3 that were warned are in *sealed-a*. And in 21 of the 44 the better rival was ETAS fitted to that one catalogue, which is partly luck, as the plan said it would be.

The false-alarm rate is 5 % on average over the told range and not in each law: *nothing*, *hidden* and *missing* gave 0 of 630. In *far* the warning rises with the number of events (0, 3 and 7 of 40), but not clearly.

In the eight cells where `told` lost to `etas-wide` the warning went off in 11 of 320 catalogues.

The share of fits that started out worth fewer than three draws, which the design note promised to report: 6.6 % of the 1,860.

## 4. Checks with known answers, before the freeze

All in [design.md § 3](../experiments/_told-beforehand/design.md), both tries, with the [figures](../experiments/_told-beforehand/checks.json).

| Check | Outcome |
|---|---|
| **K1** with every added part off it must equal the repository's ETAS told beforehand | **failed by the letter.** The largest relative difference of a rate was 4.5 × 10⁻⁹ where 10⁻⁹ was allowed. `etas-prior`, asked to add its draws in the other order, differs from itself by as much. No score differed by more than 2 × 10⁻¹⁰ nats |
| **K2** a correct model's own intervals cover the truth as often as they say | **the forecast's intervals passed**: 2.43 % and 2.57 % of 150,000 waits fell outside the two ends of the 95 % interval, 24.8 % and 25.1 % outside the quartiles (the design note prints the second pair as 25.1 % twice; [the figures](../experiments/_told-beforehand/checks.json) are 0.2480 and 0.2514). **The ranks of the six numbers failed as the plan wrote the recipe** (mean folded rank 0.56 to 0.63), and passed with the belief held as 160 draws (0.48 to 0.51). The plan's recipe gives 0.56 for a correct belief. The rank of the missing part's constant was not checked |
| **K3** a second calculation of the same model | passed: −0.0002 at 125 events, −0.0001 at 500 against the fifth model's own program |
| **K4** the missing part against its simulator | passed (mean 1.009, p = 0.07) |
| **K5** nothing carried from catalogue to catalogue | passed |
| **K6** the worlds are what they say, the three sealed ones after opening | passed (sealed: means 1.000, 1.004, 1.000). None dropped |
| **K7** the warning is not dead | passed: it went off in 91 of 100 catalogues drawn from the wide law at 500 events |
| **K8** the generic rivals are no straw men | **passed in part.** `etas-wide` was clearly above fitted ETAS at 125 and 250 events. `etas-penalised` was at 125 and not at 250: **no generic penalty that helps at 250 events was found** among three strengths |

K7 matters for reading § 1: the warning works for what it was built for, a law drawn from all over the wide box. The laws of this study that lie outside the told range lie at its edge or differ in kind.

## 5. Limits

1. **Made-up catalogues, in time only, one smallest magnitude, no magnitude errors, a constant background** (but for *sealed-b*). Nothing here is a statement about earthquakes.
2. **The told range holds the truth in *home* by construction**, and the author of the model knew the practice worlds, *near*, *far* and *blind*. Only the three sealed laws were unknown to the model's author, and their brief was the author's.
3. **`etas-wide` is not told nothing.** Its wide law was drawn around the told range. No world here was built to lie far outside the wide law itself, so how `etas-wide` does there is not known.
4. **The sizes outside the range stop at 500 events**, cut for the time. Whether the loss against `etas-wide` is gone by 1,000 was not measured; at 500 it was a quarter to two thirds of what it was at 250.
5. **The frozen model is about 0.0006 to 0.0013 worse at 125 events than it could be made** (12 draws of the law where 32 were wanted). This misses the plan's own rule of 0.0005. The dearest setting of the plan could not be run, so the distance is from a cheaper reference, and an error the two share cannot show. It is of the size of the model's lead over the earlier told models, and works against it.
6. **A part's worth was measured in the model without the second copy, on 20 catalogues**, with no verdict.
7. **One threshold for the warning, one false-alarm rate (5 %), one share of doubt beforehand (5 %).** Another number worked out from the training events might warn where this one was silent. None was tried, and none may be tried on these judged catalogues.
8. **The verdicts are strict**: "better" asks for p < 0.001 twice over and a clear majority. With 30 catalogues (1,000 and 2,000 events) a gain of 0.011 in 23 of 30 is "better in the mean only".
9. The fifth plain model and the truth are scored by exact densities and the others in slots, which favours those two by about 0.0002.
10. **Departures from the plan**, all before the freeze, are listed in [design.md § 5](../experiments/_told-beforehand/design.md): eight, of which the settings, the switched-off runs without the second copy, and the rule for renewing draws change what a figure means. **Cuts**, all from the plan's list and in the one amendment: fewer catalogues, no `adaptive-prior`, the fifth model at three sizes, the switched-off runs at two sizes and 20 catalogues, no 1,000 and 2,000 events outside the range. **The judged run was started twice**: the first start stopped at its first write with nothing stored, printed or seen ([note](../experiments/_told-beforehand/run-note.md)).

## 6. What would have to be true before such a model is a comparator for a real region

**Nothing in this section has been done. No range is set for any region here, and the model has not been run on one.**

A comparator in the sense of [ADR-0101](adr/0101-gate-chain-and-adaptive-comparators.md) is an opponent that a newcomer must beat. A model told beforehand can only be that if what it was told was fixed by somebody who had not looked at the region, and if being told wrong is known to cost little. On made-up catalogues the second is only partly shown (§ 1). So, in this order:

1. **The owner's yes to reading earthquakes for this purpose**, and a registration under ADR-0056 before any row is read. This study is neither.
2. **The same study in space and time.** The comparators of ADR-0101 forecast on a map; this model forecasts in time only. Its four parts have to be rebuilt there and the whole of this page repeated there, with what these worlds lack: magnitude errors, a background that changes, depth, a network whose detection changes over the years.
3. **A range written before the region is looked at, by somebody who has not looked.** See below for how. Its file is hashed and pushed first, as the sealed worlds were here. Git is the timestamp.
4. **The cost of a wrong range measured on regions, not only on made-up laws:** the model told the range of *other* regions, scored time-forward on regions that were not used to set it, against fitted ETAS, ETAS-I and `etas-wide`, under the repository's harness and the data-vintage rule of ADR-0064. "Other regions" has to mean it: a range that was set knowing the region's own published fit has seen the test data.
5. **A warning with a known silent share.** Here it is known for eleven made-up laws (§ 1 and § 3). Before a real run, the share of silence must be measured on catalogues made by a simulator that a seismologist, not the model's author, accepts as wrong in the ways real catalogues are wrong. What the model does when the warning goes off is fixed beforehand, as here (it answers as `etas-wide`).
6. **The generic rival stays in.** Any gain over fitted ETAS is reported beside the gain of `etas-wide` and of penalised ETAS on the same catalogues, so that nobody takes the cure of a bad fit for knowledge.
7. **A person who knows the field** reads the range and the worlds before the registration.

### How its range could be set from published values, without a look at the region

This is a method, not a range.

- **Take the class, leave the region out.** Published aftershock parameters are grouped by tectonic setting: [Page et al. 2016](https://doi.org/10.1785/0120160073) give generic values and their spread for each of a set of tectonic regions, for the Reasenberg-Jones law, and that is what the USGS forecasts start from (claim only; in operational use). The range of a region would be the spread **between the other regions of its class**, with the region's own published fits left out, and then widened, because the spread between a handful of published fits understates what is possible.
- **Translate, and write the translation down.** Published values are for other forms of the law: productivity to base 10 or base e, a productivity constant and not a number of aftershocks an event, another smallest magnitude, a largest magnitude or none, space and time together. Each of the six numbers needs its conversion in the registration, and the number of aftershocks an event depends on the smallest magnitude counted. A wrong conversion is a wrong range.
- **Each event's own productivity (part A):** the one measurement found, [Marsan & Helmstetter 2017](https://doi.org/10.1002/2016JB013807) (claim only), says direct aftershock counts at one magnitude scatter about as much as their mean. Half of the weight would stay on "no scatter", as here.
- **Missing events (part C):** the curve of [Helmstetter, Kagan & Jackson 2006](https://doi.org/10.1785/0120050067) was fitted to California's network. For another network the range of its constant has to come from a published study of that network after large events, or be left wide. Half of the weight stays on "nothing is missed".
- **Delays that grow with size (part B)** are disputed for real earthquakes: reported by [Shcherbakov et al. 2004](https://doi.org/10.1029/2004GL019808), and attributed mostly to missing events by [Hainzl 2016](https://doi.org/10.1002/2016JB013319). With C in the model, half of the weight of B would stay at zero, and § 3 shows how far the two imitate each other.
- **The wide law of part D must not be drawn around the range.** Here it was: its middle lies inside the told range, which is a limit of this study. For a region it would be the widest box the fitting program can search, fixed before the range is.
- **Nobody fits anything to the region to set its range.** Not its ETAS, not its b-value, not its rate. The background rate is the one number with no published class value; it would get the wide law only.

What is not known, and would decide whether any of this is worth doing: how often a range set this way holds the truth. A made-up range that holds the truth, as *home* does by construction, says nothing about that.

## 7. What is published, and what this reuses

A short search, not a review; "claim only" means no independent replication was found in it. Nothing here was rebutted in what was found, but for part B.

- **Being told beforehand.** The three ingredients of [Page et al. 2016](https://doi.org/10.1785/0120160073) for aftershock forecasts are nearly this model's: a prior by tectonic region, incompleteness that depends on time, and productivity that differs between sequences. It is for the Reasenberg-Jones law and not ETAS, and is what the USGS forecasts use (claim only; in operational use). [Omi et al. 2015](https://doi.org/10.1002/2014JB011456) found that averaging ETAS forecasts over plausible parameters beat the single best fit with a day of data (claim only). **Reused: the prior, and the averaging.** This study's `etas-wide` is that averaging with a wide prior, and it is what did most of the work here.
- **Missing events (part C).** The curve is the form of [Helmstetter, Kagan & Jackson 2006](https://doi.org/10.1785/0120050067) for California. ETAS that allows for it: [Omi et al. 2014](https://doi.org/10.1002/2013GL058958), [Hainzl 2022](https://doi.org/10.1785/0120210146), [Mizrahi et al. 2021](https://doi.org/10.1029/2021JB022379) (each claim only). **Reused: the curve, and thinning the rate by it.**
- **Own productivity (part A).** Direct aftershock counts at one magnitude scatter about as much as their mean ([Marsan & Helmstetter 2017](https://doi.org/10.1002/2016JB013807), claim only). **Not found:** a forecast test of a factor for each parent. Part A is the fifth model of ADR-0113.
- **Delays that grow with size (part B)** are disputed for real earthquakes: reported by [Shcherbakov et al. 2004](https://doi.org/10.1029/2004GL019808), attributed mostly to missing events by [Hainzl 2016](https://doi.org/10.1002/2016JB013319). § 3.3 shows the two standing in for each other in made-up catalogues too.
- **Doubt (part D)** is the robust mixture prior of clinical statistics ([Schmidli et al. 2014](https://doi.org/10.1111/biom.12242)); checks for conflict between prior and data: [Evans & Moshonov 2006](https://doi.org/10.1214/06-BA129). **Not found:** its use for ETAS, or the vague part's weight used as a warning. Here that weight did not warn where the model lost.
- **Not found:** a measurement of what a wrong informative prior costs an ETAS forecast. This page is one, on made-up catalogues.

## 8. Who attacked it, and what changed

Agents that wrote none of what they attacked. Their processor time is counted in the study's 4 hours.

**Before the plan was committed** ([plan § 14](../experiments/_told-beforehand/plan.md)): one attacked the statistics, one looked for a comparison built to be won. 24 findings, all taken. Among them: the clipped mean, because one terrible fit of ETAS widens the error as fast as it raises the mean; `told-wide`, without which a gain from a richer formula would have been credited to being told; `told-still`; and judging "told wrong" against `etas-wide` and not only against the weak opponent. **Without the last, the second answer would not have been "no"**: against fitted ETAS alone it reads "not settled in 1 cell".

**The sealed worlds** were written by an agent that designs no model, outside the repository.

**The code, before the freeze** ([design.md § 4](../experiments/_told-beforehand/design.md)): one agent, sixteen findings, all mended or declared. Two were faults in the model, and both had worked against it.

**After the result, two agents.**

*An independent recalculation.* From the stored scores alone, with its own arithmetic, tests and bootstrap: 542 comparisons in all 43 cells, every mean, clipped mean, median and limit the same to the rounding, **every verdict the same**, and the counts of the warning, its band, the tests against *home* and the damaged catalogues the same. In 8 comparisons its count of catalogues ahead was one lower, because the stored scores are rounded to five decimals and the program counted before rounding. It drew seven judged catalogues again and scored fitted ETAS on six and `told` on one with its own scoring: all seven agreed to the rounding. It then listed what a careful reader would be misled by, and the page was changed for each: that "shown to warn" does not mean heeding the warning helps (§ 1, § 3.4); that the count of damaged catalogues cannot see the harm of the hand-over, and where its 41 lie (§ 3.6); that `told` less `etas-wide` compares the model with itself where the warning went off (§ 3.1); that five catalogues carry the plain mean at 125 events, that "up to 500" is not a measured end, and that where ETAS is right the model is not better than penalised ETAS (§ 1); that the second answer's "no" is about small losses, and that "nothing that matters" against fitted ETAS is not "close to right" (§ 3.5); that the false-alarm rate is not 5 % in each law (§ 3.6). It did not check the fitting of any model, the laws of the worlds, or the hashes.

*The simplest rival* ([its program](evidence/told_simplest_rival.py), [its scores and report](evidence/told_simplest_rival.json)). The agent wrote ETAS with one added number (delays may grow with size), fitted with a pull towards the middle of the told range and fitted again after every 50 test events: about fifty lines, no averaging, no part A or C, no warning. It chose this on seeds of its own before it saw a judged score of any rival of its own, though it had read the judged figures of the study's own entrants, which influenced adding the slope. Clipped means in nats an event, with standard errors, on judged catalogues:

| Cell | Catalogues | Rival less `etas` | `told` less `etas` | `told` less the rival | `told` ahead in |
|---|---|---|---|---|---|
| *home*, 125 events | 80 | +0.0265 | +0.0303 | +0.0076 ± 0.0025 | 45 |
| *home*, 250 | 80 | +0.0112 | +0.0208 | +0.0090 ± 0.0024 | 53 |
| *home*, 500 | 80 | +0.0084 | +0.0143 | +0.0059 ± 0.0017 | 45 |
| *nothing*, 125 | 40 | +0.0144 | +0.0151 | +0.0007 ± 0.0014 | 17 |
| *far*, 125 | 40 | +0.0048 | +0.0065 | +0.0018 ± 0.0006 | 23 |

And ETAS told nothing, fitted again after every 50 events, thought of after the first judged scores: +0.0182 over fitted ETAS in *home* at 125 events where `told` has +0.0290, and +0.0128 where ETAS is right, where `told` has +0.0151 (40 catalogues each). Compared directly, `told` less that ETAS is +0.0173 ± 0.0044 in *home* (ahead in 33 of 40) and +0.0029 ± 0.0012 where ETAS is right (26 of 40). At 500 events in *home* it was run on 14 catalogues only: +0.0020 where `told` has +0.0084, which settles nothing.

What it shows, in the reviewer's words: the gain over fitted ETAS "stands as arithmetic, but it should not be read as the worth of the model's machinery"; where ETAS is right the rival matches it; in *home* about 0.006 to 0.009 is left, at 3.0 to 3.7 standard errors, ahead in a bare majority of catalogues. Looking afterwards at which laws carry it, the reviewer found it in the laws with hidden productivity (0.011 to 0.016 there, 0.001 without), which is part A. That split was not planned and is not corrected for several looks. The rival is level with `etas-wide` in *home* at 125 and 250 events. **These runs are not part of the judged run and are under no verdict rule.** Catalogues 40 to 79 of *home* and all of *home* at 250 were added after the first 40 had been seen. No simple rival with part A or C was tried, so whether the 0.006 to 0.009 has a simple match is not known.

**What the two changed in the result:** no figure of the judged run. The first page now says that with 125 and 250 events most of the gain over fitted ETAS is matched by rivals that are told little or nothing, and says what the warning's "yes" does not mean.

**Then two agents tried to break the finished pull request.** One checked every claim of the first page and of the ADR against the evidence with its own arithmetic, and the order of the work from the history: plan, sealed hashes, model code, freeze, opening, amendment and result were committed and pushed in that order, none of the frozen files was changed afterwards, and the hashes match. One recounted every figure outside the tables and checked every link. 26 findings, all taken. The heaviest: the first version said "most of that is not knowledge" without saying that this holds with 125 and 250 events and not from 500 on; it said the model was "worse than the generic one" when told wrong without saying that it led in two of the six laws; it gave the refitted ETAS's share without the direct comparison; and it said that without `etas-wide` the second answer would have been "yes", which the evidence does not say.
