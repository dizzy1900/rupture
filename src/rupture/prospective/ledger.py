"""The writing side: register a cohort, issue forecasts, record gaps, score closed windows.

Everything is append-only. A slot is filled once; a second attempt is refused. Every step that
finds an earlier slot empty writes a gap record for it first, so an outage is on the record in the
operator's own words. The verifier works the gaps out from the calendar whether or not that
happened.
"""

from __future__ import annotations

import fcntl
import gzip
import json
import math
import os
import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from typing import Any, Concatenate

import numpy as np

from rupture.adapters.forecasting.grid import build_lattice
from rupture.domain import ForecastGrid, Region
from rupture.prospective import snapshot as snap
from rupture.prospective import verifier as v
from rupture.prospective.files import real_directory, write_new
from rupture.prospective.models import Forecaster, IssueTimes, build
from rupture.prospective.snapshot import Snapshot


class RefusedError(RuntimeError):
    """The step would break a rule of the ledger, so nothing was written."""


SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")  # of a model, a claim or a region
_PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")  # of a payload's path: a name and endings


def _one_writer[**P, T](
    step: Callable[Concatenate[Ledger, P], T],
) -> Callable[Concatenate[Ledger, P], T]:
    """Hold the ledger for the whole step, so that two processes cannot fill one slot."""

    @wraps(step)
    def held(self: Ledger, /, *args: P.args, **kwargs: P.kwargs) -> T:
        with self._lock():
            return step(self, *args, **kwargs)

    return held


@dataclass(frozen=True, slots=True)
class Claim:
    """ "``model`` beats ``reference`` and every control" over the regions that all of them cover.

    Controls are cheap rivals that a real improvement must also beat: a tempered copy of the
    reference, or a second simulation of it with another seed.
    """

    id: str
    model: str
    reference: str
    regions: tuple[str, ...]
    n_units: int
    controls: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RegionPlan:
    """A region, the catalogue sealed once at registration, and where per-slot snapshots begin."""

    region: Region
    training_start: datetime
    base: Snapshot
    base_end: datetime
    snapshot_min_magnitude: float


@dataclass(frozen=True, slots=True)
class Plan:
    """What a cohort may choose. Every other term is fixed by the rule (``verifier.TERMS``)."""

    mode: str
    t0: datetime
    regions: Sequence[RegionPlan]
    models: Mapping[str, Mapping[str, Any]]
    claims: Sequence[Claim]
    code_commit: str
    container_digest: str | None = None
    tsa_url: str | None = None
    tsa_ca_sha256: str | None = None
    tsa_expires: datetime | None = None
    public_log_identity: str | None = None
    n_slots: int = 36
    stop_before_look: str = v.STOPS[0]  # what quitting reads as: "undecided" or "not supported"


def grid_bytes(grid: ForecastGrid, times: IssueTimes, uniform_share: float) -> bytes:
    """What is sealed is what is scored: rates rounded to six significant digits, as text.

    ``uniform_share`` of the total is spread evenly over the cells, by the same registered amount
    for every model. Real ETAS grids need it: their smoothed background is exactly zero far from
    any past event, and one earthquake there would make the score infinite.
    """
    counts = grid.counts()
    total = float(counts.sum())
    if not math.isfinite(total) or total <= 0:
        msg = "the forecast expects no events at all"
        raise ValueError(msg)
    shares = counts.sum(axis=0) / total
    counts = (1 - uniform_share) * counts + uniform_share * total * shares / len(counts)
    cell_totals = counts.sum(axis=1)
    # one magnitude distribution everywhere: store cell totals and the shares, not every product
    separable = np.allclose(np.outer(cell_totals, shares), counts, rtol=1e-9, atol=0.0)
    head = {
        "cell_size_deg": grid.cell_size_deg,
        "magnitude_edges": list(grid.magnitude_bin_edges),
        "magnitude_width": grid.magnitude_bin_width,
        "model": grid.model_id,
        "model_version": grid.model_version,
        "n_simulations": grid.n_simulations,
        "notice": v.NOTICE,
        "parameters_sha256": grid.parameter_snapshot_hash,
        "region": grid.region_id,
        "snapshot_time": v.iso(times.snapshot),
        "window_end": v.iso(times.end),
        "window_start": v.iso(times.start),
    }
    if separable:
        head["magnitude_shares"] = [float(f"{x:.6g}") for x in shares]
    body = cell_totals[:, None] if separable else counts
    rows = [
        f"{lon:.6f},{lat:.6f}," + ",".join(f"{x:.6g}" for x in row)
        for (lon, lat), row in zip(grid.cell_origins, body.tolist(), strict=True)
    ]
    return v.canonical(head) + b"\n" + "\n".join(rows).encode() + b"\n"


