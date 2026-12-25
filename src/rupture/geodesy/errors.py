"""Refusals. Each names the wrong number it exists to prevent."""

from __future__ import annotations


class GeodesyError(Exception):
    """Base for everything this package refuses to do."""


class ContaminatedNullError(GeodesyError):
    """A null distribution was requested from a series that carries an injected signal.

    The injected ramp enters every window that overlaps it, so it widens the null, raises the
    threshold and makes the detector look less sensitive than it is; with a negative-going or
    filtered signal it can as easily do the reverse. The null belongs to the uninjected series.
    """


class UnresolvableFalsePositiveRateError(GeodesyError):
    """The calibration span is too short to resolve the declared false-positive rate.

    Origins one day apart share almost all of their window. A thousand daily origins under a
    90-day window are about eleven independent looks, from which a 1 % threshold is a guess.
    """


class ThresholdDoesNotTransferError(GeodesyError):
    """The evaluation span exceeds the calibrated threshold so often that power means nothing.

    When the uninjected noise alone reaches the target power, every moment down to zero is
    "detected". Reported as a number, that would read as perfect sensitivity.
    """


class NothingToDetectError(GeodesyError):
    """The template is empty, or indistinguishable from the offset and trend being removed."""
