"""SYNTHETIC, unjudged: is the K7 miss in PG noise? Fresh cases from batches 1000 on."""
import json
import sys

import numpy as np

from rupture.pipelines import waveform_null as wn
from rupture.pipelines import waveform_null_judge as judge

out = {}
for name, batches in (("PG-71", 60), ("PG-0", 60)):
    cell = next(c for c in wn.CELLS if c.name == name)
    f2, o2, f3, o3 = [], [], [], []
    for b in range(1000, 1000 + batches):
        made = wn.first_stage(cell, b)
        done, _ = wn.second_stage(cell, b, made, np.zeros(made["m1"].size, dtype=bool))
        lab = made["label"]
        f2.append(done["n2"][lab == 1]); o2.append(done["n2"][lab == 0])
        f3.append(done["n3"][lab == 1]); o3.append(done["n3"][lab == 0])
    f2, o2, f3, o3 = (np.concatenate(x).astype(float) for x in (f2, o2, f3, o3))
    rng = np.random.default_rng(5)
    row = {"cases": int(batches * 2000), "foreshock": int(f2.size),
           "n2_p57_all": judge.p_split(f2, o2), "n3_p57_all": judge.p_split(f3, o3)}
    # the spread of the estimate at the judged size: pools of 900 foreshock cases and 4,000 others
    parts2, parts3 = [], []
    for _ in range(40):
        i = rng.choice(f2.size, 900, replace=False); j = rng.choice(o2.size, 4000, replace=False)
        parts2.append(judge.p_split(f2[i], o2[j])); parts3.append(judge.p_split(f3[i], o3[j]))
    row["n2_p57_pools_of_900"] = [float(np.percentile(parts2, q)) for q in (2.5, 50, 97.5)]
    row["n3_p57_pools_of_900"] = [float(np.percentile(parts3, q)) for q in (2.5, 50, 97.5)]
    out[name] = row
json.dump(out, sys.stdout, indent=1)
