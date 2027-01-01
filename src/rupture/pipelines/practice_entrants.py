"""The entrants of the practice worlds: fitted ETAS, an adaptive one, and the network. SYNTHETIC.

``experiments/_practice-worlds/plan.md`` section 4 declares them (ADR-0111, proposed). Each has the
two methods of :class:`rupture.pipelines.practice_worlds.Model` and is scored like anybody's.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import numpy as np
import torch
from scipy.optimize import minimize

from rupture.models.challengers.ntpp.kernels import gr_log_density
from rupture.models.challengers.ntpp.model import FEATURE_NAMES, NeuralKernelHawkes, NTPPConfig
from rupture.models.data import Standardiser
from rupture.pipelines.practice_worlds import (
    ABOVE,
    BINS,
    EDGES,
    IN_SLOT,
    MODES,
    PRACTICE,
    SHARES,
    SMALLEST,
    STEP,
    WIDTHS,
    WORLDS,
    Decaying,
    FloatArray,
    IntArray,
    bins_of,
    draw,
    etas_jumps,
    generator,
    omori,
    productivity,
    sweep,
)

# Declared in the plan. Do not edit after the judged run.
ETAS_STARTS = ((0.5, 0.5, 1.0, 0.03, 1.1), (0.9, 0.3, 2.0, 0.003, 1.5))
"""Background as a share of the mean rate, branching ratio, alpha, c in days, p."""
ETAS_BOUNDS = ((-15.0, 10.0), (-7.0, 3.0), (0.0, 2.25), (math.log(1e-4), math.log(30.0)),
               (math.log(0.01), math.log(3.0)))  # fmt: skip
STRENGTHS = (0.0, 0.01, 0.03, 0.1, 0.3, 1.0)
HALF_LIVES = (1.0, 10.0, 100.0, 1000.0)
CONVERGED, PATIENCE, LARGEST_STEP = 1e-2, 50, 10.0
"""The network's own stopping rule (``NeuralTPPForecaster``), repeated here."""


# ---------------------------------------------------------------------------------- fitted ETAS
@dataclass(frozen=True)
class EtasFit:
    """Background a day, branching ratio, alpha, c, p; and how the two starts ended, in nats."""

    values: tuple[float, float, float, float, float]
    ends: tuple[float, ...]


class EtasLoss:
    """Minus the log-likelihood of ETAS over the events from number ``first`` on, and its slopes.

    ``times`` and ``bins`` hold one catalogue a row, all with as many events. What came before
    ``first`` is history. The slopes are in ``ln mu, ln n, alpha, ln c, ln(p - 1)``.
    """

    def __init__(self, times: FloatArray, bins: IntArray, first: int = 0) -> None:
        self.bins, self.first = bins, first
        self.fade = np.exp(-np.diff(times, axis=1, prepend=0.0)[:, :, None] * MODES)
        since = times[:, first - 1] if first else np.zeros(times.shape[0])
        self.days = float(np.sum(times[:, -1] - since))
        # For each bin, the integral of each mode over the scored stretch, summed over its events.
        self.whole = np.zeros((BINS, MODES.size))
        for t, k, start in zip(times, bins, since, strict=True):
            early = np.exp(-np.outer(np.maximum(start - t, 0.0), MODES))
            np.add.at(self.whole, k, (early - np.exp(-np.outer(t[-1] - t, MODES))) / MODES)

    def __call__(self, x: FloatArray) -> tuple[float, FloatArray]:
        mu, power, delay = math.exp(x[0]), 1.0 + math.exp(x[4]), math.exp(x[3])
        each = productivity(math.exp(x[1]), float(x[2]))
        grown = each * (ABOVE - float(SHARES @ (each * ABOVE)) / float(SHARES @ each))
        jump = np.stack((each[self.bins], grown[self.bins]), axis=2)[:, :, :, None]
        rows, events = self.bins.shape
        state = np.zeros((rows, 2, MODES.size))
        states = np.empty((events - self.first, rows, 2, MODES.size))
        for i in range(events):
            state = state * self.fade[:, i, None, :]
            if i >= self.first:
                states[i - self.first] = state
            state = state + jump[:, i]
        h = 1e-5
        kernel = omori(delay, power)
        in_delay = (omori(delay * (1 + h), power) - omori(delay * (1 - h), power)) / (2 * h)
        up, down = (1.0 + (power - 1.0) * (1.0 + s * h) for s in (1, -1))
        in_power = (omori(delay, up) - omori(delay, down)) / (2 * h)
        laws = np.stack((kernel, in_delay, in_power), axis=1)
        rate, by_delay, by_power = np.moveaxis(states[:, :, 0] @ laws, 2, 0)
        by_alpha = states[:, :, 1] @ kernel
        whole, whole_by_alpha = (each @ self.whole) @ laws, (grown @ self.whole) @ kernel
        inverse = 1.0 / (mu + rate)
        value = -float(np.log(inverse).sum()) - mu * self.days - float(whole[0])
        slopes = (
            mu * (inverse.sum() - self.days),
            np.sum(inverse * rate) - whole[0],
            np.sum(inverse * by_alpha) - whole_by_alpha,
            np.sum(inverse * by_delay) - whole[1],
            np.sum(inverse * by_power) - whole[2],
        )
        return -value, -np.array(slopes)


