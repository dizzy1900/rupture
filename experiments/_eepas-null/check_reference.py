"""Mark K1: the models as fitted on three full-size worlds, against the slow reference.

    python experiments/_eepas-null/check_reference.py OUT.json

SYNTHETIC. Run from the repository's root. Worlds have their own seeds and are not judged.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path.cwd()))

from tests.unit.models import eepas_reference as slow

from rupture.models.eepas.rates import M_INPUT, M_TARGET, aftershock_weights
from rupture.pipelines import eepas_null as null
from rupture.pipelines.eepas_worlds import LAWS, Geography, simulate

START, SPLIT, PAPER = (null.YEAR * y for y in (null.FIT_FROM, null.FIT_TO, null.PAPER_TO))


def one(name: str, world: int, settings: dict[str, Any]) -> dict[str, float]:
    geography = Geography(*settings["geographies"][0])
    rate, keep = settings["background_a_year"][name], settings["keep_small"][name]
    c = simulate(null.generator(400, world), LAWS[name], geography, rate, keep).catalog
    models, weights = null.fit_models(c, weighted=True)
    targets, arms = null.arms(c, models, weights, SPLIT, PAPER)
    b, be = models.beta, models.beta_eep
    etas = {}
    for label, m in (("SMAP", models.static), ("LETAS", models.etas)):
        etas[label] = {"A": m.a, "S": m.s, "kappa": m.kappa, "alpha": m.alpha, "p": m.p}
    maps = {}
    for label, q in (("PPE", models.ppe), ("PPE-all", models.ppe_all)):
        maps[label] = {"a": q.a, "d": q.d, "s": q.s, "m_from": q.m_from}
    out: dict[str, float] = {}

    def note(label: str, fast: Any, expected: Any) -> None:
        gap = np.max(np.abs(np.asarray(fast) / np.asarray(expected) - 1.0))
        out[label] = float(gap)

    def at(function: Any, **names: Any) -> np.ndarray[Any, Any]:
        rows = zip(targets.t, targets.m, targets.xyz, strict=True)
        return np.asarray([function(c.t, c.m, c.xyz, t, m, x, **names) for t, m, x in rows])

    background = {}
    for label, names in maps.items():
        logs = at(slow.log_rate_ppe, beta=b, **names)
        background[label] = np.exp(logs), slow.integral_ppe(c.t, c.m, SPLIT, PAPER, **names)
        note(f"{label} rate", np.exp(arms[label].log_rate), np.exp(logs))
        note(f"{label} count", arms[label].count_to(PAPER), background[label][1])
    for label, names in etas.items():
        d, z0 = (models.static.d, 20.0) if label == "SMAP" else (models.etas.d, models.etas.z0)
        rate_ = at(slow.rate_etas, D=d, z0=z0, beta_eep=be, **names)
        background[label] = (
            rate_, slow.integral_etas(c.t, c.m, SPLIT, PAPER, beta_eep=be, **names),
        )  # fmt: skip
        note(f"{label} rate", np.exp(arms[label].log_rate), rate_)
        note(f"{label} count", arms[label].count_to(PAPER), background[label][1])
    early = c.t < SPLIT
    ppe = models.ppe
    slow_weights = slow.weights_w(c.t, c.m, c.xyz, a=ppe.a, d=ppe.d, s=ppe.s, beta=b, beta_eep=be)
    note("weights", aftershock_weights(c, ppe, beta=b, beta_eep=be) + 1.0, slow_weights + 1.0)
    for label, m, base, w in (
        ("EEPAS", models.eepas, "PPE", None),
        ("EEPAS-S", models.eepas_static, "SMAP", None),
        ("EEPAS-W", models.eepas_weighted, "PPE", slow_weights),
    ):
        assert m is not None
        mean = 1.0 if w is None else float(w[early].mean())
        names = {"aM": m.a_m, "aT": m.a_t, "mu": m.mu, "beta_eep": be}
        names |= {"weights": w, "mean_weight": mean}
        rate_ = m.mu * background[base][0]
        rate_ += at(slow.rate_transient, sigA=m.sigma_a, bA=m.b_a, **names)
        count = m.mu * background[base][1]
        count += slow.integral_transient(c.t, c.m, SPLIT, PAPER, **names)
        note(f"{label} rate", np.exp(arms[label].log_rate), rate_)
        note(f"{label} count", arms[label].count_to(PAPER), count)
    # The likelihood the lagged ETAS is fitted to, on the last two years of the fit window
    m = models.etas
    x = [
        np.log(m.a),
        np.log(m.d),
        np.log(m.s),
        np.log(m.kappa),
        m.alpha,
        np.log(m.p - 1),
        np.log(m.z0),
    ]
    begin = SPLIT - 2.0 * null.YEAR
    loss = null.fit.etas_objective(c, begin, SPLIT, trigger=True)(np.asarray(x))[0]
    note("ETAS likelihood", -loss, slow.etas_loglik_595(
        c.t, c.m, c.xyz, begin, SPLIT, D=m.d, z0=m.z0, **etas["LETAS"]))  # fmt: skip
    out["targets"], out["inputs"] = int((targets.m >= M_TARGET).sum()), int((c.m >= M_INPUT).sum())
    return out


def main() -> None:
    settings = json.loads(null.SETTINGS.read_text())
    rows = {f"{name}-{k}": one(name, k, settings) for k, name in enumerate("PCB")}
    worst = max(
        v for row in rows.values() for k, v in row.items() if k not in ("targets", "inputs")
    )
    Path(sys.argv[1]).write_text(
        json.dumps({"worst": worst, "passed": worst <= 1e-8, "worlds": rows}, indent=1) + "\n"
    )


if __name__ == "__main__":
    main()
