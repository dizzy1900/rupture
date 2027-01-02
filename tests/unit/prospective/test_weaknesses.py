"""The two faults that ADR-0081 wants settled before any launch, as attacks.

SYNTHETIC throughout: invented earthquakes, invented forecasts, stand-in token times.
"""

from __future__ import annotations

import json
import random
from datetime import timedelta

import pytest

from rupture.prospective import verifier as v

from .conftest import CA, LATE, T0, stand_in
from .synthetic import box, quake, reported_as_mb, richter, term

NOW = LATE + timedelta(days=3650)


def judged(got, monkeypatch, **kw) -> v.Report:
    """What a checker sees who brought the certificate and a complete listing."""
    monkeypatch.setattr(v, "token_time", stand_in(got.sealed))
    return v.Verifier(got.root, now=NOW, tsa_ca=CA, public_log=got.log, **kw).run()


# --------------------------------------------------------------- 1. a second version, hidden
def even(_slot, cells, edges):
    return [richter(edges) for _ in range(cells)]


def first_cell(_slot, cells, edges):
    return [[x * (100 if i == 0 else 1) for x in richter(edges)] for i in range(cells)]


@pytest.fixture
def two_versions(tmp_path):
    """Two versions of the forecast for slot 0 were logged before its window. One is in the chain.

    The other lies in ``chain/`` as a stray last file, as ADR-0081 describes the attack.
    """
    at = [T0 + timedelta(days=30 * k + 3) for k in range(9)]
    quakes = [quake(k, t, (30.05, 38.05), 5.0, "mww") for k, t in enumerate(at)]
    got = term(
        tmp_path / "x", box(), {"new": first_cell, "old": even}, quakes, n_units=9, n_slots=9
    )
    other = json.loads((got.root / "chain/000002.json").read_bytes())
    other["body"]["forecasts"]["synthetic-box"]["new"] = {"failed": "the version that is hidden"}
    raw = v.canonical(other)
    (got.root / "chain/000099.json").write_bytes(raw)
    got.hidden = v.sha256(raw)
    got.sealed[got.hidden] = T0 - timedelta(hours=3)
    got.log.append((got.hidden, T0 - timedelta(hours=2)))
    return got


def test_attack_a_shortened_page_hides_a_second_version(two_versions, monkeypatch):
    """THE FAULT: the whole ledger is void, and the page it points to says "supported"."""
    whole = judged(two_versions, monkeypatch)
    assert whole.void
    last = len(v.chain_files(two_versions.root))
    assert whole.first_fault == last
    short = judged(two_versions, monkeypatch, before=last)
    assert short.problems == []
    assert short.cohorts[0].claims[0].verdict == "supported"
    page = v.render(short)
    assert "000099" not in page
    assert two_versions.hidden not in page


# --------------------------------------------------------------- 2. won on rounding alone
def scattered(rng: random.Random, n_slots: int, each: int, digits: int = 3) -> list[dict]:
    """``each`` earthquakes a month, anywhere in the box alike, all reported as mb to 0.1.

    Their places are written down to ``digits`` decimals.
    """
    out = []
    for k in range(n_slots * each):
        t = T0 + timedelta(days=30 * (k // each) + 1 + 28 * rng.random())
        place = tuple(min(round(c + 0.499 * rng.random(), digits), c + 0.49) for c in (30.0, 38.0))
        out.append(quake(k, t, place, reported_as_mb(rng, 4.6), "mb"))
    return out


def knows_the_rounding(_slot, cells, edges):
    """The reference everywhere, with the magnitudes that mb to 0.1 can become, and 1 % of it."""
    width, plain = edges[1] - edges[0], richter(edges)
    shares = [0.01 * x for x in plain]
    for tenth in range(35, 63):
        mw, step = v.moment_magnitude(tenth / 10, "mb", "strict"), 0.085
        if mw >= edges[0]:
            j = min(int((mw - edges[0]) / width + 1e-9), len(edges) - 1)
            shares[j] += 10 ** -(mw - step / 2 - edges[0]) - 10 ** -(mw + step / 2 - edges[0])
    return [list(shares) for _ in range(cells)]


def test_attack_a_copy_that_knows_only_the_rounding_wins(tmp_path, monkeypatch):
    """THE FAULT: identical in space, right about nothing but how magnitudes are written down."""
    region = box(width=0.02)
    got = term(
        tmp_path / "x", region, {"copy": knows_the_rounding, "old": even},
        scattered(random.Random(1), 20, 2), n_units=20, n_slots=20,
    )  # fmt: skip
    rep = judged(got, monkeypatch)
    assert rep.problems == []
    claim = rep.cohorts[0].claims[0]
    assert claim.verdict == "supported"
    assert claim.evidence["old"] > 2 * claim.needed_evidence


def knows_where_places_are_rounded(_slot, cells, edges):
    """Cells of 0.05 degrees, places written to 0.1: only every other row and column is ever hit."""
    side = round(cells**0.5)
    hit = [i % side % 2 == 0 and i // side % 2 == 0 for i in range(cells)]
    return [[x * (1 if h else 1e-3) for x in richter(edges)] for h in hit]


def test_attack_the_same_trick_in_space_with_small_cells(tmp_path, monkeypatch):
    """THE FAULT's twin, found while planning: any cell size may be registered too."""
    got = term(
        tmp_path / "x", box(dh=0.05), {"copy": knows_where_places_are_rounded, "old": even},
        scattered(random.Random(1), 20, 2, digits=1), n_units=20, n_slots=20,
    )  # fmt: skip
    rep = judged(got, monkeypatch)
    assert rep.problems == []
    assert rep.cohorts[0].claims[0].verdict == "supported"