def _grid_terms(r: RegionPlan) -> dict[str, Any]:
    """The region and what follows from it, as the registration states them."""
    return {
        "cell_size_deg": r.region.cell_size_deg,
        "depth_max_km": r.region.depth_max_km,
        "depth_min_km": r.region.depth_min_km,
        "magnitude_edges": list(r.region.magnitude_bin_edges()),
        "magnitude_policy": r.region.magnitude_policy.value,
        "magnitude_width": r.region.magnitude_bin_width,
        "region": r.region.model_dump(mode="json"),
    }


def _refuse_names_and_grids(plan: Plan) -> None:
    """Refuse what could not be stored under its name, or what the verifier would void for ever."""
    ids = [r.region.id for r in plan.regions]
    if len(set(ids)) != len(ids):
        msg = "a region is given twice"
        raise RefusedError(msg)
    for name in (*plan.models, *(c.id for c in plan.claims), *ids):
        if SAFE_NAME.fullmatch(name) is None:
            msg = f"{name!r} is not a plain name: use letters, digits, '.', '_' and '-'"
            raise RefusedError(msg)
    for kind, names in (("model", [*plan.models]), ("claim", [c.id for c in plan.claims])):
        if len({n.casefold() for n in names}) != len(names):
            msg = f"two {kind}s have the same name, or names that differ only by capital letters"
            raise RefusedError(msg)
    for r in plan.regions:
        if faults := v.region_faults(_grid_terms(r)):
            msg = f"{r.region.id}: {'; '.join(faults)}"
            raise RefusedError(msg)


def _refuse_unfit(plan: Plan, clock: datetime) -> None:
    """Refuse a plan that would only fail years later, or could never be checked."""
    if plan.mode not in v.MODES:
        msg = "mode is 'prospective' or 'dry-run'"
        raise RefusedError(msg)
    _refuse_names_and_grids(plan)
    if plan.mode == "prospective":
        if clock > plan.t0 - timedelta(days=v.TERMS["min_notice_days"]):
            msg = f"register at least {v.TERMS['min_notice_days']} days before the first window"
            raise RefusedError(msg)
        needs = ("container_digest", "tsa_url", "tsa_ca_sha256", "tsa_expires",
                 "public_log_identity")  # fmt: skip
        absent = [n for n in needs if getattr(plan, n) is None]
        if absent:
            msg = f"a prospective cohort must also state {absent}"
            raise RefusedError(msg)
        if re.fullmatch(r"[0-9a-f]{40}", plan.code_commit) is None:
            msg = "code_commit must be a full commit hash; checkers fetch the rule from it"
            raise RefusedError(msg)
        last = plan.t0 + timedelta(
            days=plan.n_slots * v.TERMS["step_days"]
            + v.TERMS["score_lag_days"]
            + v.TERMS["score_grace_days"]
        )
        if plan.tsa_expires is None or plan.tsa_expires < last:
            msg = f"the authority's certificate expires before the last score, {v.iso(last)}"
            raise RefusedError(msg)
        for r in plan.regions:
            floor = v.lowest_reported(r.region.magnitude_bin_edges()[0])
            if r.snapshot_min_magnitude > floor + 1e-9:
                msg = f"{r.region.id}: ask ComCat for M {floor:.2f} and up, or targets are lost"
                raise RefusedError(msg)


