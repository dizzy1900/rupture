# The independent recalculation (SYNTHETIC)

2027-01-01. An agent that saw neither the program nor its results got the description below and wrote its own program. It calculated each chance by a
convolution on a grid and simulated it again with 400,000 or 1,000,000 trials; the two agreed within about 1.8 standard errors. Its program was not kept.

**Description.** True Mw has density proportional to 10^(-b m), b = 1, from far below 4.6. An event is a target if its *reported* Mw is at least 4.6. Reported (A): mb
rounded to one decimal, converted by Mw = round(0.85 mb + 1.03, 2), for mb up to 6.2; larger ones as Mw to one decimal. (B): Mw to one decimal. (C): half of the targets follow A's
distribution, half B's. Magnitude bins have width w from 4.6 to 8.95, the last one open. The reference gives each bin its Gutenberg-Richter share with b = 1. The copy gives 0.99 times the
exact probability that a target is reported there plus 0.01 times the reference's share. An event scores ln(copy / reference). A month holds n targets, n being 1:32, 2:7, 3:2, 4:3, 5:1, 6:1, 7:2, 12:1,
22:1, 160:1 out of 51, and scores their mean. A claim over N months is supported if at least K months score above 0.00001 and the scores add up to ln(1/alpha) or more, with
alpha = 0.05 x 6 / pi^2 and K the smallest k with P(Binomial(N, 1/2) >= k) <= alpha.

| Case | N | Recalculated | Ours, lower and upper |
|---|---|---|---|
| A, w = 0.1 | 20 | 0.02276 | 0.02272, 0.02280 |
| A, w = 0.1 | 33 | 0.03611 | 0.03612, 0.03615 |
| A, w = 0.1 | 69 | 0.07256 | 0.07264, 0.07265 |
| A, w = 0.1 | 108 | 0.07631 | 0.07642, 0.07644 |
| A, w = 0.02 | 33 | 1 | 1, 1 |
| C, w = 0.05 | 33 | 0.48778 | 0.48787, 0.48787 |
| C, w = 0.05 | 108 | 0.96100 | 0.96104, 0.96104 |
| C, w = 0.1 | 33 | 0.00034 | 0.00034, 0.00035 |
| Scores normal, mean 0.2, variance 0.4 | 33 | 0.45174 | 0.45104, 0.45176 |
| The same | 69 | 0.83575 | 0.83514, 0.83576 |
| Two halves, gap 0.3, independent | 33 | 0.14966 | 0.14926, 0.15015 |
| The same | 69 | 0.54668 | 0.54575, 0.54752 |
| Two halves, gap 0.0925, independent | 108 | 0.00099 | 0.00097, 0.00105 |

Its K are ours: 15, 23, 34, 43 and 65 for 20, 33, 53, 69 and 108 months.

**Ties.** For every odd tenth of mb the converted value ends in 5 thousandths, and which way it goes decides its bin. Both programs use Python's `round`, as the verifier does.
With all ties rounded down, case A with w = 0.1 gives 0.0288, 0.0519, 0.1157 and 0.1347 in place of the first four rows.
