# Brief 1, for a statistician: an interval for a mean when one rare cluster can carry most of it

*For someone who works on heavy tails, clustered data, small-sample inference or aggregate insurance losses. No seismology is needed. Reading: 15 minutes. Answering: one to two hours.*

## The question

We have 55 (or 110) counts. Each is a sum over a random number of clusters, and cluster sizes are strongly right-skewed. In quiet periods about half the counts are zero. A few can hold most of the total.
We want a 95 % interval for the mean. Eight ordinary ones failed. Two textbook bounds hold but say little when events are few.

1. **Are those two bounds right, and is there something sharper** that still keeps its error rate at this sample size?
2. **The upper bound needs a declared limit on the variance-to-mean ratio. How would you defend such a limit**, or what weaker assumption would do?
3. **What changes when the windows depend on each other**, and when the forecasts do not differ by one constant factor?

We know that without any assumption there is no useful *upper* limit for the mean, because a rare large cluster may not have shown itself (Bahadur & Savage 1956) [`established`]. A *lower* limit needs none, because counts cannot be negative.

## Where it comes from

Two forecasts, A and B, each say beforehand how many events they expect in every window: `a[w]` and `b[w]`. Then `n[w]` events occur. The score difference is the Poisson log-likelihood ratio

    d[w] = n[w] log(a[w]/b[w]) - (a[w] - b[w])        (in nats)

and we want an interval for **theta**, the average over the windows of the expected value of `d[w]`, given what was known when window *w* began. (In the test below windows are independent, so this is a plain mean.) If `a/b` is the same in every window, `d` is a straight line in `n`, and the task is an interval for a mean count.
The counts are not Poisson: an event can set off others, so they come in clusters.

**The model we tested on.** A window with expected count `m` holds Poisson(`m`/0.3) clusters. Each draws `x` from an exponential law with rate `beta`, cut off at 3.4, and yields Poisson(`K exp(alpha x)`) events, with `K` set so that the mean is 0.3.

| | alpha | beta | beta/alpha | variance over mean |
|---|---|---|---|---|
| "heavy" | 1.642 | 2.090 | 1.27 | 3.25 |
| "lighter" | 1.310 | 2.355 | 1.80 | 1.81 |

`beta/alpha` is the tail index of cluster size if the cut-off is removed; below 2 there is then no variance. The cut-off stands for a largest possible earthquake, whose size is itself uncertain. Both pairs were fitted to real catalogues and are uncertain too.

Five schedules: 55 or 110 windows with 0.9 expected events each ("quiet"); 55 or 110 with 30 each ("busy"); and 55 windows with 0.9 in 49 of them and 60, 20, 10, 6, 4, 3 in the other six ("uneven").

## What we tried, and how it failed

**Eight nominal 95 % intervals,** on 2,000 synthetic experiments a setting, with theta exactly 0. **Pass mark: in every setting, at most 129 misses of 2,000 (6.45 %) and at most 80 (4 %) on either side.** Miss rates in %, bold where the mark is failed:

| Method | quiet 55, heavy / lighter | quiet 110 | busy 55 | busy 110 | uneven 55 |
|---|---|---|---|---|---|
| Student t | **10.2** / **6.7** | **7.9** / **6.9** | 5.5 / 4.4 | 4.9 / 5.8 | **6.0** / 4.1 |
| Normal quantile (Diebold-Mariano, lag 0) | **11.1** / **7.4** | **8.3** / **7.3** | **6.1** / 5.2 | 5.4 / 6.1 | **6.8** / 5.3 |
| Bootstrap of single windows, percentile | **10.3** / **6.7** | **8.3** / **7.3** | 6.2 / 5.1 | 5.2 / 6.1 | **9.6** / **7.9** |
| Moving blocks of 2, 3, 5, 8: the best of them | **10.7** / **7.3** | **8.3** / **7.3** | **6.3** / 5.7 | 5.5 / 6.5 | **9.5** / **8.0** |
| Self-normalised subsampling | **18.7** / **14.8** | **12.7** / **11.2** | **14.2** / **14.0** | **10.7** / **10.7** | **23.4** / **22.0** |

- A method had to pass everywhere. The t interval passes five of the ten. One could instead choose a method by the expected count, which is known beforehand; we did not, and you may think the rule too strict.
- **The misses are lopsided.** For t in the worst setting, 197 of 203 intervals lay wholly below the truth: the rare large cluster was not in the sample. With the cut-off removed (heavy, quiet 55, `K` reset), t missed 31 %.
- **A one-sided t bound**, a lower limit for theta when A expects more than B, missed up to 4.1 % against a nominal 2.5 % (4.8 % with clusters twice as large), on uneven schedules where the ratio of the forecasts varies.
- **There is a ceiling.** Take a correct forecast A and a B twice or half as high. Test "the two score equally well" at one-sided 2.5 %. With 55 quiet windows, even the likelihood-ratio test that knows the cluster law exactly succeeds in only 38 to 62 % of cases. So no method that reads only the counts
  can show a factor of two reliably there. Larger differences, more windows or busier periods leave room.

