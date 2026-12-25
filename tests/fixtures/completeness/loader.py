"""The real slices the completeness field is checked on, as homogenised catalogues.

``california_2017`` and ``ridgecrest_2019`` read files that are downloaded, not committed
(``tests/fixtures/completeness/download.py``); the others read committed fixtures.
"""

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
from tests.fixtures.completeness.download import CUTS, RECORDED, Cut, comparison
from tests.fixtures.forecasting.loader import load_fixture_catalog

REPO_ROOT = Path(__file__).resolve().parents[3]


def load_cut(cut: Cut) -> Catalog:
    """One downloaded ComCat slice. The digest is checked before the payload is parsed.

    Only the original cut gets the plain id. Any other copy is named after its own digest, and its
    notes say how it differs, so a result computed from it cannot pass for the published one.
    """
    if not cut.path.exists():
        msg = f"{cut.path} is not in the repository; download it with: {cut.command}"
        raise FileNotFoundError(msg)
    packed = cut.path.read_bytes()
    digest = sha256_hex(packed)
    original = digest == cut.sha256
    if original:
        retrieved_at, made_by = cut.retrieved_at, RECORDED["adapter_version"]
    else:
        meta = (
            json.loads(cut.retrieval_path.read_text(encoding="utf-8"))
            if cut.retrieval_path.exists()
            else {}
        )
        if meta.get("sha256") != digest:
            msg = (
                f"{cut.path} is neither the original cut nor the copy its retrieval record "
                f"describes (edited, or cut short?); download it again with: {cut.command}"
            )
            raise ValueError(msg)
        retrieved_at, made_by = meta["retrieved_at"], meta["adapter_version"]
    payload = gzip.decompress(packed)
    stem = cut.file.removesuffix(".geojson.gz")
    provenance = Provenance(
        source=RECORDED["source"],
        source_url=cut.source_url,
        retrieved_at=retrieved_at,
        sha256=sha256_hex(payload),
        licence=RECORDED["licence"],
        adapter_version=made_by,
    )
    events = parse_comcat_geojson(payload, provenance=provenance)
    notes = "reported ml/md taken as Mw-equivalent (ADR-0019)"
    return Catalog(
        id=f"fixture-{stem}" if original else f"download-{stem}-{provenance.sha256[:12]}",
        events=tuple(homogenise(events, policy=MagnitudePolicy.NETWORK_PREFERRED_AS_MW)),
        sources=(RECORDED["source"],),
        built_at=provenance.retrieved_at,
        builder_version="tests.fixtures.completeness.loader",
        notes=notes if original else f"{notes}; {comparison(cut, payload)}",
    )


def california_2017() -> Catalog:
    return load_cut(CUTS["california-2017"])


def ridgecrest_2019() -> Catalog:
    return load_cut(CUTS["ridgecrest-2019"])


def california_2018_2019() -> Catalog:
    """The M >= 3.0 slice the ETAS smoke fit uses; Ridgecrest is inside it."""
    return load_fixture_catalog()


def nepal() -> Catalog:
    return load_sequence_catalog(GORKHA, REPO_ROOT)


def turkiye() -> Catalog:
    return load_sequence_catalog(KAHRAMANMARAS, REPO_ROOT)
