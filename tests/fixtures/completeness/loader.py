"""The committed real slices the completeness field is checked on, as homogenised catalogues."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

from rupture.adapters.catalogs.comcat import parse_comcat_geojson
from rupture.domain import Catalog, MagnitudePolicy, Provenance, sha256_hex
from rupture.services.aftershock.sequences import (
    GORKHA,
    KAHRAMANMARAS,
    homogenise,
    load_sequence_catalog,
)
from tests.fixtures.forecasting.loader import load_fixture_catalog

FIXTURE_DIR = Path(__file__).resolve().parent
REPO_ROOT = FIXTURE_DIR.parents[2]


def _comcat(name: str) -> Catalog:
    """One committed ComCat slice. The digest is checked before the payload is parsed."""
    meta = json.loads((FIXTURE_DIR / "provenance.json").read_text(encoding="utf-8"))
    record = meta["files"][name]
    packed = (FIXTURE_DIR / name).read_bytes()
    if sha256_hex(packed) != record["sha256"]:
        msg = f"{name} does not match its recorded sha256 (edited by hand?)"
        raise ValueError(msg)
    provenance = Provenance(
        source=meta["source"],
        source_url=record["source_url"],
        retrieved_at=record["retrieved_at"],
        sha256=record["sha256_uncompressed"],
        licence=meta["licence"],
        adapter_version=meta["adapter_version"],
    )
    events = parse_comcat_geojson(gzip.decompress(packed), provenance=provenance)
    return Catalog(
        id=f"fixture-{name.removesuffix('.geojson.gz')}",
        events=tuple(homogenise(events, policy=MagnitudePolicy.NETWORK_PREFERRED_AS_MW)),
        sources=(meta["source"],),
        built_at=provenance.retrieved_at,
        builder_version="tests.fixtures.completeness.loader",
        notes="reported ml/md taken as Mw-equivalent (ADR-0019)",
    )


def california_2017() -> Catalog:
    return _comcat("comcat-california-2017-m0.5.geojson.gz")


def ridgecrest_2019() -> Catalog:
    return _comcat("comcat-ridgecrest-2019-14d-m1.5.geojson.gz")


def california_2018_2019() -> Catalog:
    """The M >= 3.0 slice the ETAS smoke fit uses; Ridgecrest is inside it."""
    return load_fixture_catalog()


def nepal() -> Catalog:
    return load_sequence_catalog(GORKHA, REPO_ROOT)


def turkiye() -> Catalog:
    return load_sequence_catalog(KAHRAMANMARAS, REPO_ROOT)