## What simple theory gives

We tried this last, while checking this page, outside any plan. Please check it. Take `a/b` constant, windows independent, `N` the total count, `M` its mean. (Expected counts may differ between windows. The lower limit also survives dependence, if `M` is the sum of the conditional means. The upper one may not.)

- **Lower limit, no tail assumption.** For a fixed `g > 0`, the product of `1 + g n[w]` has mean at most `(1 + g M/W)^W`. By Markov's inequality it exceeds 40 times that with probability at most 1/40. We average over six values of `g`.
- **Upper limit, given a declared `r` with variance at most `r M`.** For a compound Poisson total, `P(N <= M - t) <= exp(-t^2 / (2 r M))`.

With `r` = 3.25 the pair passes all ten settings, with at most 9 misses in 2,000. The price, as the share of experiments in which it shows that a correct forecast beats one twice / half as high:

| | quiet 55 | quiet 110 | busy | uneven 55 | best possible, quiet 55 |
|---|---|---|---|---|---|
| heavy | 5 % / 3 % | 21 % / 10 % | 100 % | 43 % / 0 % | 54 % / 38 % |
| lighter | 1 % / 6 % | 15 % / 18 % | 100 % | 33 % / 0 % | 62 % / 43 % |

So for busy periods and forecasts in constant proportion the difficulty may be only `r` and the dependence between windows. We cannot verify `r` from 55 windows: when we made the clusters heavier without telling the method, its misses stayed low here, but nothing guarantees that.

## Something you can run

[`example/`](example/README.md) has a page of explanation, a CSV of 2,000 x 55 synthetic counts, and one Python file (numpy and scipy only) with a function to replace. It runs in a few seconds and prints pass or fail. On its fresh draws all eight methods fail again, and the two bounds pass.
(Full address: <https://github.com/dizzy1900/rupture/tree/main/docs/expert-questions/example>.)

## What we found in the literature

- **Müller, "A More Robust t-Test"** (Review of Economics and Statistics 2025, arXiv:2007.07065) [`single-study`; preprint read in part]. It gives the few largest observations an extreme-value law and the rest a normal one, and is meant for 50 or more observations or clusters,
  with a variant for 25. It is aimed at this failure. But its theory assumes a finite variance and identically distributed data, and in its own Table 1 it misses 12.2 % at n = 50 where 95 % of the population sits near zero (the t-test there: 18.8 %). **Does it fit data like ours?** We have not tried it.
- Frederiksen, Matsui & Pedersen (2026, arXiv:2605.16866) [`single-study`, `preprint`] show the usual forecast-comparison test failing with infinite variance and propose subsampling, which did worst here.
- Wang & Ramdas (arXiv:2202.01250) [`single-study`; abstract only] give exact intervals once a bound on the variance is declared. How would one defend such a bound?

## What a useful answer looks like, and what we would do with it

| Answer | What we would do |
|---|---|
| "The two bounds are right; defend `r` like this" | Freeze a test plan, run them on simulated earthquakes where windows depend on each other, and publish every limit as a function of `r` |
| "Use method M; it needs assumption X" | The same for M, with X written down |
| "Not at n = 55. You need about N" | Stop looking, report such comparisons as descriptions only, and plan for N |
| "You are asking about the wrong quantity" | Go to [brief 2](2-statistician-what-to-claim.md) |

Nothing is used on real earthquakes before it passes such a test and the project's owner accepts it.

**What it would unlock.** Today we publish no interval, no p-value and no claim that one forecast beats another. An answer would remove one of several obstacles. It would not rescue quiet periods. Of the comparisons we have drafted, none is on a busy schedule with forecasts in constant proportion,
and they have other faults too, such as small earthquakes missing from the record. A reasoned "no" would be worth as much, because it ends the search.

## If you have time for one more

We have about 42 separate earthquake sequences (a large earthquake and what follows). For each we take the log-likelihood gain of a model that adapts to the sequence over one that does not, and add them up. Both likelihoods are only approximate, because unrecorded events are replaced by their average.
But at given parameters the null model can be simulated exactly, unrecorded events included. The parameters are fitted, and the one being tested is zero under the null, on the boundary. We know the plain bootstrap can fail on a boundary (Andrews 2000, Econometrica 68) [`established`; abstract only]. Which simulated reference would you use?

---
*Written 2026-12-31 for an open research project on how far earthquakes can be forecast (<https://github.com/dizzy1900/rupture>). Nothing it produces is a warning. It was drafted with AI agents and no expert has checked it, so doubt it. An answer of a few lines helps, "wrong question" included. We would publish nothing you write without your consent, and would not call it a review or an endorsement.*

*Tags in brackets are our judgement of a cited work: `established` (reproduced or in use for years), `widely-used`, `single-study` (one group, not repeated that we know of), `contested` (challenged in public), `negative-result`, `preprint`.*
