"""Replay the ledger on committed real catalogues. A rehearsal of the machinery, not a result.

The windows are in the past, the snapshots are cut from files downloaded in 2026 and therefore
hold values revised long after the windows, and the clock is simulated. Every entry says
``dry-run`` and the verifier refuses to call any of it evidence. One slot is skipped on purpose so
that a gap appears.
"""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from rupture.domain import FitResult, MagnitudePolicy, Region, TectonicSetting
from rupture.prospective import verifier as v
from rupture.prospective.ledger import Claim, Ledger, Plan, RegionPlan
from rupture.prospective.snapshot import cut

TEMPERED = {"type": "tempered", "power": 0.9}
CUT = "DRY RUN: cut from a committed {} fixture downloaded in 2026"


def _smoothed(regions: dict[str, float], **extra: float) -> dict[str, Any]:
    params = {r: {"mc": mc, **extra} for r, mc in regions.items()}
    return {"type": "smoothed-poisson", "gap_rule": "declared-empty", "regions": params}


def california(repo: Path, ledger: Ledger, n_simulations: int) -> tuple[Plan, bytes]:
    """ETAS against the smoothed floor over the box of the committed 2018-2019 fixture."""
    here = repo / "tests" / "fixtures" / "forecasting"
    raw = (here / "comcat-california-2018-2019-m3.geojson").read_bytes()
    region = Region(
        id="california-fixture",
        name="California fixture box (dry run only)",
        polygon=((-122.0, 32.0), (-114.0, 32.0), (-114.0, 37.5), (-122.0, 37.5)),
        depth_max_km=30.0,
        tectonic_setting=TectonicSetting.TRANSFORM,
        target_min_magnitude=3.95,
        magnitude_policy=MagnitudePolicy.NETWORK_PREFERRED_AS_MW,
    )
    start, t0 = datetime(2018, 1, 1, tzinfo=UTC), datetime(2019, 7, 1, tzinfo=UTC)
    base_end = t0 - timedelta(days=30)
    fit = FitResult.model_validate_json((here / "fit-2019-07-01" / "fit_result.json").read_bytes())
    ref = ledger.put("c01/registration/etas-fit.json", v.canonical(fit.model_dump(mode="json")))
    etas = {
        "type": "etas-mizrahi", "gap_rule": "declared-empty", "n_simulations": n_simulations,
        "seed": 20190701, "regions": {region.id: {"fit": ref}},
    }  # fmt: skip
    models = {
        "etas": etas,
        "smoothed": _smoothed({region.id: 3.0}),
        "smoothed-tempered": {**TEMPERED, "base": "smoothed"},
    }
    base = cut(raw, start, base_end, fetched_at=base_end, note=CUT.format("california"))
    claim = Claim(
        "etas-beats-smoothed", "etas", "smoothed", (region.id,), 6, ("smoothed-tempered",)
    )
    plan = Plan(
        "dry-run", t0, [RegionPlan(region, start, base, base_end, 3.0)], models, [claim],
        code_commit="dry-run", n_slots=6,
    )  # fmt: skip
    return plan, raw


def turkiye(repo: Path, ledger: Ledger, n_simulations: int) -> tuple[Plan, bytes]:
    """A whole 36-slot term in a sparse region, with two deterministic models."""
    del ledger, n_simulations
    raw = (repo / "tests/fixtures/aftershock/comcat-turkiye-2013-2023-m3.8.geojson").read_bytes()
    region = Region.model_validate_json(
        (repo / "data/regions/turkiye-eaf/region.json").read_bytes()
    )
    start, t0 = datetime(2013, 1, 1, tzinfo=UTC), datetime(2020, 3, 1, tzinfo=UTC)
    base_end = t0 - timedelta(days=30)
    models = {
        "smoothed": _smoothed({region.id: 4.6}),
        "broad": _smoothed({region.id: 4.6}, sigma_deg=1.0),
        "broad-tempered": {**TEMPERED, "base": "broad"},
    }
    base = cut(raw, start, base_end, fetched_at=base_end, note=CUT.format("turkiye"))
    claim = Claim(
        "smoothed-beats-broad", "smoothed", "broad", (region.id,), 15, ("broad-tempered",)
    )
    plan = Plan(
        "dry-run", t0, [RegionPlan(region, start, base, base_end, 3.8)], models, [claim],
        code_commit="dry-run",
    )  # fmt: skip
    return plan, raw


