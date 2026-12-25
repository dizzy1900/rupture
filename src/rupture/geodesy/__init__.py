"""How small a precursory slip could this network have seen? (roadmap track T4, ADR-0076)

An injection-recovery harness: a declared fault and ramp (:mod:`~rupture.geodesy.okada`,
:mod:`~rupture.geodesy.ramp`), a matched-filter stack (:mod:`~rupture.geodesy.detector`), a null
built from shifted origin times on the same uninjected series, and the minimum detectable moment
that follows (:mod:`~rupture.geodesy.detectability`).

It imports numpy, scipy and :mod:`rupture.domain` and nothing else in rupture. It measures the
sensitivity of a declared detector. It does not test whether any earthquake had a precursor, and
nothing in it is a verdict on a published precursor claim.
"""