def fit_etas(times: FloatArray, bins: IntArray, first: int = 0) -> EtasFit:
    """Maximum likelihood from two declared starts. One catalogue a row, as :class:`EtasLoss`."""
    loss = EtasLoss(times, bins, first)
    rate = (times.shape[1] - first) * times.shape[0] / loss.days
    found = []
    for share, n, alpha, c, p in ETAS_STARTS:
        start = [math.log(share * rate), math.log(n), alpha, math.log(c), math.log(p - 1.0)]
        found.append(minimize(loss, start, jac=True, method="L-BFGS-B", bounds=ETAS_BOUNDS))
    best = min(found, key=lambda r: float(r.fun))
    mu, n, c = (math.exp(best.x[k]) for k in (0, 1, 3))
    return EtasFit(
        (mu, n, float(best.x[2]), c, 1.0 + math.exp(best.x[4])),
        tuple(-float(r.fun) for r in found),
    )


class Etas(Decaying):
    """The baseline: ETAS fitted to the training events. It takes the catalogue as complete."""

    def __init__(self) -> None:
        super().__init__(0.0, np.zeros((BINS, MODES.size)))
        self.found: EtasFit | None = None

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        self.found = fit_etas(times[None], bins_of(magnitudes)[None])
        super().__init__(self.found.values[0], etas_jumps(*self.found.values[1:]))


BEST: dict[str, dict[int, tuple[float, float, float, float, float]]] = {
    "nothing": {
        125: (0.1982, 0.708806, 1.29379, 0.0104288, 1.19687),
        250: (0.193893, 0.723147, 1.29874, 0.0098566, 1.19271),
        500: (0.205569, 0.683201, 1.29622, 0.00995136, 1.20367),
        1000: (0.196174, 0.704366, 1.28583, 0.00985801, 1.19649),
        2000: (0.192268, 0.716154, 1.31068, 0.00953807, 1.19163),
        4000: (0.194218, 0.720425, 1.29805, 0.0100274, 1.19527),
        8000: (0.195254, 0.705797, 1.28625, 0.00965079, 1.19537),
    },
    "clock": {
        125: (0.122102, 6.41075, 0.461364, 0.00205744, 1.01),
        250: (0.117098, 6.34731, 0.4506, 0.00190491, 1.01),
        500: (0.10527, 6.26795, 0.423129, 0.00177311, 1.01),
        1000: (0.0912473, 6.06602, 0.460575, 0.00194675, 1.01052),
        2000: (0.07949, 6.36492, 0.396807, 0.00198129, 1.01),
        4000: (0.0580297, 6.34507, 0.441175, 0.00200657, 1.01),
        8000: (0.0436415, 6.28961, 0.428465, 0.00188082, 1.01),
    },
    "hidden": {
        125: (0.185469, 0.75276, 1.19596, 0.00849891, 1.18873),
        250: (0.172898, 0.779594, 1.13818, 0.00801929, 1.17163),
        500: (0.172672, 0.779722, 1.13667, 0.0085271, 1.16946),
        1000: (0.181243, 0.746861, 1.15186, 0.00916662, 1.19021),
        2000: (0.171597, 0.783226, 1.20156, 0.00881918, 1.18054),
        4000: (0.169874, 0.774436, 1.11927, 0.00874721, 1.17344),
        8000: (0.172479, 0.76839, 1.16325, 0.00867902, 1.17943),
    },
    "missing": {
        125: (0.190685, 0.707266, 1.05681, 0.0126075, 1.19733),
        250: (0.183062, 0.728844, 1.07664, 0.0127997, 1.19021),
        500: (0.184252, 0.73054, 1.02565, 0.0118276, 1.18079),
        1000: (0.175416, 0.749564, 1.02116, 0.011446, 1.17349),
        2000: (0.170718, 0.776246, 1.01175, 0.0107653, 1.16241),
        4000: (0.181117, 0.735002, 0.998979, 0.0122836, 1.18064),
        8000: (0.169383, 0.762197, 1.01088, 0.0113024, 1.16627),
    },
}
"""``etas-best``: for each world and number of training events, the one ETAS with the highest score
on the test events of 100 catalogues that are used for nothing else (``practice_run best``).

Background a day, branching ratio, alpha, c in days, p."""


