"""Audit of the published regional magnitudes of completeness.

The steps are measure -> JSON -> Markdown. This package measures and writes
``reports/regional-mc-audit.json``; :mod:`rupture.reporting.regional_mc_audit` renders the report
from that file alone.

* :mod:`.inputs` — the published values under audit, the windows and the seed;
* :mod:`.network` — the two steps that fetch: the California catalogue and ComCat counts;
* :mod:`.records` — a built catalogue as one row per earthquake, with its native magnitude;
* :mod:`.counts` — Mc estimators on binned counts, and the proposed repair (``spread_matrix``);
* :mod:`.b_positive`, :mod:`.beta` — the two other slope estimators the questions need;
* :mod:`.published_mc` — is the published Mc a completeness threshold, and since when?
* :mod:`.published_fits` — what the published fits make of that Mc;
* :mod:`.synthetic` — the size of the defect on SYNTHETIC catalogues;
* :mod:`.measure` — every question for one region, and the file.

Nothing is fitted or scored. ``published_*`` entries reproduce the published window, which runs to
2026-08-01; everything else reads only events before a fit cutoff.
"""
