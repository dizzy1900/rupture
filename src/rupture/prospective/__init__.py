"""A ledger of forecasts issued before the earthquakes they are about (ADR-0081, proposed).

RESEARCH, NOT AN ALERT. Nothing in this package runs on a schedule, and nothing here has been
switched on: no ledger is operating.

* :mod:`rupture.prospective.verifier` is the rule book: standard library only, copied into every
  ledger, and enough on its own to check one.
* :mod:`rupture.prospective.ledger` writes the chain: registration, forecasts, gaps, scores.
* :mod:`rupture.prospective.models` turns any ``ForecastModel`` into something that can be issued.
* :mod:`rupture.prospective.seal` obtains timestamps.
* :mod:`rupture.prospective.snapshot` takes ComCat snapshots.
"""
