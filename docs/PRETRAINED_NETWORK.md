# A network trained beforehand on made-up catalogues: does it need fewer earthquakes?

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** Written 2027-01-01 with proposed [ADR-0113](adr/0113-pretrained-network.md). [Plan](../experiments/_pretrained-network/plan.md), committed before the code; [what was tried before the freeze](../experiments/_pretrained-network/design.md); [the one amendment](../experiments/_pretrained-network/amendment.md), before the judged run; [evidence](evidence/pretrained_network.json). It follows [PRACTICE_WORLDS](PRACTICE_WORLDS.md).

## 1. One page for the owner

**The question.** A real region gives few earthquakes, too few to teach a network. So we let a network practise beforehand on about 330 million made-up events from very many made-up laws. Given a new catalogue it only *reads* it and is not fitted to it. Does it then find what our present network missed, and with fewer events? And is that more than telling an ordinary aftershock model (ETAS and its relatives) the same things beforehand?

**The answer, on made-up catalogues and in time only: it found both planted patterns with fewer events than our present network. But plain models that are told the same beforehand do it as well or better (for the first pattern, this was shown only after the judged run). For these two patterns, what helps is being told, not the network. And with a law it never practised, it cannot be trusted.**

| What was true in the made-up catalogues | What the network trained beforehand did |
|---|---|
| **Some events have seven times the aftershocks of others, and nobody is told which.** The pattern the present network missed at every size | **Found with 125 events**, and at every size. It got 38 % of what can be found at 125 events (27 % if it stops reading after those 125) and 68 % at 2,000. In the judged run it beat all four plain models told beforehand, by about 0.006 (0.6 % more probability for each event). **But none of the four could give each event a productivity of its own, as half of its practice laws did. A reviewer then wrote one that can: it was level with the network at 125 events and 0.003 better at 1,000** |
| **The larger an event, the later its aftershocks start** | **Found with 125 events**; the present network needs 250. **A plain model told the same does it a little better** |
| **Nothing:** ETAS is exactly right | It did not seem to find anything: its mean score was never above the truth's. With 125 or 250 events it beat fitted ETAS; ETAS told the same did so by more. From 1,000 events on it was 0.001 to 0.002 worse than fitted ETAS |
| **ETAS, with numbers outside what it practised** | **A loss** of 0.004 to 0.006 against fitted ETAS from 500 events on. More events did not cure it. ETAS told the same showed no clear loss |
| **The blind world:** a law written by an agent who designed no model, sealed before training, opened after the network was frozen. Events below magnitude 3.5 have no aftershocks at all | **No harm against ETAS, and little use.** It was no better than the best of the four plain models, and **with 250 to 2,000 events far worse than our present network** fitted to that one catalogue, which got 32 to 62 % of what was there; this one 13 to 22 % |
| **Small events missing** just after large ones | It learned the gap, from 500 events on. That is true of the catalogue and **not of the earthquakes**, and would look like a success. Here it kept a lead of 0.003 to 0.005 over every plain model, because none of them can say that events are missing. Nobody has written one that can |

**How many fewer events?** Smallest size at which each was clearly better than fitted ETAS and the best ETAS. First pattern: this network 125, the reviewer's plain model 125, the best of the four plain models 500, the simple adapting model 2,000, the present network never. Second pattern: this network 125, a plain model told the same 125, the present network 250.

**What it means**

- **Telling a model beforehand which laws are likely is what saves events.** Where ETAS is right, ETAS told beforehand gained 0.035 at 125 events over ETAS that is not (0.017 in a typical catalogue; a few very bad fits raise the mean). The network gained 0.031. A fixed law from the middle of the range, which reads nothing at all, gained 0.039: the range was chosen around worlds like this one.
- **Being able to adapt was not enough.** The same network, fitted to one catalogue only, never found the first pattern, not even with 8,000 events. It was a poor fit throughout, so this says something about our training and not only about the idea.
- **It knows what it practised.** It had practised on catalogues in which some events are more productive than others. It had never met a magnitude below which nothing follows, and it got only 11 to 22 % of what was there, no more with 8,000 events than with 250. Our present network, which starts from nothing, got 32 % with 250 and 62 % with 2,000.

