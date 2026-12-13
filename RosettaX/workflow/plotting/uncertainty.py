"""Plot fitted response intervals separately from observed standards."""

from decimal import Decimal
import numpy as np
import plotly.graph_objects as go
from RosettaX.workflow.fit_intervals import fitted_response_limits


def format_interval(*, center: float, lower: float, upper: float) -> tuple[str, str, str]:
    """Format a point estimate and bounds at a shared reporting precision.

    Parameters
    ----------
    center, lower, upper : float
        Estimate and interval endpoints in the same physical units.

    Returns
    -------
    tuple of str
        Estimate and limits rounded to two significant digits in the smaller
        nonzero half-width. No rounding is applied to the underlying data.
    """
    values = tuple(Decimal(str(value)) for value in (center, lower, upper))
    estimate, low, high = values
    if not all(value.is_finite() for value in values) or not low <= estimate <= high or low == high:
        return tuple(str(value) for value in values)

    width = min(distance for distance in (estimate - low, high - estimate) if distance)
    place = Decimal(format(width, ".1e")).adjusted() - 1
    rounded = [round(value, -place) for value in values]
    if place > 0 or place < -5:
        return tuple(format(value, "e").replace("e+", "e") if value else "0" for value in rounded)
    return tuple(format(value, "f") for value in rounded)


def _fit_labels(*, center: np.ndarray, lower: np.ndarray, upper: np.ndarray, label: str, unit: str) -> list[str]:
    """Build hover labels for aligned one-dimensional fit estimates and bounds."""
    labels = []
    for value, left, right in zip(center, lower, upper, strict=True):
        estimate, low, high = format_interval(center=value, lower=left, upper=right)
        labels.append(f"{label} {estimate}{unit}<br>Pointwise 95% CI [{low}, {high}]{unit}")
    return labels


def add_fit_error_bars(
    *, figure: go.Figure, measured: np.ndarray, targets: np.ndarray,
    slope: float, intercept: float, constrained: bool = False, back_transform: bool = False,
) -> None:
    """Add vertical confidence bars at the standards in regression space.

    Parameters
    ----------
    figure : go.Figure
        Figure containing the observations and fitted line.
    measured, targets : ndarray
        Paired one-dimensional arrays in fit units, log10 for power laws.
    slope, intercept : float
        Applied regression coefficients.
    constrained : bool
        Whether the intercept was fixed to zero.
    back_transform : bool
        Convert log10 fit coordinates and both endpoints to physical units.
        Unsupported fits leave the figure unchanged.
    """
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            center, lower, upper = fitted_response_limits(
                measured=measured, targets=targets, query=measured,
                slope=slope, intercept=intercept, constrained=constrained,
            )
            if back_transform:
                measured, center, lower, upper = np.power(10.0, [measured, center, lower, upper])
    except (ValueError, ArithmeticError):
        return
    if not np.isfinite([measured, center, lower, upper]).all():
        return

    figure.add_trace(go.Scatter(
        name="95% fit CI", mode="markers", x=measured.tolist(), y=center.tolist(),
        marker=dict(color="#98521b", size=5, symbol="line-ew", line=dict(width=1.5, color="#98521b")),
        error_y=dict(
            type="data", symmetric=False, array=(upper - center).tolist(),
            arrayminus=(center - lower).tolist(), color="#98521b", thickness=1.6, width=5,
        ),
        meta={"fit_interval": True},
        customdata=np.column_stack([lower, upper]).tolist(),
        hovertext=_fit_labels(center=center, lower=lower, upper=upper, label="Fitted response", unit=""),
        hovertemplate="Signal %{x:.6g}<br>%{hovertext}<extra></extra>",
    ))


def add_signal_intervals(
    *, figure: go.Figure, coupling: np.ndarray, signals: np.ndarray,
    slope: float, intercept: float, constrained: bool,
) -> None:
    """Draw horizontal mean signal limits at fixed Mie coupling.

    Parameters
    ----------
    figure : go.Figure
        Signal (a.u.) on x and coupling (W) on y.
    coupling, signals : ndarray
        Paired one-dimensional standards in W and a.u.
    slope, intercept : float
        Inverse calibration coefficients in W/a.u. and W.
    constrained : bool
        Whether the signal offset was fixed at zero.
    """
    if slope <= 0:
        return
    grid = np.geomspace(coupling.min(), coupling.max(), 200)
    try:
        center, lower, upper = fitted_response_limits(
            measured=coupling, targets=signals, query=np.concatenate([coupling, grid]),
            slope=1 / slope, intercept=-intercept / slope, constrained=constrained,
        )
    except (ValueError, ArithmeticError):
        return
    if not np.isfinite([center, lower, upper]).all():
        return
    count = coupling.size
    figure.add_trace(go.Scatter(
        name="95% CI for mean signal", mode="lines", fill="toself",
        x=np.concatenate([lower[count:], upper[count:][::-1]]).tolist(),
        y=np.concatenate([grid, grid[::-1]]).tolist(),
        fillcolor="rgba(152,82,27,0.14)", line=dict(width=0, color="rgba(0,0,0,0)"),
        hoverinfo="skip", meta={"signal_band": True},
        customdata=np.column_stack([grid, lower[count:], upper[count:]]).tolist(),
    ))
    center, lower, upper = center[:count], lower[:count], upper[:count]
    figure.add_trace(go.Scatter(
        name="Fitted mean signal", mode="markers", x=center.tolist(), y=coupling.tolist(),
        marker=dict(color="#98521b", size=5, symbol="line-ns", line=dict(width=1.5, color="#98521b")),
        error_x=dict(
            type="data", symmetric=False, array=(upper - center).tolist(),
            arrayminus=(center - lower).tolist(), color="#98521b", thickness=1.6, width=5,
        ),
        meta={"signal_interval": True}, showlegend=False,
        customdata=np.column_stack([center, lower, upper]).tolist(),
        hovertext=_fit_labels(center=center, lower=lower, upper=upper, label="Fitted mean signal", unit=" a.u."),
        hovertemplate="Coupling %{y:.6g} W<br>%{hovertext}<extra></extra>",
    ))


def adjust_fit_bars_for_axis(*, figure: go.Figure) -> None:
    """Hide nonpositive signal limits on log x and restore them on linear x."""
    logarithmic = figure.layout.xaxis.type == "log"
    for trace in figure.data:
        if not isinstance(trace.meta, dict):
            continue
        if trace.meta.get("signal_interval"):
            trace.x = [
                None if logarithmic and low <= 0 else center
                for center, low, high in trace.customdata
            ]
        elif trace.meta.get("signal_band"):
            grid, lower, upper = np.asarray(trace.customdata).T
            valid = lower > 0 if logarithmic else np.ones(grid.size, dtype=bool)
            trace.x = np.concatenate([lower[valid], upper[valid][::-1]]).tolist()
            trace.y = np.concatenate([grid[valid], grid[valid][::-1]]).tolist()
            trace.showlegend = bool(valid.any())