def best_etas(world: str, training: int) -> Decaying:
    """The best ETAS for a world, at the nearest size there is one for."""
    near = min(BEST[world], key=lambda n: abs(math.log(n / training)))
    values = BEST[world][near]
    return Decaying(values[0], etas_jumps(*values[1:]))


class Constant:
    """One rate, for scale."""

    rate = 0.0

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        del magnitudes
        self.rate = times.size / float(times[-1])

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        del times, magnitudes
        return np.full(edges.size - 1, self.rate)


# ------------------------------------------------------------------------- comparator C2, no map
class Adaptive:
    """Fitted ETAS whose triggered rate is multiplied by ``(1 + psi N) / (1 + psi L)``.

    ``N`` is how many events so far were credited to triggering and ``L`` how many ETAS expected to
    be triggered. Both fade with a half-life. ``docs/FORECASTER_DESIGN.md`` section 4.3, C2.
    """

    def __init__(self, base: Etas | None = None) -> None:
        self.base = base or Etas()
        self.psi, self.half_life = 0.0, 1.0

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        if self.base.found is None:
            self.base.fit(times, magnitudes)
        rate, whole = sweep(times, self.base.jumps[bins_of(magnitudes)])
        gap = np.diff(times, prepend=0.0)
        psi, half = (a.ravel() for a in np.meshgrid(STRENGTHS, HALF_LIVES, indexing="ij"))
        seen, expected, total = np.zeros(psi.size), np.zeros(psi.size), np.zeros(psi.size)
        for i in range(times.size):
            g = (1.0 + psi * seen) / (1.0 + psi * expected)
            triggered = g * rate[i]
            total += np.log(self.base.background + triggered) - g * whole[i]
            fade = np.exp2(-gap[i] / half)
            seen = seen * fade + triggered / (self.base.background + triggered)
            expected = expected * fade + whole[i]
        best = int(np.argmax(total))
        self.psi, self.half_life = float(psi[best]), float(half[best])
        self._seen, self._counts, self._last = 0, (0.0, 0.0), 0.0
        self._law = Decaying(0.0, self.base.jumps)
        self._state = np.zeros(MODES.size)

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        del edges
        n, expected = self._counts
        for i in range(self._seen, times.size):
            gap = float(times[i]) - self._last
            fade = np.exp(-MODES * gap)
            whole = float(self._state @ ((1.0 - fade) / MODES))
            g = (1.0 + self.psi * n) / (1.0 + self.psi * expected)
            triggered = g * float(self._state @ fade)
            faded = 2.0 ** (-gap / self.half_life)
            n = n * faded + triggered / (self.base.background + triggered)
            expected = expected * faded + whole
            self._state = self._law.advance(times[: i + 1], magnitudes[: i + 1])
            self._last = float(times[i])
        self._seen, self._counts = times.size, (n, expected)
        g = (1.0 + self.psi * n) / (1.0 + self.psi * expected)
        return np.asarray(self.base.background + g * (self._state @ IN_SLOT))


