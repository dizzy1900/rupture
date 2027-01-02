"""SYNTHETIC. The rival: ETAS fitted with a pull to the middle of the told range, refitted as it goes."""
import numpy as np
from scipy.optimize import minimize
from rupture.pipelines.practice_worlds import ABOVE, MODES, Decaying, bins_of, omori, productivity

# ln mu, n, alpha, log10 c, p, slope of log10 c with magnitude: middle and spread of random_law
W = np.sqrt(1 / 12)
MID = np.array([0.5 * np.log(0.05), 0.6, 1.35, -2.0, 1.25, 0.25])
SD = np.array([np.log(20) * W, 0.6 * W, 1.3 * W, 2 * W, 0.4 * W, 0.3227])
LOW = (np.array([-9.0, 0.02, 0.0, -5.0, 1.01, 0.0]) - MID) / SD
HIGH = (np.array([4.0, 3.0, 3.0, 1.5, 3.0, 1.0]) - MID) / SD


def law(z, d):
    x = MID[:d] + SD[:d] * z
    grow = x[5] if d == 6 else 0.0
    c = np.minimum(10.0 ** (x[3] + grow * ABOVE), 10.0)
    k = omori(c[:, None], x[4]) if grow else omori(c[0], x[4])[None]
    return np.exp(x[0]), productivity(x[1], x[2])[:, None] * k


def omori(c, p):  # as practice_worlds.omori, for many c at once
    from scipy.special import gammaln
    from rupture.pipelines.practice_worlds import MODE_STEP
    return MODE_STEP * (p - 1) * np.exp(p * np.log(MODES) - MODES * c - gammaln(p) + (p - 1) * np.log(c))


class Rival(Decaying):
    def __init__(self, d=5, every=50):
        self.d, self.every = d, every

    def fit(self, times, magnitudes, start=None):
        d, k, step = self.d, bins_of(magnitudes), 1e-5
        fade = np.exp(-np.outer(np.diff(times, prepend=0.0), MODES))
        whole = np.zeros((50, MODES.size))
        np.add.at(whole, k, -np.expm1(-np.outer(times[-1] - times, MODES)) / MODES)

        def loss(z):  # minus log-likelihood plus half the squared distance from the middle
            mu, jump = zip(*(law(q, d) for q in np.vstack((z, z + step * np.eye(d)))))
            mu, jump = np.array(mu), np.stack(jump)
            each = jump[:, k].transpose(1, 0, 2)
            state, rate = np.zeros((d + 1, MODES.size)), np.empty((times.size, d + 1))
            for i in range(times.size):
                state *= fade[i]
                rate[i] = state.sum(1)
                state += each[i]
            f = mu * times[-1] + np.einsum("bkm,km->b", jump, whole) - np.log(mu + rate).sum(0)
            return f[0] + z @ z / 2, (f[1:] - f[0]) / step + z

        first = np.zeros(d) if start is None else start
        self.z = minimize(loss, first, jac=True, method="L-BFGS-B",
                          bounds=list(zip(LOW[:d], HIGH[:d])), options={"ftol": 1e-7}).x
        self.fitted = times.size
        Decaying.__init__(self, *law(self.z, d))

    def rates(self, times, magnitudes, edges):
        if self.every and times.size >= self.fitted + self.every:
            self.fit(times, magnitudes, self.z)
        return Decaying.rates(self, times, magnitudes, edges)
