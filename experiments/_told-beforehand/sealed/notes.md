# Notes on the three sealed worlds (SYNTHETIC)

Laws tried: 5 (three versions of world-a, one of world-b, one of world-c).
Checks: integrals on 100 catalogues of 1,000 (seeds [1, s]); waits, rates, order on 200 of 2,500
(seeds [2, s]); gain on 40 of 1,500 (seeds [3, s]). The same seeds serve both factors, so the two
factors' exactness checks are nearly the same sample, not two independent ones.
"Rate" is pooled: all events over all days; the range over single catalogues follows it.

## world-a: KIND "lot"
ETAS with a log-normal factor for each event, mean 1, sd of its logarithm 2.5; c = 2 days; p = 2.5;
branching 0.6, alpha 0.9, background 0.3 a day times the factor. `hidden` is the recorded events'
factors. Outside in three numbers: sd, c, p.
- 0.8: KS p 0.058, mean 1.0066 (+2.07 se); longest wait 48.8 d; rate 0.537 (0.371 to 2.734)
- 1.25: KS p 0.042, mean 1.0068 (+2.14 se); longest wait 31.3 d; rate 0.839 (0.580 to 4.260)
- Extra, 500 other catalogues of 1,000 at 0.8: KS p 0.163, mean 0.9988 (-0.87 se)

Earlier versions, both replaced:
1. sd 2.6, c 1, p 2.4, branching 0.7, alpha 1.2. Passed (KS p 0.488, 0.525; pooled rate 0.613,
   0.958) but single catalogues reached 27 and 42 events a day. The brief does not say whether the
   limit of 20 is pooled or for each catalogue, so I changed it to satisfy both readings.
2. sd 2.4, c 2, p 2.4, branching 0.6, alpha 0.8. FAILED check 1 at 1.25: KS p 0.001, mean +2.74 se
   (at 0.8: KS p 0.010, +2.82 se). On 500 other catalogues it gave KS p 0.953, mean 1.0002
   (+0.11 se), so this looks like chance, not an error in the code. It was changed all the same, as
   the brief says. The final version was checked on the same seeds and passes, but not by much.

## world-b: KIND "kind"
A stress-release background plus ordinary ETAS aftershocks. The logarithm of the background rate
climbs steadily and falls at every event (aftershocks too) by an amount proportional to
10^(0.5 (m - 2.5)), 0.3 on average. Its speed is set so the background averages 0.4 a day times the
factor in the long run. Aftershocks: branching 0.4, alpha 1.3, c 0.01, p 1.2. `hidden` is None.
Past events make later background events less likely; nothing in the table does that. The logarithm
starts at 0 on day 0.
- 0.8: KS p 0.328, mean 0.9953 (-1.50 se); longest wait 169.1 d; rate 0.534 (0.476 to 0.569)
  Gain over best ETAS 0.1320 (se 0.0067). ETAS mu 0.394, n 0.251, alpha 1.209, c 0.0212, p 1.593
- 1.25: KS p 0.100, mean 0.9951 (-1.55 se); longest wait 119.0 d; rate 0.835 (0.745 to 0.889)
  Gain over best ETAS 0.1259 (se 0.0064). ETAS mu 0.629, n 0.235, alpha 1.204, c 0.0245, p 1.725
- Extra, 500 other catalogues of 1,000 at 1.25: KS p 0.724, mean 1.0000 (+0.03 se)

## world-c: KIND "little"
Plain ETAS, background 0.25 a day times the factor, branching 0.55, alpha 2.2, c 0.02, p 1.55.
`hidden` is None. Outside in two numbers, alpha and p, each by a little.
- 0.8: KS p 0.359, mean 0.9999 (-0.04 se); longest wait 64.5 d; rate 0.395 (0.275 to 8.985)
- 1.25: KS p 0.299, mean 1.0000 (-0.01 se); longest wait 41.3 d; rate 0.616 (0.430 to 13.814)
- Extra, 500 other catalogues of 1,000: at 1.25 KS p 0.121, mean 1.0027 (+1.93 se); at 0.8 KS p
  0.627, mean 0.9993 (-0.50 se)

## All three
Times strictly increasing, same seed same catalogue, at both factors. A draw of 2,500 took at most
0.014 s on average and log_density of them at most 0.05 s. The sums over past events are exact, not
the mixture of exponentials of practice_worlds.
