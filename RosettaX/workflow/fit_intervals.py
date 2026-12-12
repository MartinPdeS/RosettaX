"""Pointwise analytical confidence intervals for unweighted calibration fits."""

import numpy as np
from scipy.special import stdtrit


def fitted_response_limits(
    *, measured: np.ndarray, targets: np.ndarray, query: np.ndarray, slope: float,
    intercept: float, constrained: bool, relative_tolerance: float = 1e-12, inverse: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Evaluate the fitted response and pointwise 95% Student t limits.

    Parameters
    ----------
    measured, targets : ndarray
        Paired one-dimensional calibration observations in regression units.
    query : ndarray
        Evaluation points in the same units as measured.
    slope, intercept : float
        Applied linear coefficients in regression space.
    constrained : bool
        Whether the intercept was fixed to zero during fitting.
    relative_tolerance : float
        Precision floor relative to the largest absolute target.

    inverse : bool
        Invert the mean-response limits at fixed target queries. Return
        predictor units and reject unbounded confidence sets.

    Returns
    -------
    tuple of ndarray
        Center, lower and upper limits in target units, shaped like query.
        Assumes independent equal-variance Gaussian residuals and fixed inputs.

    Raises
    ------
    ValueError
        If the calibration cannot support a fit interval.
    """
    if measured.size < 2 or measured.shape != targets.shape or np.ptp(measured) == 0:
        raise ValueError("Distinct paired calibration signals are required.")
    if constrained and intercept != 0:
        raise ValueError("Inconsistent zero-intercept constraint.")
    degrees = measured.size - (1 if constrained else 2)
    if degrees <= 0:
        raise ValueError("No residual degrees of freedom. Add another standard.")
    center = 0.0 if constrained else measured.mean()
    deviations = measured - center
    spread = deviations @ deviations
    if not np.isfinite(spread) or spread <= 0:
        raise ValueError("Insufficient signal spread.")
    fitted_slope = (deviations @ (targets if constrained else targets - targets.mean())) / spread
    fitted_intercept = 0.0 if constrained else targets.mean() - fitted_slope * center
    predicted = slope * measured + intercept
    # Allow for six significant digits in older scattering files. Check the
    # fitted line in response units even where the log prediction crosses zero.
    scale = np.max(np.abs(targets))
    tolerance = relative_tolerance * scale
    if not np.allclose(predicted, fitted_slope * measured + fitted_intercept, rtol=0, atol=tolerance):
        raise ValueError("Saved standards do not reproduce the applied response.")
    residuals = targets - predicted
    variance = (residuals @ residuals) / degrees
    if not np.isfinite(variance) or variance <= 0 or np.max(np.abs(residuals)) <= tolerance:
        raise ValueError("Residual scatter cannot be resolved from saved standards.")
    if inverse:
        # Solve (signal - fitted_signal)^2 <= t^2 * variance * leverage
        # in centered predictor coordinates, retaining slope uncertainty.
        scale_squared = stdtrit(degrees, 0.975) ** 2 * variance
        slope_margin_squared = scale_squared / spread
        quadratic = slope**2 - slope_margin_squared
        if slope <= 0 or quadratic <= 0:
            raise ValueError("Gain interval includes zero. Inverse fit limits are unbounded.")
        delta = query - (slope * center + intercept)
        constant = 0.0 if constrained else scale_squared / measured.size
        midpoint = center + slope * delta / quadratic
        radius = np.sqrt(slope_margin_squared * delta**2 + quadratic * constant) / quadratic
        return (query - intercept) / slope, midpoint - radius, midpoint + radius

    leverage = (query - center) ** 2 / spread
    if not constrained:
        leverage += 1 / measured.size
    half_width = stdtrit(degrees, 0.975) * np.sqrt(variance * leverage)
    estimate = slope * query + intercept
    return estimate, estimate - half_width, estimate + half_width
