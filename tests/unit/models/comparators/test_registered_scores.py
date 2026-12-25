"""The committed one-neuron results are what the committed inputs give, and are both nulls."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from rupture.models.comparators import _fit as lf
from rupture.pipelines import one_neuron
from rupture.pipelines.experiment import write_result
from rupture.pipelines.one_neuron import TRANSCRIBED, build_inputs, run_one_neuron
from rupture.preregistration import parse_preregistration_yaml
from rupture.scoring.alarm import cell_index_of_events, target_events

ROOT = Path(__file__).resolve().parents[4]

# Alarmed cells nearest to each M >= 6 anchor, as docs/COMPARATOR_ONE_NEURON.md lists them.
ANCHORS = {
    "gorkha": {
        "usp000dmht": 0,
        "usp000gfga": 0,
        "usp000ghnu": 0,
        "usp000j88b": 0,
        "us20002926": 10,
        "us20002bi4": 13,
        "us2000292y": 7,
    },
    "kahramanmaras": {
        "us60007ewc": 1,
        "us6000jllz": 7,
        "us6000jlm1": 7,
        "us6000jlqa": 10,
        "us6000jm1y": 10,
        "us6000jlrc": 9,
    },
}


@pytest.mark.parametrize(
    ("experiment", "sequence"),
    [("one-neuron-gorkha-2015", "gorkha"), ("one-neuron-kahramanmaras-2023", "kahramanmaras")],
)
def test_the_committed_result_is_reproduced(
    experiment: str, sequence: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = ROOT / "experiments" / experiment
    record = parse_preregistration_yaml((directory / "preregistration.yaml").read_text("utf-8"))
    score = json.loads((directory / "result.json").read_text("utf-8"))["score"]
    alarm, catalog, reference = inputs = build_inputs(ROOT, record)

    # The whole registered run, every recorded number included. ``write_result`` leaves a result it
    # reproduces untouched and raises on one it does not. The inputs are built once: they are slow.
    monkeypatch.setattr(one_neuron, "build_inputs", lambda *_: inputs)
    before = (directory / "result.json").read_bytes()
    assert write_result(ROOT, run_one_neuron(ROOT, experiment)) == directory / "result.json"
    assert (directory / "result.json").read_bytes() == before

    # The run transcribed from the registration's prose is the one the pipeline builds, and the
    # committed result was scored with it.
    run = TRANSCRIBED[experiment]
    assert (alarm.model_id, alarm.model_version) == (run.alarm_model_id, run.alarm_model_version)
    assert alarm.issue_time == run.issue_time
    assert reference.model_id == run.reference_model_id == score["reference_model_id"]
    assert run.catalog == record.test_data_paths[0]
    assert score["area_skill_simulations"] == run.n_simulations
    assert f"{run.n_simulations} simulations, seed {run.seed}" in record.scoring_rule

    # The reference is the forecast already published for this window, not a new one.
    report = json.loads((ROOT / "reports" / "aftershock" / f"{sequence}.json").read_text("utf-8"))
    published = next(
        w for w in report["windows"] if (w["issue_label"], w["horizon"]) == ("1d", "30d")
    )
    assert reference.expected_events == pytest.approx(published["total_expected_above_target"])
    assert score["n_target_events"] == published["n_observed_above_target"]

    footprint = alarm.declared_footprint()
    targets = target_events(alarm, catalog)
    cells = cell_index_of_events(targets, alarm.cell_origins, alarm.cell_size_deg)
    assert score["declared_hits"] == int(footprint[cells[cells >= 0]].sum())
    assert score["declared_tau"] == pytest.approx(float(reference.probabilities[footprint].sum()))
    assert score["reference_kind"] == "clustering-aware"
    assert score["significant"] is False
    assert score["declared_p_value"] > record.statistical_power.alpha

    # The alarm is the cells nearest any anchor: the fitted coefficients do not affect it.
    anchors = lf.mainshock_anchors(catalog.before(alarm.issue_time), m_main=6.0)
    centres = np.asarray(alarm.cell_origins) + alarm.cell_size_deg / 2
    distance = np.stack([_km(centres, e.longitude, e.latitude) for e in anchors])
    nearest_first = np.argsort(distance.min(axis=0), kind="stable")[: int(footprint.sum())]
    assert set(nearest_first.tolist()) == set(np.flatnonzero(footprint).tolist())
    counts = np.bincount(distance.argmin(axis=0)[footprint], minlength=len(anchors))
    ids = [e.id.removeprefix("usgs-comcat:") for e in anchors]
    assert dict(zip(ids, counts.tolist(), strict=True)) == ANCHORS[sequence]

    if sequence == "gorkha":  # one sub-sequence supplies most of the targets
        kept = [(e, int(c)) for e, c in zip(targets, cells, strict=True) if c >= 0]
        largest = max((e for e, _ in kept), key=lambda e: e.mw or 0.0)
        after = [c for e, c in kept if e.origin_time >= largest.origin_time]
        assert (len(kept), len(after), int(footprint[after].sum())) == (65, 48, 2)


def _km(centres: np.ndarray, longitude: float, latitude: float) -> np.ndarray:
    lon, lat = np.radians(centres).T
    lon0, lat0 = np.radians([longitude, latitude])
    h = np.sin((lat - lat0) / 2) ** 2
    h += np.cos(lat) * np.cos(lat0) * np.sin((lon - lon0) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(h))
