# Brief 1, for a statistician: an interval for a mean when one rare cluster can carry most of it

*For someone who works on heavy tails, clustered data, small-sample inference or aggregate insurance losses. No seismology is needed. Reading: 15 minutes. Answering: one to two hours.*

## The question

We have 55 (or 110) counts. Each is a sum over a random number of clusters, and cluster sizes are strongly right-skewed. About half the counts are zero, and one can exceed all the others together.
**Is there a confidence interval, or a one-sided bound, for the mean that keeps its error rate at this sample size, under an assumption about the tail that one could defend?
If not, what is the least one would have to assume?**

We know the unrestricted answer is no (Bahadur & Savage 1956). The question is which restriction is reasonable, and what then works.

## Where it comes from

Two forecasts, A and B, each say beforehand how many events they expect in every window: `a[w]` and `b[w]`. Then `n[w]` events occur. The score difference is the Poisson log-likelihood ratio

    d[w] = n[w] log(a[w]/b[w]) - (a[w] - b[w])        (in nats)

and we want an interval for **theta**, the expected value of `d` averaged over the windows. If `a/b` is the same in every window, `d` is a straight line in `n`, and the task is an interval for a mean count.
The counts are not Poisson: an event can set off others, so they come in clusters.

**The model we tested on.** A window with expected count `m` holds Poisson(`m`/0.3) clusters. Each draws `x` from an exponential law with rate `beta`, cut off at 3.4, and yields Poisson(`K exp(alpha x)`) events, with `K` set so that the mean is 0.3.

| | alpha | beta | beta/alpha | variance over mean |
|---|---|---|---|---|
| "heavy" | 1.642 | 2.090 | 1.27 | 3.25 |
| "lighter" | 1.310 | 2.355 | 1.80 | 1.81 |

`beta/alpha` is the tail index of cluster size if the cut-off is removed; below 2 there is then no variance. The cut-off stands for a largest possible earthquake, whose size is itself uncertain. Both pairs were fitted to real catalogues and are uncertain too.

Five schedules: 55 or 110 windows with 0.9 expected events each ("quiet"); 55 or 110 with 30 each ("busy"); and 55 windows with 0.9 in 49 of them and 60, 20, 10, 6, 4, 3 in the other six ("uneven").

## What we tried, and how it failed

Eight nominal 95 % intervals, on 2,000 synthetic experiments a setting, with theta exactly 0. **Pass mark: in every setting, at most 129 misses of 2,000 (6.45 %) and at most 80 (4 %) on either side.** Miss rates in %, bold where the mark is failed:

| Method | quiet 55, heavy / lighter | quiet 110 | busy 55 | busy 110 | uneven 55 |
|---|---|---|---|---|---|
| Student t | **10.2** / **6.7** | **7.9** / **6.9** | 5.5 / 4.4 | 4.9 / 5.8 | **6.0** / 4.1 |
| Normal quantile (Diebold-Mariano, lag 0) | **11.1** / **7.4** | **8.3** / **7.3** | **6.1** / 5.2 | 5.4 / 6.1 | **6.8** / 5.3 |
| Bootstrap of single windows, percentile | **10.3** / **6.7** | **8.3** / **7.3** | 6.2 / 5.1 | 5.2 / 6.1 | **9.6** / **7.9** |
| Moving blocks of 2, 3, 5, 8: the best of them | **10.7** / **7.3** | **8.3** / **7.3** | **6.3** / 5.7 | 5.5 / 6.5 | **9.5** / **8.0** |
| Self-normalised subsampling | **18.7** / **14.8** | **12.7** / **11.2** | **14.2** / **14.0** | **10.7** / **10.7** | **23.4** / **22.0** |

- A method had to pass everywhere, because we could not justify choosing one after seeing how busy the period was. The t interval passes five of the ten. You may think the rule too strict; please say so.
- **The misses are lopsided.** For t in the worst setting, 197 of 203 intervals lay wholly below the truth: the rare large cluster was not in the sample. With no cut-off, t missed 31 %.
- **A one-sided t bound**, on the safer side, missed up to 4.8 % against a nominal 2.5 %, on uneven schedules.
- **A betting (e-value) bound** kept its level, but on the largest ratio of true to forecast count in any window, not on the mean. On quiet, uneven and dependent schedules it showed a factor of two in only 5 to 21 % of cases.
- **There is a ceiling.** With 55 quiet windows, even the likelihood-ratio test told the exact cluster law shows that a correct forecast beats one a factor of two off in only 38 to 62 % of cases. So nothing can help there. At 6 or 30 events a window there is room.

## Something you can run

[`example/`](example/README.md) has a page of explanation, a CSV of 2,000 x 55 synthetic counts, and one Python file (numpy and scipy only) with a function to replace. It runs in a few seconds and prints pass or fail. On its fresh draws all eight methods fail again.
(Full address: <https://github.com/dizzy1900/rupture/tree/main/docs/expert-questions/example>.)

## What we found in the literature

- **Müller, "A More Robust t-Test"** (Review of Economics and Statistics 2025, arXiv:2007.07065) [`single-study`; preprint read in part]. It gives the few largest observations an extreme-value law and the rest a normal one, and is meant for 50 or more observations or clusters,
  with a variant for 25. It is aimed at this failure. But its theory assumes a finite variance and identically distributed data, and in its own Table 1 it misses 12.2 % at n = 50 where 95 % of the population sits near zero. **Does it fit data like ours?** We have not tried it.
- Frederiksen, Matsui & Pedersen (2026, arXiv:2605.16866) [`single-study`, `preprint`] show the usual forecast-comparison test failing with infinite variance and propose subsampling, which did worst here.
- Wang & Ramdas (arXiv:2202.01250) [`single-study`; abstract only] give exact intervals once a bound on the variance is declared. How would one defend such a bound?

## What a useful answer looks like, and what we would do with it

| Answer | What we would do |
|---|---|
| "Use method M; it needs assumption X" | Write X down, freeze a new test plan, run M on the example and on harder dependent data. Use it only if it passes |
| "Only with a declared bound on cluster size (or variance)" | Ask an earthquake specialist whether the bound can be defended, and publish every interval with it |
| "Not at n = 55. You need about N" | Stop looking, report such comparisons as descriptions only, and plan for N |
| "You are asking about the wrong quantity" | Go to [brief 2](2-statistician-what-to-claim.md) |

**What it would unlock.** Today we publish no interval, no p-value and no claim that one forecast beats another. A method would lift that for busy periods and for comparisons over about 42 separate earthquake sequences, one number each.
It would not rescue quiet periods, and no waiting experiment would start the next day: they have other faults too. A reasoned "no" would be worth as much, because it ends the search.

## If you have time for one more

Our second statistic, on those 42 sequences, asks whether a model that adapts to each sequence fits better than one that does not. Its null can be simulated exactly but its likelihood is only approximate, its parameters are fitted, and the tested parameter is zero under the null, on the
boundary. We know the plain bootstrap can fail on a boundary (Andrews 2000, Econometrica 68) [`established`; abstract only]. Which simulated reference would you use?

---
*Written 2026-12-31 for an open research project on how far earthquakes can be forecast (<https://github.com/dizzy1900/rupture>). Nothing it produces is a warning. It was drafted with AI agents and no expert has checked it, so doubt it. An answer of a few lines helps, "wrong question" included. We would publish nothing you write without your consent, and would not call it a review or an endorsement.*
