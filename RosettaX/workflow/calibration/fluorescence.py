"""Logarithmic bead calibration shared by the FCS workflow and interactive editor."""

import numpy as np
from dataclasses import dataclass


@dataclass(frozen=True)
class FluorescenceFitResult:
    """
    Result of a log–log linear calibration fit.

    Attributes
    ----------
    slope : float
        Slope of the log10–log10 linear model.
    intercept : float
        Intercept of the log10–log10 linear model.
    prefactor : float
        Power-law pre-factor equivalent to ``10 ** intercept``.
    r_squared : float
        Coefficient of determination (R²) of the fit.
    intensity_au_log10 : np.ndarray
        log10-transformed arbitrary-unit intensities used for fitting.
    intensity_calibrated_units_log10 : np.ndarray
        log10-transformed calibrated-unit intensities used for fitting.
    """

    slope: float
    intercept: float
    prefactor: float
    r_squared: float
    intensity_au_log10: np.ndarray
    intensity_calibrated_units_log10: np.ndarray


def compute_r_squared(
    *,
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> float:
    """
    Compute the coefficient of determination (R²) between two arrays.

    Only finite-valued pairs are included in the computation.  Returns
    ``float("nan")`` when fewer than two finite pairs are available or when
    the total sum of squares is zero.

    Parameters
    ----------
    y_true : np.ndarray
        Observed values.
    y_pred : np.ndarray
        Predicted values with the same length as *y_true*.

    Returns
    -------
    float
        R² value in the range (−∞, 1], or ``NaN`` when not computable.
    """
    y_true = np.asarray(
        y_true,
        dtype=float,
    )
    y_pred = np.asarray(
        y_pred,
        dtype=float,
    )

    finite_mask = np.isfinite(y_true) & np.isfinite(y_pred)
    y_true = y_true[finite_mask]
    y_pred = y_pred[finite_mask]

    if y_true.size < 2:
        return float("nan")

    sum_squared_residuals = float(
        np.sum((y_true - y_pred) ** 2)
    )
    sum_squared_total = float(
        np.sum((y_true - float(np.mean(y_true))) ** 2)
    )

    if sum_squared_total <= 0.0:
        return float("nan")

    return 1.0 - sum_squared_residuals / sum_squared_total


def fit_log10_calibration(
    *,
    intensity_calibrated_units: np.ndarray,
    intensity_au: np.ndarray,
) -> FluorescenceFitResult:
    """
    Fit a log–log linear calibration model to bead intensity data.

    The model is::

        log10(y) = slope * log10(x) + intercept
        y = prefactor * x ** slope,  where prefactor = 10 ** intercept

    Both arrays are masked to retain only positive finite values before
    fitting.

    Parameters
    ----------
    intensity_calibrated_units : np.ndarray
        Reference bead intensities in calibrated units (y values).
    intensity_au : np.ndarray
        Measured bead intensities in arbitrary units (x values).

    Returns
    -------
    FluorescenceFitResult
        Fit parameters (slope, intercept, prefactor, R²) and the log10
        arrays used for fitting.

    Raises
    ------
    ValueError
        If fewer than two valid (positive, finite) bead points remain after
        masking.
    """
    intensity_calibrated_units = np.asarray(
        intensity_calibrated_units,
        dtype=float,
    )
    intensity_au = np.asarray(
        intensity_au,
        dtype=float,
    )

    finite_mask = np.isfinite(intensity_au) & np.isfinite(intensity_calibrated_units)
    intensity_au = intensity_au[finite_mask]
    intensity_calibrated_units = intensity_calibrated_units[finite_mask]

    positive_mask = (intensity_au > 0.0) & (intensity_calibrated_units > 0.0)
    intensity_au = intensity_au[positive_mask]
    intensity_calibrated_units = intensity_calibrated_units[positive_mask]

    if intensity_au.size < 2:
        raise ValueError(
            "Need at least 2 positive finite bead points for log10 fit."
        )

    intensity_au_log10 = np.log10(intensity_au)
    intensity_calibrated_units_log10 = np.log10(intensity_calibrated_units)

    if np.ptp(intensity_au_log10) == 0.0:
        raise ValueError(
            "Measured bead intensities must contain at least two distinct "
            "positive values for a log10 calibration fit."
        )

    slope, intercept = np.polyfit(
        intensity_au_log10,
        intensity_calibrated_units_log10,
        1,
    )

    intensity_calibrated_units_log10_predicted = (
        slope * intensity_au_log10 + intercept
    )

    r_squared = compute_r_squared(
        y_true=intensity_calibrated_units_log10,
        y_pred=intensity_calibrated_units_log10_predicted,
    )

    prefactor = 10.0 ** float(intercept)

    if not np.isfinite(slope) or not np.isfinite(intercept) or not np.isfinite(prefactor):
        raise ValueError("Calibration fit produced non-finite parameters.")

    if not np.isfinite(r_squared):
        raise ValueError(
            "Calibration fit quality is undefined because the reference "
            "values have no measurable variance."
        )

    return FluorescenceFitResult(
        slope=float(slope),
        intercept=float(intercept),
        prefactor=float(prefactor),
        r_squared=float(r_squared),
        intensity_au_log10=intensity_au_log10,
        intensity_calibrated_units_log10=intensity_calibrated_units_log10,
    )
