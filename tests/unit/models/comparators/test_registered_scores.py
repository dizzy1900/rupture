"""The committed one-neuron results are what the committed inputs give, and are both nulls."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rupture.pipelines.one_neuron import build_inputs
from rupture.preregistration import parse_preregistration_yaml
from rupture.scoring.alarm import cell_index_of_events, target_events

ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.parametrize(
    ("experiment", "sequence"),
    [("one-neuron-gorkha-2015", "gorkha"), ("one-neuron-kahramanmaras-2023", "kahramanmaras")],
)
def test_the_committed_result_is_reproduced(experiment: str, sequence: str) -> None:
    directory = ROOT / "experiments" / experiment
    record = parse_preregistration_yaml((directory / "preregistration.yaml").read_text("utf-8"))
    score = json.loads((directory / "result.json").read_text("utf-8"))["score"]
    alarm, catalog, reference = build_inputs(ROOT, record)

    # The reference is the forecast already published for this window, not a new one.
    report = json.loads((ROOT / "reports" / "aftershock" / f"{sequence}.json").read_text("utf-8"))
    published = next(
        w for w in report["windows"] if (w["issue_label"], w["horizon"]) == ("1d", "30d")
    )
    assert reference.expected_events == pytest.approx(published["total_expected_above_target"])
    assert score["n_target_events"] == published["n_observed_above_target"]

    footprint = alarm.declared_footprint()
    cells = cell_index_of_events(
        target_events(alarm, catalog), alarm.cell_origins, alarm.cell_size_deg
    )
    assert score["declared_hits"] == int(footprint[cells[cells >= 0]].sum())
    assert score["declared_tau"] == pytest.approx(float(reference.probabilities[footprint].sum()))
    assert score["reference_kind"] == "clustering-aware"
    assert score["significant"] is False
    assert score["declared_p_value"] > record.statistical_power.alpha
