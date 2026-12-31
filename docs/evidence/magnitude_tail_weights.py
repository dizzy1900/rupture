"""What the choice of class weights in ADR-0080 does to expected counts. SYNTHETIC histories only.

Reads the parameters of the published fits, never an earthquake. The two histories are the invented
ones of ``rupture.pipelines.etas_tail_check``: *quiet* has 300 events, *sequence* a magnitude 7.8 half
a day before the issue. It needs the tapered calculation of ADR-0100 (pull request 51, not on main when
this was run), so it was run from the root of a copy of commit 46976c1::

    PYTHONPATH=src python THIS.py turkiye-eaf-2022 LENGTHS.json PARTS     # and nine more
    PYTHONPATH=src python THIS.py collect LENGTHS.json PARTS OUT.json

LENGTHS.json is ``docs/evidence/plate_boundary_lengths.json``.
"""

import json
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from rupture.adapters.forecasting import etas_batch as sim
from rupture.domain.magnitude_law import MagnitudeLaw, TaperComponent
from rupture.domain.magnitude_tail import declare_tail
from rupture.domain.magnitude_tail_registry import CLASS_CORNERS, TectonicClass
from rupture.pipelines import etas_batch_check as base
from rupture.pipelines import etas_tail_check as tail_check

ALPHA_OVER_BETA = (0.5, 0.6, 0.7, 0.8, 0.9)
ANOTHER_CORNER = {"OTF-band-1": 6.55}


def velocity_law(lengths, region):
    """Equation 3 of Bird & Kagan (2004): events in proportion to length times velocity."""
    row = lengths["regions"][region]["clipped"]["laws"]["velocity-scaled-event-rate"]["weights"]
    total = sum(row.values())
    corners = {c: CLASS_CORNERS[TectonicClass(c)].corner for c in row if c not in ANOTHER_CORNER}
    return MagnitudeLaw(
        label="velocity-scaled-event-rate",
        kind="tapered",
        components=tuple(
            TaperComponent(weight=w / total, corner=(corners | ANOTHER_CORNER)[c])
            for c, w in row.items()
        ),
    )


def laws_for(lengths, region):
    declared = declare_tail(tail_check.region_record(region), tail_check.CUTOFF)
    by_label = {law.label: law for law in declared.laws()}
    return {
        "none": by_label["none"],
        "length": by_label["class-mixture-taper"],
        "event-rate": by_label["class-mixture-by-event-rate"],
        "velocity-scaled": velocity_law(lengths, region),
        "length, CCB corner 0.5 lower": by_label["ccb-without-assam-1950"],
    }


def one_fit(fit, laws):
    out = {}
    for state, problem in (("quiet", base._quiet()), ("sequence", base._sequence())):
        for name, law_of_magnitudes in laws.items():
            use = None if name == "none" else law_of_magnitudes
            law = sim.EtasLaw.from_parameters(
                fit["parameters"], m_ref=fit["mc"], delta_m=0.1, m_max=None, magnitude_tail=use
            )
            row = out.setdefault(name, {})
            large = law_of_magnitudes.survival(np.array([7.8]), beta=law.beta, m_lower=law.m0)[0]
            row["branching_ratio"] = tail_check.triggering_law(law).branching_ratio
            row["one event in N reaches 7.8"] = 1.0 / float(large)
            keep = problem.sources.magnitude >= law.m0
            sources = sim.ObservedSources(
                *(
                    getattr(problem.sources, k)[keep]
                    for k in ("age_days", "latitude", "longitude", "magnitude", "weight")
                )
            )
            for days in (30.0, 365.0):
                moved = replace(problem, law=law, sources=sources, horizon_days=days)
                found = tail_check.expected(moved)
                total = moved.background_mean + float(
                    found.background_descendants.sum()
                    + found.first_generation.sum()
                    + found.later_generations.sum()
                )
                row[f"{state}, {days:g} days"] = {
                    "events": total,
                    "events of 7.8 or more": total * float(large),
                }
    return out


def california(lengths):
    """No fit of California is published: the factor on the branching ratio for assumed values."""
    record = tail_check.region_record("california")
    beta, m_lower = record.mc.b_value * math.log(10.0), record.mc.mc - 0.05
    out = {"beta": beta, "m_lower": m_lower, "note": "b and Mc of the region file; alpha assumed"}
    for name, law in laws_for(lengths, "california").items():
        large = law.survival(np.array([7.8]), beta=beta, m_lower=m_lower)[0]
        out[name] = {
            "p78_of_unbounded": float(large) / math.exp(-beta * (7.8 - m_lower)),
            "branching_ratio_over_unbounded": {
                str(r): law.branching_ratio(
                    r * beta, beta=beta, m_lower=m_lower, unbounded_branching_ratio=1.0
                )
                for r in ALPHA_OVER_BETA
            },
        }
    return out


def main():
    """One region and year per run, about 20 seconds; ``collect`` puts the parts together."""
    what, folder = sys.argv[1], Path(sys.argv[3])
    lengths = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    if what != "collect":
        region, year = what.rsplit("-", 1)
        found = one_fit(dict(tail_check.fits(region))[year], laws_for(lengths, region))
        text = json.dumps(found, indent=1, default=float)
        (folder / f"{what}.json").write_text(text, encoding="utf-8")
        return
    out = {"synthetic_histories": True, "scored": False, "code": "46976c1 (ADR-0100, proposed)"}
    for region in ("turkiye-eaf", "nepal-himalaya"):
        out[region] = {
            year: json.loads((folder / f"{region}-{year}.json").read_text(encoding="utf-8"))
            for year, _ in tail_check.fits(region)
        }
    out["california"] = california(lengths)
    text = json.dumps(out, indent=1, default=float) + "\n"
    Path(sys.argv[4]).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