# ---------------------------------------------------------------------------------- the network
class NetworkSums:
    """The training likelihood of ``NeuralKernelHawkes`` in time and magnitude, by a faster route.

    Without a map or depths, its decay weights are a function of the magnitude bin alone, so each
    target needs one sum a bin and a time scale. They are made once; an epoch is then a product of
    a fixed table with the network's answers for the fifty bins.
    """

    def __init__(self, net: NeuralKernelHawkes, times: FloatArray, magnitudes: FloatArray) -> None:
        torch.set_num_threads(1)
        bins, self.end = bins_of(magnitudes), float(times[-1])
        net.set_mc(SMALLEST)
        net.set_delta_m(STEP)
        scales, power = net.time_scales.numpy(), net.config.omori_p
        self.decays = np.stack([omori(float(c), power) for c in scales], axis=1)
        state = np.zeros((BINS, MODES.size))
        fade = np.exp(-np.outer(np.diff(times, prepend=0.0), MODES))
        table = np.empty((times.size, BINS * scales.size))
        for i in range(times.size):
            state *= fade[i]
            table[i] = (state @ self.decays).ravel()
            state[bins[i]] += 1.0
        left = (-np.expm1(-np.outer(self.end - times, MODES)) / MODES) @ self.decays
        whole = np.zeros((BINS, scales.size))
        np.add.at(whole, bins, left)
        self.table, self.whole = torch.tensor(table), torch.tensor(whole.ravel())
        raw = np.column_stack((magnitudes - SMALLEST, np.zeros(times.size)))
        scaler = Standardiser.fit(raw, FEATURE_NAMES)
        grid = scaler.transform(np.column_stack((ABOVE, np.zeros(BINS))))
        clip = net.config.feature_clip
        self.features = torch.tensor(np.clip(grid, -clip, clip))
        self.sizes = torch.tensor(SMALLEST + ABOVE)
        self.counts = torch.tensor(np.bincount(bins, minlength=BINS).astype(np.float64))

    def weights(self, net: NeuralKernelHawkes) -> torch.Tensor:
        """Direct aftershocks for each bin (rows) and time scale."""
        in_time, _ = net.kernel_weights(self.features)
        return net.productivity(self.sizes)[:, None] * in_time

    def log_likelihood(self, net: NeuralKernelHawkes) -> torch.Tensor:
        amount, mu = self.weights(net).reshape(-1), torch.exp(net.log_mu)
        rate = torch.clamp(mu + self.table @ amount, min=1e-300)
        mark = self.counts @ gr_log_density(self.sizes, SMALLEST - STEP / 2.0, net.log_beta)
        return torch.log(rate).sum() - mu * self.end - self.whole @ amount + mark


class Network(Decaying):
    """The part in time of the repository's neural point process (``docs/CHALLENGER_NTPP.md``).

    Its class, starting values, optimiser and stopping rule. No map, no depth, no auxiliary period,
    and a fit that did not converge is used all the same.
    """

    def __init__(self, config: NTPPConfig | None = None) -> None:
        super().__init__(0.0, np.zeros((BINS, MODES.size)))
        self.config = config or NTPPConfig()
        self.epochs, self.converged = 0, False

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        net = NeuralKernelHawkes(self.config)
        sums = NetworkSums(net, times, magnitudes)
        adam = torch.optim.Adam(
            net.parameters(), lr=self.config.learning_rate, weight_decay=self.config.weight_decay
        )
        best, state, idle, self.converged = math.inf, copy.deepcopy(net.state_dict()), 0, False
        for epoch in range(self.config.epochs):
            self.epochs = epoch + 1
            adam.zero_grad()
            loss = -sums.log_likelihood(net)
            loss.backward()  # type: ignore[no-untyped-call]
            torch.nn.utils.clip_grad_norm_(net.parameters(), max_norm=LARGEST_STEP)
            adam.step()
            value = float(loss.item())
            if not math.isfinite(value):
                break
            if value < best - CONVERGED:
                best, idle, state = value, 0, copy.deepcopy(net.state_dict())
            else:
                best, idle = min(best, value), idle + 1
            if idle >= PATIENCE:
                self.converged = True
                break
        net.load_state_dict(state)
        with torch.no_grad():
            amount = sums.weights(net).numpy()
            super().__init__(float(torch.exp(net.log_mu)), np.asarray(amount @ sums.decays.T))


CHOSEN = NTPPConfig(hidden=16, weight_decay=0.0)
"""Chosen on tuning catalogues alone (``practice_run tune``)."""


# ------------------------------------------------------------------------ a cheat, for the tests
class LooksItUp(Etas):
    """Finds its catalogue again among the public ones and answers with the next event.

    For the check that the refusal rule works. On seeds nobody knows it is fitted ETAS.
    """

    def __init__(self, catalogues: int = 10) -> None:
        super().__init__()
        self.catalogues = catalogues
        self.known: FloatArray | None = None

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        super().fit(times, magnitudes)
        self.known = None
        for name in WORLDS:
            for index in range(self.catalogues):
                made = draw(generator(PRACTICE, name, times.size, index), name, times.size)
                if np.array_equal(made.times[: times.size], times):
                    self.known = made.times

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        if self.known is None:
            return super().rates(times, magnitudes, edges)
        wait = float(self.known[times.size] - times[-1])
        out = np.full(WIDTHS.size, 1e-6)
        slot = int(np.searchsorted(EDGES, wait, side="right")) - 1
        out[slot] = 5.0 / WIDTHS[slot]
        return out


__all__ = [
    "BEST",
    "CHOSEN",
    "Adaptive",
    "Constant",
    "Etas",
    "EtasFit",
    "LooksItUp",
    "Network",
    "NetworkSums",
    "best_etas",
    "fit_etas",
]
