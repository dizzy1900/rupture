"""Stage S2 of the T5 forecaster design: the gate chain and the adaptive comparators (ADR-0101).

It sits beside ``rupture`` and not in it for one reason. The owner's approval of the first real fit
(ADR-0097) is bound to a hash of every file of ``rupture``, so a module added there would undo a yes
already given. Nothing in ``rupture`` imports this package. SYNTHETIC catalogues only.
"""
