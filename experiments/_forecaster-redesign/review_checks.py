"""Three checks made AFTER the result, for the independent review. SYNTHETIC; they judge nothing.

python experiments/_forecaster-redesign/review_checks.py OUT.json
"""

import json
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from rupture.pipelines import sequence_adaptation as sa

SEED = 20270302
ONE = np.array([[1.0, 0.1]])
out: dict = {"synthetic": True, "after_the_result": True, "code": sa.code_hash()}

# 1. ETAS-I exactly true, nothing fitted, psi 0.1: does one large sequence reach ln 40 alone?
rows = {}
for r, (row, n) in enumerate((("R44", 1500), ("R78", 300))):
    law = sa.Law(sa.ROWS[row])
    for size in (6.5, 7.3):
        rng = np.random.default_rng([SEED, 1, r, int(10 * size)])
        draw = sa.draw_sequences(rng, law, sa.WORLDS["N0"], np.full(n, size - sa.M_REF))
        for name, everything in (("thinned", False), ("all recorded", True)):
            steps = sa.all_steps(law, draw, sa.WORLDS["N0"], everything=everything)
            d = sa.gains(steps, np.ones((n, 3)), ONE)[:, 0]
            share = float(np.mean(d >= sa.CLAIM))
            rows[f"{row} M{size} {name}"] = {
                "sequences": n,
                "share_at_ln40": share,
                "standard_error": math.sqrt(share * (1 - share) / n),
                "largest": float(d.max()),
                "mean": float(d.mean()),
            }
out["one_sequence_when_etas_i_is_true"] = rows


# 2. N3 in R44 when the factor may rise to 1.7 and not only to 0.98 / branching ratio
class Wider(sa.Law):
    def __init__(self, row: sa.Row) -> None:
        super().__init__(row)
        self.row = replace(row, branching=0.98 / 1.7)


held, sa.Law = sa.Law, Wider
parts = [sa.make_batch("R44", "N3", 900 + b)["gain"].astype(float) for b in range(8)]
sa.Law = held
gain = np.concatenate(parts)
out["n3_r44_factor_up_to_1.7"] = {"programmes": len(gain)} | {
    read: {
        rule: sum(sa.judge(d)[rule] for d in gain[:, p.start - sa.FIT_ONE : p.stop - sa.FIT_ONE])
        for rule in ("L1", "L2", "SEQ-BET")
    }
    | {"mean_gain_per_sequence": float(gain[:, p.start - sa.FIT_ONE : p.stop - sa.FIT_ONE].mean())}
    for read, p in sa.READS.items()
}

# 3. What the clip leaves of a lognormal factor
z = np.random.default_rng([SEED, 3]).normal(size=400_000)
out["clipped_factor"] = {}
for row in ("R44", "R78"):
    top = 0.98 / sa.ROWS[row].branching
    for sigma in (0.14, 0.5, 0.73, 0.77):
        s = np.clip(np.exp(sigma * z - sigma**2 / 2), 0.25, top)
        out["clipped_factor"][f"{row} sigma {sigma}"] = {
            "highest": top,
            "mean": float(s.mean()),
            "sd_of_log": float(np.log(s).std()),
            "share_at_highest": float(np.mean(s >= top)),
        }
Path(sys.argv[1]).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
print(json.dumps(out, indent=1))
