"""Deterministic checks on saved calibrations and measured detector signals."""

import numpy as np
from .fluorescence import FluorescenceCalibration
from RosettaX.workflow.fit_intervals import fitted_response_limits
from RosettaX.workflow.scattering.mie_relation import MieRelation
from typing import Any


def reference_pairs(*, payload: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """Return paired detector signals (a.u.) and target values in saved units.

    Only finite positive pairs define the measured support. Unassigned
    populations cannot extend it.
    """
    if "instrument_response" in payload:
        rows = payload.get("reference_table")
        measured_key, target_key = "measured_peak_position", "expected_coupling"
    else:
        rows = payload.get("reference_points")
        measured_key, target_key = "measured_value", "reference_value"

    pairs = []
    for row in rows if isinstance(rows, list) else []:
        try:
            measured = float(row[measured_key])
            target = float(row[target_key])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if np.isfinite(measured) and np.isfinite(target) and measured > 0 and target > 0:
            pairs.append((measured, target))
    measured_values, target_values = np.asarray(pairs, dtype=float).reshape(-1, 2).T
    return measured_values, target_values


def response_interval(
    *, payload: dict[str, Any], signals: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute pointwise Student t intervals for the fitted response.

    Parameters
    ----------
    payload : dict
        Saved unweighted log fluorescence or linear scattering calibration.
    signals : ndarray
        Detector signals in a.u., any shape.

    Returns
    -------
    tuple of ndarray
        Fit and lower and upper 95% limits in fluorescence or coupling units,
        shaped like signals. Outside paired standards all three are NaN.
        New scattering fits invert the mean signal limits at fixed coupling.
        Legacy fits use fixed signals. Log fits estimate a geometric mean.
        Assumes independent Gaussian errors of equal variance in fit space. Excludes event noise,
        systematic errors, optical model uncertainty and diameter inversion.

    Raises
    ------
    ValueError
        If the saved pairs cannot support or reproduce the fitted model.
    """
    measured, targets = reference_pairs(payload=payload)
    scattering = "instrument_response" in payload
    rows = payload.get("reference_table" if scattering else "reference_points")
    if scattering and isinstance(rows, list):
        # The calibration builder retains unassigned rows with blank coupling.
        rows = [row for row in rows if not isinstance(row, dict) or row.get("expected_coupling") not in ("", None)]
    if measured.size < 2 or measured.size != len(rows):
        raise ValueError("Missing or incomplete paired standards.")
    if np.ptp(measured) == 0:
        raise ValueError("Distinct measured signals are required.")

    signals = np.asarray(signals, dtype=float)
    query = np.where((signals >= measured.min()) & (signals <= measured.max()), signals, np.nan)
    if scattering:
        response = payload["instrument_response"]
        if not isinstance(response, dict) or not isinstance(response.get("force_zero_intercept"), bool):
            raise ValueError("Unknown scattering intercept constraint.")
        constrained = response["force_zero_intercept"]
        try:
            slope, intercept = float(response["slope"]), float(response["intercept"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Missing scattering coefficients.") from error
        if constrained and intercept != 0:
            raise ValueError("Inconsistent zero-intercept constraint.")
        direction = response.get("fit_direction", "coupling_from_signal")
        if direction == "signal_from_coupling":
            if slope <= 0:
                raise ValueError("Expected a positive inverse gain.")
            return fitted_response_limits(
                measured=targets, targets=measured, query=query,
                slope=1 / slope, intercept=-intercept / slope,
                constrained=constrained, inverse=True,
            )
        if direction != "coupling_from_signal":
            raise ValueError("Unknown scattering fit direction.")
    else:
        model = FluorescenceCalibration.from_payload(payload=payload)
        if model.prefactor is None or model.prefactor <= 0:
            raise ValueError("A log fluorescence fit is required.")
        constrained = False
        slope, intercept = model.slope, np.log10(model.prefactor)
        measured, targets, query = np.log10(measured), np.log10(targets), np.log10(query)

    values = fitted_response_limits(
        measured=measured, targets=targets, query=query, slope=slope, intercept=intercept,
        constrained=constrained, relative_tolerance=5e-6 if scattering else 1e-12,
    )
    if scattering:
        return values
    return tuple(np.power(10.0, value) for value in values)


def signal_limits(*, payload: dict[str, Any], coupling: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return fitted signal and pointwise 95% limits in a.u. at standards in W."""
    measured, targets = reference_pairs(payload=payload)
    response = payload["instrument_response"]
    rows = payload.get("reference_table")
    if not isinstance(rows, list) or measured.size != sum(
        not isinstance(row, dict) or row.get("expected_coupling") not in ("", None) for row in rows
    ):
        raise ValueError("Incomplete paired standards.")
    slope = float(response["slope"])
    if slope <= 0 or not isinstance(response.get("force_zero_intercept"), bool):
        raise ValueError("Invalid inverse gain or unknown intercept constraint.")
    return fitted_response_limits(
        measured=targets, targets=measured, query=coupling, slope=1 / slope,
        intercept=-float(response["intercept"]) / slope, constrained=response["force_zero_intercept"],
    )


def fit_summary(*, payload: dict[str, Any]) -> list[tuple[str, str]]:
    """Describe fitted response limits and residuals at the saved standards."""
    measured, targets = reference_pairs(payload=payload)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            response = payload.get("instrument_response")
            if isinstance(response, dict) and response.get("fit_direction") == "signal_from_coupling":
                estimate, lower, upper = signal_limits(payload=payload, coupling=targets)
                return [
                    ("Response", "Mean signal in a.u. with pointwise 95% Student t limits. R squared uses signal residuals."),
                    ("Assumptions", "Fixed coupling and independent normal signal errors of equal variance. Excludes event noise and optical uncertainty."),
                    *[
                        (f"{power:.5g} W", f"{value:.5g} [{low:.5g}, {high:.5g}]  Observed {signal:.5g} a.u.")
                        for power, value, low, high, signal in zip(targets, estimate, lower, upper, measured, strict=True)
                    ],
                ]
            estimate, lower, upper = response_interval(payload=payload, signals=measured)
            errors = 100 * (estimate - targets) / targets
    except (ValueError, KeyError, TypeError, ArithmeticError) as error:
        return [("Fit interval unavailable", str(error))]
    quantity = "Coupling" if "instrument_response" in payload else "Fluorescence (geometric mean)"
    return [
        ("Response", f"{quantity} in saved units. Pointwise 95% Student t limits cover fit uncertainty only."),
        ("Assumptions", "Fixed signals and independent normal errors of equal variance in fit space. Excludes event noise, reference and optical uncertainty."),
        *[
            (f"{signal:.5g} a.u.", f"{value:.5g} [{low:.5g}, {high:.5g}]  Fit vs reference {error:+.3g}%")
            for signal, value, low, high, error in zip(measured, estimate, lower, upper, errors, strict=True)
        ],
    ]


def coverage_counts(*, signals: np.ndarray, measured: np.ndarray) -> dict[str, int | None]:
    """Count detector events inside and outside the positive paired signal range.

    Parameters
    ----------
    signals : ndarray
        Recorded detector signals in a.u.
    measured : ndarray
        Paired reference signals in a.u., as returned by reference_pairs.

    Returns
    -------
    dict
        Inclusive range counts, or missing counts for an unknown range.
        Nonfinite inputs are counted separately.
    """
    finite = np.isfinite(signals)
    valid = int(finite.sum())
    counts = dict(total=signals.size, nonfinite=signals.size - valid, below=None, within=None, above=None)
    if measured.size >= 2 and np.ptp(measured) > 0:
        below = int(np.count_nonzero(finite & (signals < measured.min())))
        above = int(np.count_nonzero(finite & (signals > measured.max())))
        counts.update(below=below, within=valid - below - above, above=above)
    return counts


def diameter_interval(
    *, payload: dict[str, Any], signals: np.ndarray, target: MieRelation,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Invert pointwise coupling limits through a fixed, monotonic target model.

    Parameters
    ----------
    payload : dict
        Saved scattering calibration.
    signals : ndarray
        Detector signals in a.u., any shape.
    target : MieRelation
        Original target particle curve before approximation or extrapolation.

    Returns
    -------
    tuple of ndarray
        Equivalent diameter and ordered 95% fit limits in nm, shaped like
        signals. All three are NaN unless both limits have model support.
        The model, refractive indices and detector geometry are held fixed.

    Raises
    ------
    ValueError
        If the calibration cannot support intervals or the model is ambiguous.
    """
    if "instrument_response" not in payload:
        raise ValueError("Diameter limits require a scattering calibration.")
    coupling = np.asarray(target.theoretical_coupling, dtype=float)
    diameter = np.asarray(target.diameter_nm, dtype=float)
    if (
        target.parameters.get("monotonic_approximation_enabled")
        or coupling.size < 2 or coupling.ndim != 1 or coupling.shape != diameter.shape
        or not np.isfinite(coupling).all() or not np.isfinite(diameter).all()
        or not np.all(np.diff(diameter) > 0)
        or not (np.all(np.diff(coupling) > 0) or np.all(np.diff(coupling) < 0))
    ):
        raise ValueError("Use an original, strictly monotonic target relation.")
    estimate, lower, upper = response_interval(payload=payload, signals=signals)
    supported = (lower >= coupling.min()) & (upper <= coupling.max())
    values = target.coupling_to_diameter(np.stack([estimate, lower, upper]))
    center, first, last = np.where(supported, values, np.nan)
    return center, np.minimum(first, last), np.maximum(first, last)