CASES: dict[str, Callable[[Path, Ledger, int], tuple[Plan, bytes]]] = {
    "california": california,
    "turkiye": turkiye,
}


def run(
    repo: Path, root: Path, *, case: str = "california", n_simulations: int = 1000,
    skip: tuple[int, ...] = (3,), max_slots: int | None = None,
) -> dict[str, Any]:  # fmt: skip
    """Register, issue every slot but the skipped ones, score them all, and measure the cost."""
    ledger = Ledger(root)
    if root.exists() and any(root.iterdir()):
        msg = f"{root} is not empty"
        raise FileExistsError(msg)
    plan, raw = CASES[case](repo, ledger, n_simulations)
    ledger.register(plan, plan.t0 - timedelta(days=v.TERMS["min_notice_days"]))
    rp = plan.regions[0]
    slots = v.calendar(ledger.registration())[:max_slots]
    seconds, sizes = [], []
    for s in slots:
        if s.index in skip:
            continue
        now = s.start - timedelta(hours=6)
        note = CUT.format(case)
        began = time.perf_counter()
        shot = cut(raw, rp.base_end, now, fetched_at=now, note=note)
        e = ledger.issue({rp.region.id: shot}, now)
        seconds.append(round(time.perf_counter() - began, 2))
        sizes.append(_stored(root, e))
    late = datetime(2026, 9, 3, tzinfo=UTC)
    began = time.perf_counter()
    for s in slots:
        got = cut(raw, s.start - timedelta(days=1), s.end + timedelta(days=1), fetched_at=late,
                  note="DRY RUN: committed fixture")  # fmt: skip
        ledger.score(s.index, {rp.region.id: got}, late)
    rep = v.Verifier(root).run()
    (root / "STATUS.md").write_text(v.render(rep), encoding="utf-8")
    c = rep.cohorts[0].claims[0]
    return {
        "bytes_per_issue": sizes,
        "case": case,
        "claim": {"evidence": c.evidence, "id": c.id, "verdict": c.verdict, "wins": c.wins,
                  "units": [[u.slot, u.n, u.counted, u.mean_scores] for u in c.units]},
        "gaps": sorted(rep.cohorts[0].gaps_recorded),
        "label": "DRY RUN on past data; not a prospective result",
        "ledger_bytes": sum(p.stat().st_size for p in root.rglob("*") if p.is_file()),
        "problems": rep.problems,
        "seconds_per_issue": seconds,
        "seconds_score_and_reproduce_all": round(time.perf_counter() - began, 2),
        "simulations": n_simulations if "etas" in plan.models else 0,
    }  # fmt: skip


MADE_FROM = ("src", "data/regions", "tests/fixtures", "pyproject.toml", "uv.lock")


def committed(repo: Path) -> str:
    """The commit that holds the running code and its data; refuse when none does."""

    def git(*args: str) -> str:
        cmd = ["git", "-C", str(repo), *args]
        return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()

    if not Path(v.__file__).resolve().is_relative_to(repo.resolve()):
        msg = f"the running code is not the code in {repo}"
        raise RuntimeError(msg)
    if changed := git("status", "--porcelain", "--", *MADE_FROM):
        msg = f"commit first, so that the evidence can name what made it:\n{changed}"
        raise RuntimeError(msg)
    return git("rev-parse", "HEAD")


def evidence(repo: Path, work: Path) -> dict[str, Any]:
    """Every case in full, and what made it: the whole of ``docs/evidence/ledger_dry_run.json``."""
    commit = committed(repo)
    rule = v.sha256(Path(v.__file__).read_bytes())
    cases = {case: run(repo, work / case, case=case, n_simulations=100) for case in CASES}
    if committed(repo) != commit:
        msg = "the repository moved to another commit during the rehearsal"
        raise RuntimeError(msg)
    made_by = {
        "code_commit": commit,
        "command": "python -m rupture.prospective evidence",
        "verifier_sha256": rule,
    }
    return {**cases, "made_by": made_by}


def _stored(root: Path, e: v.Entry) -> int:
    """Compressed bytes that one issue added, the chain entry included."""
    refs = [e.body["inputs"][r] for r in e.body["inputs"]]
    refs += [m for r in e.body["forecasts"].values() for m in r.values() if "path" in m]
    total: int = e.path.stat().st_size + sum((root / r["path"]).stat().st_size for r in refs)
    return total


def to_json(result: dict[str, Any]) -> str:
    return json.dumps(result, indent=2, sort_keys=True) + "\n"
