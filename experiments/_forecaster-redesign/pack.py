"""Keep what the rules read from the finished batches: per programme and read, four numbers.

python experiments/_forecaster-redesign/pack.py WORK OUT.npz
"""

import sys
from pathlib import Path

import numpy as np

from rupture.pipelines import sequence_adaptation as sa

work, out = Path(sys.argv[1]), Path(sys.argv[2])
held = {}
for row, world in sa.RUNS:
    made = sa.load(work, row, world)
    gain = made["gain"].astype(np.float64)
    reads = [slice(p.start - sa.FIT_ONE, p.stop - sa.FIT_ONE) for p in sa.READS.values()]
    held[f"{row}-{world}"] = np.stack(
        [
            np.stack(
                (
                    gain[:, r].sum(axis=1),
                    gain[:, r].max(axis=1),
                    np.log([sa.wealth(d) for d in gain[:, r]]),
                    made["targets"][:, r].sum(axis=1),
                ),
                axis=1,
            )
            for r in reads
        ],
        axis=1,
    ).astype(np.float32)
np.savez_compressed(out, columns=["total", "largest", "ln_wealth", "targets"], **held)