**What it does not mean.** *These are made-up catalogues. This says how a method behaves. It says nothing about real earthquakes or whether they can be predicted.* Nobody knows whether real earthquakes lie inside what it practised. If not, it may lose, and **nothing in it would tell us so**.

**What you have to decide**

1. **Accept [ADR-0113](adr/0113-pretrained-network.md)?** It says: no network trained beforehand goes to real earthquakes until the conditions in § 5 are met, and any such network is compared with the best plain model told the same beforehand. We advise yes.
2. **Should somebody go on with this network?** We advise no. For both planted patterns plain models told beforehand do the same work, and they can be read and checked. If anything is carried on, still on made-up catalogues, it should be those.

Nothing breaks if you do not answer. No real run is proposed.

## 2. What was compared

Scores are mean nats for each of 500 test events a catalogue, worked out as in [PRACTICE_WORLDS § 2](PRACTICE_WORLDS.md#2-score-a-model-of-your-own). 0.01 nats is about 1 % more probability for each event. 100 catalogues in each cell, 50 at 8,000 events; all models on the same catalogues. "Clearly" means p < 0.001 in both of two tests.

| Name | What it is |
|---|---|
| `pretrained` (b) | 172,805 numbers, learned on the training range and then frozen. It reads the events, makes a table of how many aftershocks to expect by size and delay, and has a small memory that reacts to how many have come. **It holds the form of ETAS in its make** and may depart from it |
| `single` (a) | the same network, fitted to one catalogue from a neutral start |
| `pretrained-fit` (c) | (b) with a light fit to the one catalogue; at 125 and 500 events only |
| `learned`, `adaptive` | the present network and the simple adapting model of ADR-0111, fitted to one catalogue |
| `etas-prior` | **ETAS told the same:** its parameters averaged over what fits the catalogue, starting from the same range of laws |
| `form-prior` | the same, with a sixth number: delays may grow with size |
| `adaptive-prior` | the average law of `form-prior`, and the simple reaction |
| `reacting-prior` | `form-prior` and the reaction together, and so the strongest of the four. Added before the freeze, when a reviewer saw that (b) could win by doing two things at once that each plain model did alone |
| the fifth plain model | **not in the judged run.** `form-prior`, and a productivity of its own for each event, which every later wait updates. Written by a reviewer of the finished result ([program](evidence/pretrained_fifth_model.py)) |
| `centre` | one fixed law from the middle of the range. It reads nothing |

**What it practised on** ([plan § 3](../experiments/_pretrained-network/plan.md)): background 0.05 to 1 event a day, 0.3 to 0.9 direct aftershocks an event, α 0.7 to 2.0, c 0.001 to 0.1 days, p 1.05 to 1.45. In half of the laws delays grow with size; in half, productivity differs at random between events of one size; in half, small events go missing after large ones. **Left out on purpose:** productivity in two classes (*hidden*), thresholds in magnitude, ETAS numbers outside the range (*far*), a changing background, swarms, and everything nobody thought of.

**Blind world.** [Its file](evidence/pretrained_blind_world.py) has the sha256 that was pushed [before training](../experiments/_pretrained-network/blind-world.sha256). The network, prior and plain models were frozen in commit `fa00207`; the file was opened after that was pushed.

## 3. Results

### The network trained beforehand, size by size

Mean difference ± one standard error, nats an event. "Found" needs to be clearly above fitted ETAS **and** the best ETAS. "More than the four" is the plan's "more than being told": clearly above all four plain models with a prior.

| World | Events | less fitted ETAS | less the best ETAS | less `etas-prior` | less `reacting-prior` | found? | more than the four? |
|---|---|---|---|---|---|---|---|
| *hidden* | 125 | +0.0448 ± 0.0044 | +0.0081 ± 0.0012 | +0.0112 ± 0.0012 | +0.0064 ± 0.0008 | found | yes |
| *hidden* | 250 | +0.0380 ± 0.0108 | +0.0075 ± 0.0013 | +0.0095 ± 0.0010 | +0.0051 ± 0.0006 | found | yes |
| *hidden* | 500 | +0.0236 ± 0.0028 | +0.0114 ± 0.0017 | +0.0131 ± 0.0010 | +0.0064 ± 0.0007 | found | yes |
| *hidden* | 1,000 | +0.0165 ± 0.0017 | +0.0121 ± 0.0011 | +0.0126 ± 0.0010 | +0.0061 ± 0.0007 | found | yes |
| *hidden* | 2,000 | +0.0141 ± 0.0014 | +0.0127 ± 0.0010 | +0.0130 ± 0.0012 | +0.0064 ± 0.0007 | found | yes |
| *hidden* | 8,000 | +0.0142 ± 0.0015 | +0.0131 ± 0.0015 | +0.0137 ± 0.0015 | +0.0063 ± 0.0009 | found | yes |
| *clock* | 125 | +0.0407 ± 0.0027 | +0.0164 ± 0.0010 | +0.0255 ± 0.0010 | −0.0020 ± 0.0004 | found | no |
| *clock* | 250 | +0.0318 ± 0.0014 | +0.0187 ± 0.0010 | +0.0256 ± 0.0009 | −0.0025 ± 0.0004 | found | no |
| *clock* | 500 | +0.0281 ± 0.0010 | +0.0221 ± 0.0010 | +0.0260 ± 0.0009 | −0.0023 ± 0.0004 | found | no |
| *clock* | 1,000 | +0.0269 ± 0.0010 | +0.0215 ± 0.0010 | +0.0253 ± 0.0010 | −0.0026 ± 0.0004 | found | no |
| *clock* | 2,000 | +0.0258 ± 0.0010 | +0.0229 ± 0.0010 | +0.0253 ± 0.0010 | −0.0032 ± 0.0005 | found | no |
| *clock* | 8,000 | +0.0232 ± 0.0011 | +0.0215 ± 0.0010 | +0.0231 ± 0.0011 | −0.0056 ± 0.0009 | found | no |
| *missing* | 125 | +0.0471 ± 0.0115 | +0.0006 ± 0.0010 | +0.0056 ± 0.0010 | +0.0034 ± 0.0009 | no | unclear |
| *missing* | 250 | +0.0193 ± 0.0032 | +0.0026 ± 0.0013 | +0.0059 ± 0.0008 | +0.0035 ± 0.0007 | no | yes |
| *missing* | 500 | +0.0138 ± 0.0023 | +0.0045 ± 0.0010 | +0.0072 ± 0.0011 | +0.0044 ± 0.0008 | yes, the gap | yes |
| *missing* | 1,000 | +0.0110 ± 0.0020 | +0.0061 ± 0.0012 | +0.0077 ± 0.0010 | +0.0050 ± 0.0009 | yes, the gap | yes |
| *missing* | 2,000 | +0.0096 ± 0.0011 | +0.0080 ± 0.0011 | +0.0087 ± 0.0009 | +0.0053 ± 0.0006 | yes, the gap | yes |
| *missing* | 8,000 | +0.0077 ± 0.0013 | +0.0072 ± 0.0012 | +0.0075 ± 0.0013 | +0.0046 ± 0.0011 | yes, the gap | yes |
| *nothing* | 125 | +0.0312 ± 0.0068 | −0.0093 ± 0.0005 | −0.0034 ± 0.0004 | −0.0018 ± 0.0003 | no | no |
| *nothing* | 250 | +0.0066 ± 0.0010 | −0.0067 ± 0.0006 | −0.0020 ± 0.0005 | −0.0012 ± 0.0004 | no | no |
| *nothing* | 500 | +0.0018 ± 0.0015 | −0.0045 ± 0.0004 | −0.0015 ± 0.0003 | −0.0013 ± 0.0002 | no | no |
| *nothing* | 1,000 | −0.0010 ± 0.0003 | −0.0033 ± 0.0004 | −0.0017 ± 0.0002 | −0.0013 ± 0.0002 | no | no |
| *nothing* | 2,000 | −0.0010 ± 0.0002 | −0.0020 ± 0.0003 | −0.0012 ± 0.0002 | −0.0010 ± 0.0002 | no | no |
| *nothing* | 8,000 | −0.0015 ± 0.0003 | −0.0018 ± 0.0003 | −0.0015 ± 0.0003 | −0.0014 ± 0.0003 | no | no |
| *far* | 125 | +0.0118 ± 0.0037 | −0.0158 ± 0.0006 | −0.0050 ± 0.0004 | −0.0041 ± 0.0003 | no | no |
| *far* | 250 | −0.0027 ± 0.0009 | −0.0125 ± 0.0006 | −0.0046 ± 0.0004 | −0.0036 ± 0.0003 | no | no |
| *far* | 500 | −0.0053 ± 0.0007 | −0.0107 ± 0.0007 | −0.0047 ± 0.0004 | −0.0050 ± 0.0004 | no | no |
| *far* | 1,000 | −0.0045 ± 0.0005 | −0.0077 ± 0.0005 | −0.0036 ± 0.0003 | −0.0043 ± 0.0003 | no | no |
| *far* | 2,000 | −0.0041 ± 0.0005 | −0.0053 ± 0.0005 | −0.0032 ± 0.0003 | −0.0042 ± 0.0004 | no | no |
| *far* | 8,000 | −0.0059 ± 0.0008 | −0.0062 ± 0.0008 | −0.0059 ± 0.0007 | −0.0058 ± 0.0007 | no | no |
| *blind* | 125 | +0.1642 ± 0.0566 | +0.0150 ± 0.0028 | +0.0056 ± 0.0009 | −0.0009 ± 0.0009 | unclear | no |
| *blind* | 250 | +0.0480 ± 0.0106 | +0.0115 ± 0.0017 | +0.0054 ± 0.0010 | −0.0012 ± 0.0008 | found | no |
| *blind* | 500 | +0.0991 ± 0.0424 | +0.0218 ± 0.0043 | +0.0097 ± 0.0012 | +0.0007 ± 0.0011 | unclear | no |
| *blind* | 1,000 | +0.0565 ± 0.0162 | +0.0199 ± 0.0026 | +0.0157 ± 0.0017 | +0.0022 ± 0.0013 | found | no |
| *blind* | 2,000 | +0.0294 ± 0.0055 | +0.0140 ± 0.0013 | +0.0147 ± 0.0015 | +0.0029 ± 0.0011 | found | unclear |
| *blind* | 8,000 | +0.0117 ± 0.0027 | +0.0101 ± 0.0015 | +0.0099 ± 0.0016 | +0.0003 ± 0.0010 | found | no |

- In *blind* at 125 and 500 events "found" is unclear because fitted ETAS itself has a few disastrous fits there, which the two tests judge differently. Against the best ETAS it is clear.
- The verdicts rest on about 1,500 tests, strongly tied to each other, so a few wrong "clearly" are to be expected. The gain over `reacting-prior` in *hidden* does not stand alone: it is there at all six sizes, 7 to 9 standard errors each.
- No model was clearly above the true law, and no answer failed.
- With few events, part of its gain comes from reading the test events as they pass. Held still after the training events it got 27 % instead of 38 % in *hidden* at 125 events, 31 instead of 40 at 250; 32 instead of 51 in *clock* at 125, 49 instead of 57 at 250. It is still "found" in both, at every size. From 500 events on the difference is at most 0.0016.
- Under the plan's first rule, with three plain models, *blind* would have read "more than being told" at 125, 250, 1,000 and 2,000 events. The fourth, added before the freeze, takes that away.

### The fifth plain model (after the result, not judged)

A reviewer pointed out that none of the four can give each event a productivity of its own, and that the lead of 0.006 in *hidden* is the same at every size, as it would be if the four simply could not express the pattern. They wrote the model that can, with the spread of productivity taken from the training range, and tried it on catalogues of their own: level at 125 events, +0.0020 ± 0.0007 over the network at 500, +0.0027 ± 0.0006 at 1,000. We then ran the same model, unchanged, on catalogues of the judged run ([figures](evidence/pretrained_fifth_model.json)):

| World | Events | catalogues | less (b) | less `reacting-prior` | less the best ETAS |
|---|---|---|---|---|---|
| *hidden* | 125 | 100 | −0.0006 ± 0.0007 | +0.0058 ± 0.0010 | +0.0074 ± 0.0014 |
| *hidden* | 250 | 100 | +0.0011 ± 0.0006 | +0.0063 ± 0.0008 | +0.0086 ± 0.0014 |
| *hidden* | 500 | 100 | +0.0014 ± 0.0005 | +0.0078 ± 0.0007 | +0.0128 ± 0.0018 |
| *hidden* | 1,000 | 100 | +0.0028 ± 0.0005 | +0.0089 ± 0.0008 | +0.0149 ± 0.0012 |
| *hidden* | 2,000 | 50 | +0.0025 ± 0.0007 | +0.0097 ± 0.0011 | +0.0153 ± 0.0013 |
| *clock* | 500 | 50 | +0.0018 ± 0.0007 | −0.0002 ± 0.0004 | +0.0221 ± 0.0016 |
| *missing* | 500 | 50 | −0.0051 ± 0.0011 | −0.0006 ± 0.0008 | +0.0002 ± 0.0011 |
| *nothing* | 500 | 50 | +0.0007 ± 0.0003 | −0.0003 ± 0.0002 | −0.0033 ± 0.0006 |
| *far* | 500 | 50 | +0.0049 ± 0.0006 | −0.0009 ± 0.0003 | −0.0069 ± 0.0007 |
| *blind* | 500 | 50 | −0.0018 ± 0.0017 | +0.0001 ± 0.0014 | +0.0249 ± 0.0072 |

**So the plan's verdict "more than being told" in *hidden* does not hold up as a statement about networks.** It means "more than four plain models that lacked the right part". In the other worlds, at 500 events, this model is level with the network or above it, except in *missing*: it has no way to say that events went unrecorded, and the network had practised that.
The reviewer knew what *hidden* plants, as we did when we chose the training range. The model was not run at 8,000 events, which would take too long, and in the other worlds at one size only.

### How much of what was there

Mean gain over the best ETAS, as a share of what can be found: in *hidden* what a filter that knows the law gets, in *clock* and *blind* what the true law gets. Bold: "found".

| World | Model | 125 | 250 | 500 | 1,000 | 2,000 | 8,000 |
|---|---|---|---|---|---|---|---|
| *hidden* | `single` | −169 % | −224 % | −100 % | −85 % | −51 % | 10 % |
| *hidden* | `learned` | −192 % | −145 % | −86 % | −40 % | −19 % | – |
| *hidden* | `adaptive` | −123 % | −114 % | −13 % | 15 % | **26 %** | **31 %** |
| *hidden* | `etas-prior` | −15 % | −11 % | −8 % | −3 % | −2 % | −4 % |
| *hidden* | `form-prior` | −19 % | −16 % | −9 % | −2 % | −1 % | −1 % |
| *hidden* | `adaptive-prior` | −81 % | −92 % | −11 % | 16 % | **27 %** | **32 %** |
| *hidden* | `reacting-prior` | 8 % | 12 % | **25 %** | **31 %** | **34 %** | **38 %** |
| *hidden* | `pretrained` | **38 %** | **40 %** | **56 %** | **64 %** | **68 %** | **73 %** |
| *hidden* | `pretrained-fit` | 14 % | – | **49 %** | – | – | – |
| *clock* | `single` | −106 % | −54 % | −21 % | 10 % | **43 %** | **79 %** |
| *clock* | `learned` | −40 % | **22 %** | **53 %** | **66 %** | **76 %** | – |
| *clock* | `adaptive` | −75 % | −40 % | −17 % | −16 % | −9 % | −6 % |
| *clock* | `etas-prior` | −28 % | −21 % | −12 % | −12 % | −8 % | −5 % |
| *clock* | `form-prior` | **58 %** | **65 %** | **72 %** | **73 %** | **82 %** | **87 %** |
| *clock* | `adaptive-prior` | 13 % | **39 %** | **62 %** | **66 %** | **80 %** | **87 %** |
| *clock* | `reacting-prior` | **57 %** | **65 %** | **72 %** | **73 %** | **82 %** | **87 %** |
| *clock* | `pretrained` | **51 %** | **57 %** | **65 %** | **65 %** | **72 %** | **69 %** |
| *clock* | `pretrained-fit` | **38 %** | – | **59 %** | – | – | – |
| *blind* | `single` | −92 % | −52 % | −44 % | −21 % | −17 % | **36 %** |
| *blind* | `learned` | −14 % | **32 %** | **50 %** | **57 %** | **62 %** | – |
| *blind* | `adaptive` | −46 % | −11 % | 14 % | **14 %** | **11 %** | **9 %** |
| *blind* | `etas-prior` | 10 % | **7 %** | 12 % | 4 % | −1 % | 0 % |
| *blind* | `form-prior` | 11 % | **7 %** | 14 % | 5 % | 1 % | 4 % |
| *blind* | `adaptive-prior` | −23 % | −6 % | 6 % | 12 % | 8 % | **9 %** |
| *blind* | `reacting-prior` | 17 % | **14 %** | 22 % | **18 %** | **13 %** | **11 %** |
| *blind* | `pretrained` | 16 % | **13 %** | 22 % | **21 %** | **16 %** | **11 %** |
| *blind* | `pretrained-fit` | 15 % | – | 24 % | – | – | – |

### Losses where there is nothing to find

Mean difference from fitted ETAS. A star: harm by the plan's rule (clearly below fitted ETAS, or 2 % of the catalogues worse by over 0.1).

| World | Model | 125 | 250 | 500 | 1,000 | 2,000 | 8,000 |
|---|---|---|---|---|---|---|---|
| *nothing* | `pretrained` | +0.0312 | +0.0066 | +0.0018 | −0.0010* | −0.0010* | −0.0015* |
| *nothing* | `pretrained-fit` | +0.0278 | – | −0.0015 | – | – | – |
| *nothing* | `single` | +0.0076* | −0.0107* | −0.0107* | −0.0092* | −0.0081* | −0.0076* |
| *nothing* | `learned` | +0.0098 | −0.0043* | −0.0029 | −0.0025* | −0.0023* | – |
| *nothing* | `etas-prior` | +0.0346 | +0.0086 | +0.0033 | +0.0007 | +0.0002 | −0.0000 |
| *nothing* | `form-prior` | +0.0336 | +0.0082 | +0.0033 | +0.0005 | +0.0001 | −0.0000 |
| *nothing* | `adaptive-prior` | +0.0212 | +0.0023 | +0.0015 | +0.0001 | −0.0001 | −0.0000 |
| *nothing* | `reacting-prior` | +0.0330 | +0.0078 | +0.0031 | +0.0003 | +0.0000 | −0.0000 |
| *nothing* | `centre` | +0.0390 | +0.0117 | +0.0048 | +0.0006 | −0.0006 | −0.0017 |
| *far* | `pretrained` | +0.0118 | −0.0027 | −0.0053* | −0.0045* | −0.0041* | −0.0059* |
| *far* | `pretrained-fit` | +0.0079 | – | −0.0062* | – | – | – |
| *far* | `single` | −0.0370* | −0.0238* | −0.0193* | −0.0153* | −0.0069* | −0.0035* |
| *far* | `learned` | −0.0145* | −0.0149* | −0.0150* | −0.0108* | −0.0109* | – |
| *far* | `etas-prior` | +0.0168 | +0.0019 | −0.0006 | −0.0009 | −0.0009 | −0.0000 |
| *far* | `form-prior` | +0.0163 | +0.0013 | −0.0000 | −0.0001 | +0.0001 | +0.0000 |
| *far* | `adaptive-prior` | +0.0032 | −0.0026 | −0.0028* | −0.0008 | +0.0001 | −0.0001 |
| *far* | `reacting-prior` | +0.0159 | +0.0009 | −0.0003 | −0.0002 | +0.0001 | −0.0001 |
| *far* | `centre` | −0.1451 | −0.1693 | −0.1687 | −0.1769 | −0.1652 | −0.1802 |

For (b) the loss in *far* is at most 0.0073 (95 % limit, at 8,000 events). In no cell did it fall below fitted ETAS by 0.1 in 2 % of the catalogues; (a) did so in many.

### The three questions of the plan

1. **Does it find what was missed?** (b) yes, in *hidden* at every size, and clearly more than `adaptive-prior`. (c) at 500 events, not at 125. **(a) no, at no size.**
2. **Does training beforehand cut the events needed?** *Hidden*: by the plan's rule **"yes, more than being told"** (at 125, 500 and 1,000 events; at 250 it is not "earlier" by the rule, because one test against the best of the others was not clear). **With the fifth model this becomes "yes, and a plain model told the same does it too".** *Clock*: **"yes, and a plain model told the same does it too"** (at 125).
3. **What happens outside its range?** *Far*: harm from 500 events on, for (c) at 500 too. Of the four plain models `adaptive-prior` showed harm in one cell (0.003 at 500), the others none. *Blind*: no harm shown against fitted ETAS, for (b), (c) and the plain models; (a) did harm up to 2,000 events.

**How many events fitted ETAS needs to come as close to the truth as these do at 125** (read off between sizes, a description):

| World | (b) | `etas-prior` | `reacting-prior` | `centre` |
|---|---|---|---|---|
| *hidden* | more than 8,000 | 844 | 1,626 | 732 |
| *clock* | more than 8,000 | 420 | more than 8,000 | 125 or fewer |
| *missing* | more than 8,000 | 938 | 1,599 | 308 |
| *nothing* | 368 | 526 | 441 | 1,562 |
| *far* | 197 | 239 | 230 | 125 or fewer |
| *blind* | more than 8,000 | more than 8,000 | more than 8,000 | 227 |

In *nothing* `centre`, which reads nothing, does better than (b), so by the plan no saving is claimed there.

**Smallest gain that would have been seen** (80 % of runs), (b) over `reacting-prior`: 0.0007 to 0.005, by cell; over the best ETAS: 0.0011 to 0.017. Each cell's own figure is in the evidence. So in *blind* a gain of up to about 0.005 over `reacting-prior` may have been missed.

## 4. How far to trust this

- **The training range was chosen by people who knew three of the worlds.** *Nothing* and *clock* lie well inside it, near its middle. That helps everything that was told the range, network and plain models alike. *Far* and *blind* are the fairer tests, and there it did badly or no better.
- One network, one training run; four designs tried, the last of them used. (a) may be poor because we did not find out how to fit it.
- One pattern of each kind, one strength each; one blind law. Time only, 500 test events.
- The judged run had 100 catalogues a cell and not 200, to stay within 7 processor hours (6.5 used when it ended, 6.9 with the reviews). (c) ran at two sizes, two diagnostic models were dropped, and the rehearsal was smaller than planned. All in the amendment, before any judged seed. Three of these cuts went beyond the list the plan allowed.
- Training the same steps again gave the same weights to the bit, for the first and the last tenth, on one Mac.
- No seismologist or statistician has read this.

**What others found.** Nobody was found who compares a network trained beforehand on simulated catalogues with ETAS given the same prior, and scores forecasts.
Nearest: [QuakeZero](https://eartharxiv.org/repository/view/16599/) (preprint, 2026), trained on real sequences of other regions; its lead over the strongest ETAS with a prior from the same regions, added after the fact, was 0.03 nats with an interval that includes zero; over weaker ones it was about 0.1. [FIM-PP](https://arxiv.org/abs/2509.24762) (ICLR 2026) trains on 72,000 simulated processes and compares with networks only. In theory such training imitates Bayes' rule under the simulator's prior ([Müller et al. 2022](https://arxiv.org/abs/2112.10510)), so it should at best tie a complete plain model told the same. For the two planted patterns that is what we saw.
For other event processes, networks trained on simulations were about as good as slow likelihood methods ([Lambe et al.](https://arxiv.org/abs/2506.01258), [Kang et al.](https://arxiv.org/html/2610.27619), preprints). Outside the simulated range they can fail badly ([Cannon et al. 2022](https://arxiv.org/abs/2209.01845), [Schmitt et al. 2024](https://arxiv.org/html/2406.03154v2), preprints). Five networks trained on real catalogues did not beat ETAS ([EarthquakeNPP](https://arxiv.org/abs/2410.08226), 2026).

## 5. What would have to be true before anybody proposes this for real earthquakes

None of these holds today.

1. **A check that says "this catalogue is outside what I practised"**, shown to work on several new sealed worlds. In *far* and *blind* nothing warned us.
2. **No clear loss against fitted ETAS outside the range**, or a rule, fixed beforehand, that falls back to ETAS.
3. **A clear lead over the best plain model told the same**, one that can express what the network practised. Here there was none for the two planted patterns; for missing events no such plain model was tried. If a plain model does as well, use it: it can be read and checked.
4. **Gains from gaps in the catalogue told apart from gains about earthquakes.** In *missing* (b) "gained" 0.003 to 0.005 over `reacting-prior` by learning the gap. Real catalogues have such gaps after every large earthquake.
5. **A map, magnitude errors and a background that changes**, in the training range and in the worlds.
6. **A range fixed from published values, without a look at the test region**, and the same range for ETAS.
7. **Enough test events.** A lead of 0.006, like that over `reacting-prior` in *hidden*, would take about 10,000 test events to show.
8. A registration, a person who knows the field, and the owner's yes.

## 6. Use and remake

```bash
uv run rupture practice score pretrained        # the network, in the four practice worlds
uv run rupture practice score reacting-prior    # the plain model told the same
```

About 20 seconds each. Both are SYNTHETIC tools. They know the range in § 2 beforehand, so their score is not one of a model that starts from nothing. With 10 catalogues a world the first command gave +0.012 ± 0.003 over the best ETAS in *hidden* and −0.003 ± 0.001 in *nothing*.

The weights (0.65 MB) are `src/rupture/pipelines/pretrained_network.npz`, the prior `etas_prior.json`. `python -m rupture.pipelines.pretrained_network train --steps 10000 --work DIR --out FILE` trains them again in about 1.3 processor hours, and `python -m rupture.pipelines.etas_prior build --out FILE` makes the prior. `python -m rupture.pipelines.pretrained_run` holds the marks, the freeze, the judged run and the verdicts.