def _covers(plan: Plan, c: Claim) -> None:
    """Refuse a claim that names a model or a region the plan does not hold."""
    ids = [r.region.id for r in plan.regions]
    for m in (c.model, c.reference, *c.controls):
        spec = plan.models.get(m)
        has = plan.models.get(spec["base"]) if spec and spec["type"] == "tempered" else spec
        if has is None:
            msg = f"claim {c.id}: model {m} is not registered"
            raise RefusedError(msg)
        if has["type"] == "tempered":
            msg = f"claim {c.id}: model {m} tempers a tempered model"
            raise RefusedError(msg)
        lacking = [r for r in c.regions if r not in ids or r not in has["regions"]]
        if lacking:
            msg = f"claim {c.id}: model {m} does not cover {lacking}"
            raise RefusedError(msg)


class Ledger:
    """One directory holding one chain. ``clock`` is always passed in and proves nothing.

    One writer at a time: each step locks the directory and is refused while another process, or
    another ``Ledger``, holds it. The lock ends with the process and works on one machine only.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        self._stored: list[Path] = []
        self._held = False

    @contextmanager
    def _lock(self) -> Iterator[None]:
        if self._held:  # a step within a step
            yield
            return
        self.root.mkdir(parents=True, exist_ok=True)
        handle = os.open(self.root, os.O_RDONLY)
        try:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                msg = f"another writer holds {self.root}; nothing was written"
                raise RefusedError(msg) from exc
            self._held = True
            yield
        finally:
            self._held = False
            os.close(handle)

    # ----------------------------------------------------------------- the chain
    def entries(self) -> list[v.Entry]:
        entries, broken = v.read_chain(self.root)
        if broken and entries:
            msg = f"the chain is broken, so nothing will be appended: {broken}"
            raise RefusedError(msg)
        return entries

    @_one_writer
    def append(self, kind: str, body: Mapping[str, Any], clock: datetime) -> v.Entry:
        before = self.entries()
        seq = len(before) + 1
        doc = {
            "body": body,
            "clock": {"operator_time": v.iso(clock), "warning": "the operator's clock is no proof"},
            "format": v.FORMAT,
            "kind": kind,
            "notice": v.NOTICE,
            "prev": before[-1].digest if before else v.GENESIS,
            "research_only": True,
            "seq": seq,
        }
        path = self._own_directory("chain") / f"{seq:06d}.json"
        raw = v.canonical(doc)
        write_new(path, raw)  # half an entry would break the chain
        return v.Entry(seq, kind, json.loads(raw)["body"], v.sha256(raw), path)

    def _own_directory(self, *parts: str) -> Path:
        path = self.root
        for part in parts:
            try:
                path = real_directory(path / part)
            except NotADirectoryError as exc:
                raise RefusedError(str(exc)) from exc
        return path

    def put(self, rel: str, data: bytes) -> dict[str, Any]:
        """Store a payload compressed; the recorded hash is of the uncompressed bytes.

        It is always a new file in a real directory of this ledger.
        """
        parts = rel.split("/")
        if len(data) > v.MAX_PAYLOAD or not all(_PART.fullmatch(p) for p in parts):
            msg = f"{rel!r} cannot be a payload: its name is not plain or it is too large"
            raise RefusedError(msg)
        path = self._own_directory("payloads", *parts[:-1]) / f"{parts[-1]}.gz"
        try:
            write_new(path, gzip.compress(data, compresslevel=9, mtime=0), self._stored)
        except FileExistsError as exc:
            msg = f"{path} exists already; infra/ledger/README.md says when it may be deleted"
            raise RefusedError(msg) from exc
        rel_path = str(path.relative_to(self.root))
        return {"bytes": len(data), "path": rel_path, "sha256": v.sha256(data)}

    @contextmanager
    def _all_or_nothing(self) -> Iterator[None]:
        """If the step fails or is interrupted, remove the payloads that it made and nothing names.

        A process that is killed outright cannot do this; ``infra/ledger/README.md`` says how to
        recover then.
        """
        self._stored = []
        try:
            yield
        except BaseException:
            entries, broken = v.read_chain(self.root)
            named = {str(ref["path"]) for e in entries for ref in v.payload_refs(e.body)}
            if broken and v.chain_files(self.root):
                raise  # what the chain names cannot be known, so nothing is removed
            for path in self._stored:
                if str(path.relative_to(self.root)) not in named:
                    path.unlink(missing_ok=True)
            raise

    def registration(self, cohort: int | None = None) -> Mapping[str, Any]:
        """The newest cohort, which is the only one that issues, or an older one by number."""
        regs = [e.body for e in self.entries() if e.kind == "registration"]
        if cohort is not None:
            regs = [r for r in regs if r["cohort"] == cohort]
        if not regs:
            msg = "nothing is registered in this ledger"
            raise RefusedError(msg)
        return regs[-1]

    def _of(self, kind: str, cohort: int) -> dict[int, v.Entry]:
        return {
            int(e.body["slot"]): e
            for e in self.entries()
            if e.kind == kind and e.body["cohort"] == cohort
        }

    def issued(self) -> dict[int, v.Entry]:
        """Slot number to sealed entry, for the current cohort."""
        return self._of("issue", int(self.registration()["cohort"]))

    # ----------------------------------------------------------------- register
    @_one_writer
    def register(self, plan: Plan, clock: datetime) -> v.Entry:
        """Fix everything before the first window. One error budget covers the whole ledger."""
        earlier = [e for e in self.entries() if e.kind == "registration"]
        cohort = len(earlier) + 1
        _refuse_unfit(plan, clock)
        share = v.cohort_alpha(cohort, v.TERMS["alpha_total"]) / max(len(plan.claims), 1)
        cells = {r.region.id: build_lattice(r.region).origins for r in plan.regions}
        ground = {r.region.id: (cells[r.region.id], r.region.cell_size_deg) for r in plan.regions}
        claims = []
        for c in plan.claims:
            _covers(plan, c)
            if twice := v.shared_ground(c.regions, ground):
                msg = f"claim {c.id}: an earthquake would count twice in {'; '.join(twice)}"
                raise RefusedError(msg)
            if c.n_units > v.TERMS["max_claim_units"]:
                msg = (
                    f"claim {c.id}: at most {v.TERMS['max_claim_units']} region-months are allowed"
                )
                raise RefusedError(msg)
            need = v.wins_needed(c.n_units, share)
            if need > c.n_units:
                msg = f"claim {c.id}: {c.n_units} units cannot reach significance at {share:.4f}"
                raise RefusedError(msg)
            claims.append(
                {
                    "alpha": share,
                    "controls": list(c.controls),
                    "id": c.id,
                    "model": c.model,
                    "n_units": c.n_units,
                    "reference": c.reference,
                    "regions": list(c.regions),
                    "wins_needed": need,
                }
            )
        with self._all_or_nothing():
            return self._seal_plan(plan, cohort, claims, cells, clock)

    def _seal_plan(
        self,
        plan: Plan,
        cohort: int,
        claims: Sequence[Mapping[str, Any]],
        cells: Mapping[str, Sequence[tuple[float, float]]],
        clock: datetime,
    ) -> v.Entry:
        regions = {}
        for r in plan.regions:
            text = "\n".join(f"{lon:.6f},{lat:.6f}" for lon, lat in cells[r.region.id]).encode()
            where = f"c{cohort:02d}/registration/{r.region.id}"
            regions[r.region.id] = {
                "base_catalog": {
                    **self.put(f"{where}.base.geojson", r.base.raw),
                    "fetched_at": v.iso(r.base.fetched_at),
                    "query": r.base.query,
                },
                "base_end": v.iso(r.base_end),
                **_grid_terms(r),
                "cells": self.put(f"{where}.cells.csv", text),
                "cells_sha256": v.cells_sha256(cells[r.region.id]),
                "snapshot_min_magnitude": r.snapshot_min_magnitude,
                "training_start": v.iso(r.training_start),
            }
        rule = Path(v.__file__).read_bytes()
        body = {
            **v.TERMS, "claims": claims, "code_commit": plan.code_commit, "cohort": cohort,
            "container_digest": plan.container_digest, "mode": plan.mode,
            "models": {k: dict(m) for k, m in plan.models.items()}, "n_slots": plan.n_slots,
            "public_log_identity": plan.public_log_identity, "regions": regions,
            "stop_before_look": plan.stop_before_look, "t0": v.iso(plan.t0),
            "tsa_ca_sha256": plan.tsa_ca_sha256,
            "tsa_expires": v.iso(plan.tsa_expires) if plan.tsa_expires else None,
            "tsa_url": plan.tsa_url,
            "verifier_sha256": v.sha256(rule),
        }  # fmt: skip
        if fault := v.size_fault(json.loads(v.canonical(body))):
            raise RefusedError(fault)
        judge = v.Verifier(self.root)  # what it would void for ever must not be sealed
        judge.check_registration(cohort, json.loads(v.canonical(body)))
        if judge.problems:
            raise RefusedError("; ".join(judge.problems))
        copy = self.root / v.rule_file(cohort)
        copy.unlink(missing_ok=True)  # left by an interrupted attempt; the cohort is not registered
        write_new(copy, rule)
        return self.append("registration", body, clock)

    # ----------------------------------------------------------------- issue
    def next_slot(self, clock: datetime) -> v.Slot | None:
        """The first slot whose window has not opened yet; ``None`` after the term or a closure."""
        reg = self.registration()
        if self._closed(int(reg["cohort"])):
            return None
        return next((s for s in v.calendar(reg) if s.start > clock), None)

    def _closed(self, cohort: int) -> bool:
        return any(e.kind == "closure" and e.body["cohort"] == cohort for e in self.entries())

    @_one_writer
    def record_gaps(
        self, clock: datetime, reason: str = "not known", *, cohort: int | None = None
    ) -> list[int]:
        """Write a gap entry for every past slot that holds no forecast."""
        reg = self.registration(cohort)
        c = int(reg["cohort"])
        filled, known = self._of("issue", c), self._of("gap", c)
        new = [
            s.index
            for s in v.calendar(reg)
            if s.start <= clock and s.index not in filled and s.index not in known
        ]
        for k in new:
            self.append("gap", {"cohort": c, "reason": reason, "slot": k}, clock)
        return new

    def forecasters(self, cohort: int | None = None) -> dict[tuple[str, str], Forecaster]:
        """Every registered model, built from the ledger's own files."""
        reg = self.registration(cohort)
        out = {}
        for r, spec in reg["regions"].items():
            region = Region.model_validate(spec["region"])
            for m, model in reg["models"].items():
                if model["type"] != "tempered" and r in model["regions"]:
                    start = v.when(spec["training_start"])
                    out[r, m] = build(self.root, model, region, start)
        return out

    def _sealed(self, ref: Mapping[str, Any]) -> Snapshot:
        """A snapshot as the chain recorded it: its bytes, its read time and its query."""
        return Snapshot(v.read_payload(self.root, ref), v.when(ref["fetched_at"]), ref["query"])

    def _forecast(
        self, f: Forecaster, reg: Mapping[str, Any], r: str, shot: Snapshot, times: IssueTimes
    ) -> bytes:
        spec = reg["regions"][r]
        region = Region.model_validate(spec["region"])
        base = self._sealed(spec["base_catalog"])
        grid = f(snap.history([base, shot], region, times.snapshot), times)
        if (grid.issue_time, grid.window_end) != (times.start, times.end):
            msg = "the forecast is for a different window"
            raise ValueError(msg)
        if v.cells_sha256(grid.cell_origins) != spec["cells_sha256"] or list(
            grid.magnitude_bin_edges
        ) != list(spec["magnitude_edges"]):
            msg = "the forecast is not on the registered grid"
            raise ValueError(msg)
        return grid_bytes(grid, times, float(reg["uniform_share"]))

    @_one_writer
    def issue(
        self,
        snapshots: Mapping[str, Snapshot],
        clock: datetime,
        forecasters: Mapping[tuple[str, str], Forecaster] | None = None,
    ) -> v.Entry:
        """Seal one forecast per model and region for the next window. Refuses a filled slot."""
        reg = self.registration()
        c, slot = int(reg["cohort"]), self.next_slot(clock)
        if slot is None:
            msg = "the term is over or the cohort was closed; register a new cohort"
            raise RefusedError(msg)
        if slot.index in self._of("issue", c):
            msg = f"slot {slot.index} is already filled"
            raise RefusedError(msg)
        if set(snapshots) != set(reg["regions"]):
            msg = "one snapshot per registered region is needed"
            raise RefusedError(msg)
        # the earliest read is the only time by which every input is known to be complete
        taken = min(s.fetched_at for s in snapshots.values())
        age = (slot.start - taken).total_seconds() / 3600
        if max(s.fetched_at for s in snapshots.values()) > clock or not (
            0 <= age <= reg["max_snapshot_age_hours"]
        ):
            msg = f"the snapshot is {age:.1f} h before the window; the limit is registered"
            raise RefusedError(msg)
        times = IssueTimes(taken, slot.start, slot.end)
        made: dict[tuple[str, str], bytes] = {}
        forecasts: dict[str, dict[str, Any]] = {}
        inputs = {}
        for (r, m), f in sorted((forecasters or self.forecasters()).items()):
            try:
                data = self._forecast(f, reg, r, snapshots[r], times)
                v.parse_grid(data)  # refuses zero and non-finite rates before they are sealed
                made[r, m] = data
            except (ValueError, RuntimeError, ArithmeticError) as exc:
                forecasts.setdefault(r, {})[m] = {"failed": f"{type(exc).__name__}: {exc}"[:300]}
        self.record_gaps(clock)
        where = f"c{c:02d}/slot-{slot.index:03d}"
        with self._all_or_nothing():
            for (r, m), data in made.items():
                forecasts.setdefault(r, {})[m] = self.put(f"{where}/{r}/{m}.grid.csv", data)
            for r, s in snapshots.items():
                ref = self.put(f"{where}/{r}/input.geojson", s.raw)
                inputs[r] = {**ref, "fetched_at": v.iso(s.fetched_at), "query": s.query}
            body = {
                "cohort": c, "forecasts": forecasts, "inputs": inputs, "slot": slot.index,
                "snapshot_time": v.iso(taken), "window_end": v.iso(slot.end),
                "window_start": v.iso(slot.start),
            }  # fmt: skip
            return self.append("issue", body, clock)

    # ----------------------------------------------------------------- reproduce and score
    def reproduce(
        self, slot: int, tolerance: float = 1e-5, *, cohort: int | None = None
    ) -> dict[str, float]:
        """Re-run every sealed forecast from its sealed inputs; largest relative difference each.

        The tolerance is about the six digits kept in the file, not about the model.
        """
        reg = self.registration(cohort)
        entry = self._of("issue", int(reg["cohort"]))[slot]
        s = v.calendar(reg)[slot]
        times = IssueTimes(v.when(entry.body["snapshot_time"]), s.start, s.end)
        out = {}
        for (r, m), f in sorted(self.forecasters(cohort).items()):
            ref = entry.body["forecasts"].get(r, {}).get(m, {})
            if "sha256" not in ref:
                continue
            shot = self._sealed(entry.body["inputs"][r])
            try:
                again = v.parse_grid(self._forecast(f, reg, r, shot, times))
            except (ValueError, RuntimeError, ArithmeticError):
                out[f"{r}/{m}"] = math.inf
                continue
            sealed = v.parse_grid(v.read_payload(self.root, ref))
            out[f"{r}/{m}"] = max(
                abs(x - y) / max(x, y)
                for a, b in zip(sealed.rates, again.rates, strict=True)
                for x, y in zip(a, b, strict=True)
            )
        return {k: (0.0 if d <= tolerance else d) for k, d in out.items()}

    @_one_writer
    def score(
        self, slot: int, catalogs: Mapping[str, Snapshot], clock: datetime, *, check: bool = True,
        cohort: int | None = None,
    ) -> v.Entry:  # fmt: skip
        """Seal the scoring catalogue of a closed window. The verifier computes every score.

        A cohort that has been replaced can and should still be scored to its end. A slot scored
        with ``check=False`` counts as a loss.
        """
        reg = self.registration(cohort)
        c, s = int(reg["cohort"]), v.calendar(reg)[slot]
        if set(catalogs) != set(reg["regions"]):
            msg = "one scoring catalogue per registered region is needed"
            raise RefusedError(msg)
        due = s.end + timedelta(days=int(reg["score_lag_days"]))
        if clock < due or any(x.fetched_at < due for x in catalogs.values()):
            msg = f"slot {slot} may be scored from {v.iso(due)}"
            raise RefusedError(msg)
        done = self._of("score", c)
        if slot in done:
            msg = f"slot {slot} is already scored; the first score stands"
            raise RefusedError(msg)
        if slot != len(done):
            msg = f"slots are scored in order; slot {len(done)} is next"
            raise RefusedError(msg)
        for r, x in catalogs.items():
            if twice := v.repeated(str(f.get("id")) for f in json.loads(x.raw)["features"]):
                msg = f"the scoring catalogue of {r} holds {twice[:5]} more than once"
                raise RefusedError(msg)
        for r, x in catalogs.items() if reg["mode"] == "prospective" else ():
            rows = len(json.loads(x.raw)["features"])
            if gaps := v.query_gaps(x.query, reg["regions"][r], s, rows):
                msg = f"the scoring catalogue of {r} is unfit: {'; '.join(gaps)}"
                raise RefusedError(msg)
        self.record_gaps(clock, cohort=c)
        issued = slot in self._of("issue", c)
        bad = (
            [k for k, d in self.reproduce(slot, cohort=c).items() if d] if issued and check else []
        )
        where = f"c{c:02d}/slot-{slot:03d}"
        with self._all_or_nothing():
            cats = {
                r: {
                    **self.put(f"{where}/{r}/scoring.geojson", x.raw),
                    "days_late": round((x.fetched_at - due).total_seconds() / 86400, 3),
                    "fetched_at": v.iso(x.fetched_at),
                    "query": x.query,
                }
                for r, x in catalogs.items()
            }
            body = {
                "catalogs": cats, "cohort": c, "not_reproduced": bad,
                "reproduction_checked": bool(issued and check), "slot": slot,
            }  # fmt: skip
            return self.append("score", body, clock)

    @_one_writer
    def close(self, reason: str, clock: datetime) -> v.Entry:
        """Stop issuing for good. The slots left are losses if the cohort is scored to its end.

        The next cohort still pays for this one's error budget.
        """
        cohort = int(self.registration()["cohort"])
        if self._closed(cohort):
            msg = f"cohort {cohort} is already closed"
            raise RefusedError(msg)
        body = {"cohort": cohort, "reason": reason}
        return self.append("closure", body, clock)


CSEP_NOTICE = (
    f"{v.NOTICE}\nThe format of the grid beside this file has no place for a notice. Keep the two "
    "together.\n"
)


def export_csep(root: Path, ref: Mapping[str, Any], region: Mapping[str, Any]) -> str:
    """A sealed grid as pyCSEP's ASCII format, so a third party can rescore it with pyCSEP."""
    g = v.parse_grid(v.read_payload(root, ref))
    dh, edges = g.header["cell_size_deg"], g.header["magnitude_edges"]
    tops = [*edges[1:], 10.0]
    depth = f"{region['depth_min_km']:g} {region['depth_max_km']:g}"
    return "".join(
        f"{lon:.6f} {lon + dh:.6f} {lat:.6f} {lat + dh:.6f} {depth} {lo:g} {hi:g} {x:.6g} 1\n"
        for (lon, lat), row in zip(g.cells, g.rates, strict=True)
        for lo, hi, x in zip(edges, tops, row, strict=True)
    )
