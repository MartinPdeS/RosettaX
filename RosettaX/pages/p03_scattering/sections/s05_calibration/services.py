
import logging
import numpy as np
import plotly.graph_objs as go
from dataclasses import dataclass
from RosettaX.utils import casting, plottings
from RosettaX.workflow import scattering
from RosettaX.workflow.parameters.refractive_index import resolve_refractive_index_value
from RosettaX.workflow.plotting.uncertainty import format_interval
from RosettaX.workflow.scattering.backend import BackEnd
from RosettaX.workflow.scattering.bead_uncertainty import (
    build_uncertainty_budget,
    propagate_bead_uncertainty,
    propagate_detector_uncertainty,
)
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


def resolve_table_refractive_index(
    rows: list[dict[str, Any]],
    *,
    column_name: str,
    fallback_value: Any,
    wavelength_nm: Any = 488.0,
) -> Any:
    """Resolve a numeric index or material name entered in the table."""
    for row in reversed(rows):
        raw_value = row.get(column_name)

        if isinstance(raw_value, bool) or raw_value in (None, ""):
            continue

        if isinstance(raw_value, (int, float)):
            parsed_value = float(raw_value)

            if np.isfinite(parsed_value) and parsed_value > 0.0:
                return parsed_value

            continue

        if not isinstance(raw_value, str):
            continue

        raw_value_text = raw_value.strip()

        try:
            parsed_value = float(raw_value_text)
        except ValueError:
            parsed_value = None

        if parsed_value is not None:
            if np.isfinite(parsed_value) and parsed_value > 0.0:
                return parsed_value

            continue

        parsed_value = casting.labeled_refractive_index(value=raw_value_text)
        if parsed_value is None:
            try:
                parsed_value = resolve_refractive_index_value(
                    raw_value_text,
                    wavelength_nm=wavelength_nm,
                )
            except (KeyError, TypeError, ValueError):
                continue

        if parsed_value > 0.0:
            return parsed_value

    return fallback_value


@dataclass(frozen=True)
class CalibrationResult:
    """
    Result of the scattering calibration service.

    This object intentionally contains plain Python values only. It does not
    depend on Dash. The Dash callback decides how to translate None values into
    dash.no_update when needed.
    """

    figure_store: dict[str, Any] | None = None
    model_figure_store: dict[str, Any] | None = None
    calibration_store: dict[str, Any] | None = None
    bead_table_data: list[dict[str, Any]] | None = None
    slope_out: str = ""
    intercept_out: str = ""
    r_squared_out: str = ""
    apply_status: str = ""
    fit_summary: str = ""

    def to_tuple(self) -> tuple:
        """
        Convert the result to the tuple shape expected by the calibration callback.
        """
        return (
            self.figure_store,
            self.model_figure_store,
            self.calibration_store,
            self.bead_table_data,
            self.slope_out,
            self.intercept_out,
            self.r_squared_out,
            self.apply_status,
        )


def build_instrument_response_figure(
    *,
    measured_peak_positions: np.ndarray,
    expected_coupling_values: np.ndarray,
    particle_diameters_nm: np.ndarray,
    slope: float,
    intercept: float,
    force_zero_intercept: bool = False,
) -> go.Figure:
    """
    Build the measured signal to modeled coupling-in-watts instrument response figure.

    Axis scaling is intentionally not forced here. The Dash graph callbacks
    apply the selected linear or log display mode.
    """
    figure = go.Figure()

    measured_peak_positions = np.asarray(measured_peak_positions, dtype=float).reshape(-1)
    expected_coupling_values = np.asarray(expected_coupling_values, dtype=float).reshape(-1)
    particle_diameters_nm = np.asarray(particle_diameters_nm, dtype=float).reshape(-1)

    valid_mask = (
        np.isfinite(measured_peak_positions)
        & np.isfinite(expected_coupling_values)
        & np.isfinite(particle_diameters_nm)
        & (measured_peak_positions > 0.0)
        & (expected_coupling_values > 0.0)
        & (particle_diameters_nm > 0.0)
    )

    measured_peak_positions = measured_peak_positions[valid_mask]
    expected_coupling_values = expected_coupling_values[valid_mask]
    particle_diameters_nm = particle_diameters_nm[valid_mask]

    if measured_peak_positions.size == 0:
        return plottings._make_info_figure("No valid instrument response data available.")

    figure.add_trace(
        go.Scatter(
            x=measured_peak_positions,
            y=expected_coupling_values,
            mode="markers+text",
            text=[f"{float(diameter):.6g} nm" for diameter in particle_diameters_nm],
            textposition="top center",
            customdata=[
                "bottom right" if signal == measured_peak_positions.min() else
                "top left" if signal == measured_peak_positions.max() else
                "bottom center" if power < signal * slope + intercept else "top center"
                for signal, power in zip(measured_peak_positions, expected_coupling_values, strict=True)
            ],
            name="Calibration standards",
        )
    )

    if not np.isfinite(slope) or slope <= 0:
        return figure
    fit_y_values = np.geomspace(expected_coupling_values.min(), expected_coupling_values.max(), 200)
    fit_x_values = (fit_y_values - intercept) / slope
    fit_mask = (
        np.isfinite(fit_x_values)
        & np.isfinite(fit_y_values)
        & (fit_y_values > 0.0)
    )

    if np.any(fit_mask):
        figure.add_trace(
            go.Scatter(
                x=fit_x_values[fit_mask],
                y=fit_y_values[fit_mask],
                mode="lines",
                name="Instrument response fit",
            )
        )

    figure.update_layout(
        xaxis_title="Measured peak position [a.u.]",
        yaxis_title="Optical coupling",
        separators=".,",
        hovermode="closest",
        uirevision="scattering_instrument_response_graph",
    )

    return figure


def build_solid_sphere_dense_simulated_coupling_curve(
    *,
    particle_diameters_nm: np.ndarray,
    optical_parameters: scattering.OpticalParameters,
    simulated_curve_point_count: int,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build a dense solid sphere Mie relation for the right graph.
    """
    particle_diameters_nm = np.asarray(particle_diameters_nm, dtype=float).reshape(-1)

    if particle_diameters_nm.size == 0:
        return np.asarray([], dtype=float), np.asarray([], dtype=float)

    if optical_parameters.particle_refractive_index is None:
        raise ValueError("particle_refractive_index is required for Solid Sphere calibration.")

    diameter_min = float(np.min(particle_diameters_nm))
    diameter_max = float(np.max(particle_diameters_nm))

    if diameter_min <= 0.0 or diameter_max <= 0.0:
        return np.asarray([], dtype=float), np.asarray([], dtype=float)

    if diameter_max == diameter_min:
        diameter_max = diameter_min * 1.01

    dense_particle_diameters_nm = np.linspace(diameter_min, diameter_max, int(simulated_curve_point_count))

    dense_modeled_coupling_result = BackEnd.compute_modeled_coupling_from_diameters(
        particle_diameters_nm=dense_particle_diameters_nm,
        wavelength_nm=optical_parameters.wavelength_nm,
        source_numerical_aperture=optical_parameters.source_numerical_aperture,
        optical_power_watt=optical_parameters.optical_power_watt,
        detector_numerical_aperture=optical_parameters.detector_numerical_aperture,
        medium_refractive_index=optical_parameters.medium_refractive_index,
        particle_refractive_index=float(optical_parameters.particle_refractive_index),
        detector_cache_numerical_aperture=optical_parameters.modeling_detector_cache_numerical_aperture,
        detector_phi_offset_degree=optical_parameters.detector_phi_angle_degree,
        detector_gamma_offset_degree=optical_parameters.detector_gamma_angle_degree,
        polarization_angle_degree=optical_parameters.polarization_angle_degree,
        detector_sampling=optical_parameters.detector_sampling,
        detector_angular_weights=optical_parameters.detector_angular_weights,
    )

    return (
        np.asarray(dense_modeled_coupling_result.particle_diameters_nm, dtype=float).reshape(-1),
        np.asarray(dense_modeled_coupling_result.expected_coupling_values, dtype=float).reshape(-1),
    )


def build_core_shell_dense_simulated_coupling_curve(
    *,
    core_diameters_nm: np.ndarray,
    shell_thicknesses_nm: np.ndarray,
    optical_parameters: scattering.OpticalParameters,
    simulated_curve_point_count: int,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build a dense core shell Mie relation for the right graph.
    """
    core_diameters_nm = np.asarray(core_diameters_nm, dtype=float).reshape(-1)
    shell_thicknesses_nm = np.asarray(shell_thicknesses_nm, dtype=float).reshape(-1)

    valid_mask = (
        np.isfinite(core_diameters_nm)
        & np.isfinite(shell_thicknesses_nm)
        & (core_diameters_nm > 0.0)
        & (shell_thicknesses_nm > 0.0)
    )
    core_diameters_nm = core_diameters_nm[valid_mask]
    shell_thicknesses_nm = shell_thicknesses_nm[valid_mask]

    if core_diameters_nm.size == 0:
        return np.asarray([], dtype=float), np.asarray([], dtype=float)

    if optical_parameters.core_refractive_index is None:
        raise ValueError("core_refractive_index is required for Core/Shell Sphere calibration.")

    if optical_parameters.shell_refractive_index is None:
        raise ValueError("shell_refractive_index is required for Core/Shell Sphere calibration.")

    outer_diameters_nm = core_diameters_nm + 2.0 * shell_thicknesses_nm
    outer_diameter_min = float(np.min(outer_diameters_nm))
    outer_diameter_max = float(np.max(outer_diameters_nm))

    if outer_diameter_min <= 0.0 or outer_diameter_max <= 0.0:
        return np.asarray([], dtype=float), np.asarray([], dtype=float)

    if outer_diameter_max == outer_diameter_min:
        outer_diameter_max = outer_diameter_min * 1.01

    dense_outer_diameters_nm = np.linspace(outer_diameter_min, outer_diameter_max, int(simulated_curve_point_count))
    fixed_shell_thickness_nm = float(np.median(shell_thicknesses_nm))
    dense_core_diameters_nm = dense_outer_diameters_nm - 2.0 * fixed_shell_thickness_nm

    valid_dense_mask = np.isfinite(dense_core_diameters_nm) & (dense_core_diameters_nm > 0.0)
    dense_core_diameters_nm = dense_core_diameters_nm[valid_dense_mask]
    dense_shell_thicknesses_nm = np.full(dense_core_diameters_nm.size, fixed_shell_thickness_nm, dtype=float)

    if dense_core_diameters_nm.size == 0:
        return np.asarray([], dtype=float), np.asarray([], dtype=float)

    dense_modeled_coupling_result = BackEnd.compute_modeled_coupling_from_core_shell_dimensions(
        core_diameters_nm=dense_core_diameters_nm,
        shell_thicknesses_nm=dense_shell_thicknesses_nm,
        wavelength_nm=optical_parameters.wavelength_nm,
        source_numerical_aperture=optical_parameters.source_numerical_aperture,
        optical_power_watt=optical_parameters.optical_power_watt,
        detector_numerical_aperture=optical_parameters.detector_numerical_aperture,
        medium_refractive_index=optical_parameters.medium_refractive_index,
        core_refractive_index=float(optical_parameters.core_refractive_index),
        shell_refractive_index=float(optical_parameters.shell_refractive_index),
        detector_cache_numerical_aperture=optical_parameters.modeling_detector_cache_numerical_aperture,
        detector_phi_offset_degree=optical_parameters.detector_phi_angle_degree,
        detector_gamma_offset_degree=optical_parameters.detector_gamma_angle_degree,
        polarization_angle_degree=optical_parameters.polarization_angle_degree,
        detector_sampling=optical_parameters.detector_sampling,
        detector_angular_weights=optical_parameters.detector_angular_weights,
    )

    return (
        np.asarray(dense_modeled_coupling_result.particle_diameters_nm, dtype=float).reshape(-1),
        np.asarray(dense_modeled_coupling_result.expected_coupling_values, dtype=float).reshape(-1),
    )


def build_calibration_standard_mie_relation_figure(
    *,
    particle_diameters_nm: np.ndarray,
    expected_coupling_values: np.ndarray,
    dense_particle_diameters_nm: np.ndarray,
    dense_expected_coupling_values: np.ndarray,
    simulated_curve_point_count: int,
    diameter_axis_title: str = "Outer diameter [nm]",
) -> go.Figure:
    """
    Build the calibration standard Mie relation figure.
    """
    figure = go.Figure()

    point_x_values = np.asarray(particle_diameters_nm, dtype=float).reshape(-1)
    point_y_values = np.asarray(expected_coupling_values, dtype=float).reshape(-1)
    line_x_values = np.asarray(dense_particle_diameters_nm, dtype=float).reshape(-1)
    line_y_values = np.asarray(dense_expected_coupling_values, dtype=float).reshape(-1)

    point_mask = (
        np.isfinite(point_x_values)
        & np.isfinite(point_y_values)
        & (point_x_values > 0.0)
        & (point_y_values > 0.0)
    )
    line_mask = (
        np.isfinite(line_x_values)
        & np.isfinite(line_y_values)
        & (line_x_values > 0.0)
        & (line_y_values > 0.0)
    )

    point_x_values = point_x_values[point_mask]
    point_y_values = point_y_values[point_mask]
    line_x_values = line_x_values[line_mask]
    line_y_values = line_y_values[line_mask]

    if point_x_values.size == 0 and line_x_values.size == 0:
        return plottings._make_info_figure("No valid standards to plot.")

    if line_x_values.size > 0:
        line_order = np.argsort(line_x_values)
        line_x_values = line_x_values[line_order]
        line_y_values = line_y_values[line_order]
        figure.add_trace(
            go.Scatter(
                x=line_x_values,
                y=line_y_values,
                mode="lines",
                name=f"Mie relation ({int(simulated_curve_point_count)} points)",
            )
        )

    if point_x_values.size > 0:
        point_order = np.argsort(point_x_values)
        point_x_values = point_x_values[point_order]
        point_y_values = point_y_values[point_order]
        figure.add_trace(
            go.Scatter(
                x=point_x_values,
                y=point_y_values,
                mode="markers+text",
                name="Calibration standards",
                text=[f"{float(value):.6g} nm" for value in point_x_values],
                textposition="top center",
            )
        )

    figure.update_layout(
        xaxis_title=diameter_axis_title,
        yaxis_title="Coupling [W]",
        separators=".,",
        hovermode="closest",
        uirevision="scattering_standard_mie_relation_graph",
    )

    return figure


def build_calibration_standard_diameter_peak_position_figure(
    *,
    current_table_rows: list[dict[str, Any]] | None,
    mie_model: Any,
    peak_payload: dict[str, Any] | None = None,
) -> go.Figure:
    """Plot peak locations with conditional within-acquisition uncertainty.

    Parameters
    ----------
    current_table_rows : list of dict or None
        Current bead diameters in nm and measured peak positions in a.u.
    mie_model : str
        Determines whether to use the particle or outer diameter.
    peak_payload : dict or None
        Committed detection results, including optional 95% center intervals.

    Returns
    -------
    go.Figure
        Measured peaks with asymmetric signal bars only for unique matches.
    """
    resolved_mie_model = scattering.resolve_mie_model(mie_model)
    diameter_column = (
        "outer_diameter_nm"
        if resolved_mie_model == "Core/Shell Sphere"
        else "particle_diameter_nm"
    )
    diameter_values: list[float] = []
    measured_peak_values: list[float] = []


    for row in current_table_rows or []:
        if not isinstance(row, dict):
            continue
        try:
            measured_peak_position = float(row.get("measured_peak_position"))
            diameter_nm = float(row.get(diameter_column))
        except (TypeError, ValueError):
            continue
        if not np.isfinite(measured_peak_position) or not np.isfinite(diameter_nm):
            continue
        if measured_peak_position <= 0.0 or diameter_nm <= 0.0:
            continue
        diameter_values.append(diameter_nm)
        measured_peak_values.append(measured_peak_position)

    if not diameter_values:
        return plottings._make_info_figure(
            "No valid standards to plot."
        )

    point_order = np.argsort(np.asarray(diameter_values, dtype=float))
    ordered_diameter_values = np.asarray(diameter_values, dtype=float)[point_order]
    ordered_measured_peak_values = np.asarray(measured_peak_values, dtype=float)[point_order]
    figure = go.Figure(
        go.Scatter(
            x=ordered_diameter_values.tolist(),
            y=ordered_measured_peak_values.tolist(),
            mode="lines+markers+text",
            name="Calibration standards",
            line={"shape": "linear"},
            text=[f"{diameter:.6g} nm" for diameter in ordered_diameter_values],
            textposition="top center",
        )
    )
    figure.update_layout(
        xaxis_title=(
            "Outer diameter [nm]"
            if resolved_mie_model == "Core/Shell Sphere"
            else "Diameter [nm]"
        ),
        yaxis_title="Measured peak position [a.u.]",
        separators=".,",
        hovermode="closest",
        uirevision="scattering_standard_diameter_peak_position_graph",
    )
    if not isinstance(peak_payload, dict) or peak_payload.get("rosetta_settings_preview"):
        return figure

    # The scattering table rounds detections to one decimal place. Avoid assigning
    # another population's uncertainty after edits, reordering or rounding ties.
    intervals = {}
    for entry in peak_payload.get("peak_position_intervals") or []:
        try:
            position = float(entry["position"])
            lower, upper = map(float, entry["limits"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (0 < lower < position < upper < np.inf):
            continue
        key = round(position, 1)
        intervals[key] = None if key in intervals else (lower, upper)

    plus, minus, labels = [], [], []
    for signal in ordered_measured_peak_values:
        limits = intervals.get(signal)
        if limits and measured_peak_values.count(signal) == 1 and limits[0] < signal < limits[1]:
            lower, upper = limits
            plus.append(float(upper - signal))
            minus.append(float(signal - lower))
            estimate, low, high = format_interval(center=signal, lower=lower, upper=upper)
            labels.append(f"{estimate} a.u.<br>Peak center 95% CI [{low}, {high}] a.u.")
        else:
            plus.append(None)
            minus.append(None)
            labels.append(f"{signal:.1f} a.u.")

    if any(value is not None for value in plus):
        figure.data[0].update(
            error_y=dict(type="data", symmetric=False, array=plus, arrayminus=minus, width=5, thickness=1.6),
            customdata=labels,
        )
    return figure


def overlay_measured_peaks(
    *,
    figure: go.Figure,
    peak_payload: dict[str, Any] | None,
) -> go.Figure:
    """Overlay measured peaks on the styled coupling figure at shared diameters.

    Parameters
    ----------
    figure : go.Figure
        Coupling in watts versus diameter in nanometres. Updated in place.
    peak_payload : dict or None
        Saved measured peak positions in arbitrary units versus diameter in nanometres.

    Returns
    -------
    go.Figure
        The coupling figure with an independent right scale when peaks are available.
    """
    if not figure.data:
        return figure

    figure.update_yaxes(
        title_text="Optical coupling [W]", title_standoff=12, automargin=True,
        tickformat=".3~s", tickfont_size=14, nticks=5 if figure.layout.yaxis.type == "log" else 7,
    )
    if not isinstance(peak_payload, dict) or not peak_payload.get("data"):
        return figure

    try:
        peaks = go.Figure(peak_payload)
    except (ValueError, TypeError):
        logging.getLogger(__name__).exception("Could not restore measured peaks.")
        return figure

    coupling_color = "#2459a8"
    peak_color = "#b4490b"
    figure.update_traces(
        line_color=coupling_color,
        marker_color=coupling_color,
        hovertemplate="%{x:.6~g} nm · %{y:.5g} W<extra></extra>",
    )
    # Fixed diameter labels would obscure nearby measurements on the second axis.
    figure.update_traces(selector=dict(mode="markers+text"), mode="markers", text=None)
    figure.update_yaxes(color=coupling_color)
    # Share typography and scale type, leaving each quantity to autorange independently.
    figure.update_layout(
        yaxis2=dict(
            overlaying="y",
            side="right",
            color=peak_color,
            title=dict(text="Measured peak position [a.u.]", font=figure.layout.yaxis.title.font, standoff=10),
            tickfont=figure.layout.yaxis.tickfont,
            tickformat=".3~s",
            nticks=figure.layout.yaxis.nticks,
            type=figure.layout.yaxis.type,
            automargin=True,
            showgrid=False,
            zeroline=False,
        ),
    )
    standard = figure.data[-1]
    measured = peaks.data[0]
    measured.update(
        yaxis="y2",
        name="Measured peaks",
        mode="lines+markers",
        text=None,
        line=dict(color=peak_color, dash="dash", width=standard.line.width),
        marker=dict(color=peak_color, symbol="diamond-open", size=(standard.marker.size or 7) + 6, line_width=2),
        hovertemplate="%{x:.6~g} nm · %{y:.5g} a.u.<extra></extra>",
    )
    if measured.error_y.array is not None:
        measured.error_y.color = peak_color
        measured.name = "Measured peaks (95% CI)"
        measured.hovertemplate = "%{x:.6~g} nm · %{customdata}<extra></extra>"
    figure.add_trace(measured)
    return figure


def build_calibration_standard_mie_relation_figure_store(
    *,
    mie_model: Any,
    current_table_rows: list[dict[str, Any]] | None,
    medium_refractive_index: Any,
    particle_refractive_index: Any,
    core_refractive_index: Any,
    shell_refractive_index: Any,
    wavelength_nm: Any,
    detector_numerical_aperture: Any,
    detector_cache_numerical_aperture: Any,
    blocker_bar_numerical_aperture: Any,
    detector_sampling: Any,
    detector_phi_angle_degree: Any,
    detector_gamma_angle_degree: Any,
    detector_configuration_preset: Any = None,
    detector_angular_weighting_json: Any = None,
    simulated_curve_point_count: int,
    logger: logging.Logger,
) -> dict[str, Any]:
    """
    Build a serialized calibration standard Mie relation figure from table rows.
    """
    try:
        resolved_mie_model = scattering.resolve_mie_model(mie_model)
        optical_parameters = scattering.parse_optical_parameters(
            medium_refractive_index=medium_refractive_index,
            particle_refractive_index=particle_refractive_index,
            core_refractive_index=core_refractive_index,
            shell_refractive_index=shell_refractive_index,
            wavelength_nm=wavelength_nm,
            detector_numerical_aperture=detector_numerical_aperture,
            detector_cache_numerical_aperture=detector_cache_numerical_aperture,
            blocker_bar_numerical_aperture=blocker_bar_numerical_aperture,
            detector_sampling=detector_sampling,
            detector_phi_angle_degree=detector_phi_angle_degree,
            detector_gamma_angle_degree=detector_gamma_angle_degree,
            detector_configuration_preset=detector_configuration_preset,
            detector_angular_weighting_json=detector_angular_weighting_json,
        )

        if resolved_mie_model == "Core/Shell Sphere":
            core_diameters_nm: list[float] = []
            shell_thicknesses_nm: list[float] = []
            outer_diameters_nm: list[float] = []
            expected_coupling_values: list[float] = []

            for row in current_table_rows or []:
                if not isinstance(row, dict):
                    continue
                try:
                    core_diameter_nm = float(row.get("core_diameter_nm"))
                    shell_thickness_nm = float(row.get("shell_thickness_nm"))
                    expected_coupling = float(row.get("expected_coupling"))
                except (TypeError, ValueError):
                    continue

                if core_diameter_nm <= 0.0 or shell_thickness_nm <= 0.0 or expected_coupling <= 0.0:
                    continue

                core_diameters_nm.append(core_diameter_nm)
                shell_thicknesses_nm.append(shell_thickness_nm)
                outer_diameters_nm.append(core_diameter_nm + 2.0 * shell_thickness_nm)
                expected_coupling_values.append(expected_coupling)

            dense_outer_diameters_nm, dense_expected_coupling_values = build_core_shell_dense_simulated_coupling_curve(
                core_diameters_nm=np.asarray(core_diameters_nm, dtype=float),
                shell_thicknesses_nm=np.asarray(shell_thicknesses_nm, dtype=float),
                optical_parameters=optical_parameters,
                simulated_curve_point_count=simulated_curve_point_count,
            )

            figure = build_calibration_standard_mie_relation_figure(
                particle_diameters_nm=np.asarray(outer_diameters_nm, dtype=float),
                expected_coupling_values=np.asarray(expected_coupling_values, dtype=float),
                dense_particle_diameters_nm=dense_outer_diameters_nm,
                dense_expected_coupling_values=dense_expected_coupling_values,
                simulated_curve_point_count=simulated_curve_point_count,
                diameter_axis_title="Outer diameter [nm]",
            )
        else:
            particle_diameters_nm: list[float] = []
            expected_coupling_values: list[float] = []

            for row in current_table_rows or []:
                if not isinstance(row, dict):
                    continue
                try:
                    particle_diameter_nm = float(row.get("particle_diameter_nm"))
                    expected_coupling = float(row.get("expected_coupling"))
                except (TypeError, ValueError):
                    continue

                if particle_diameter_nm <= 0.0 or expected_coupling <= 0.0:
                    continue

                particle_diameters_nm.append(particle_diameter_nm)
                expected_coupling_values.append(expected_coupling)

            dense_particle_diameters_nm, dense_expected_coupling_values = build_solid_sphere_dense_simulated_coupling_curve(
                particle_diameters_nm=np.asarray(particle_diameters_nm, dtype=float),
                optical_parameters=optical_parameters,
                simulated_curve_point_count=simulated_curve_point_count,
            )

            figure = build_calibration_standard_mie_relation_figure(
                particle_diameters_nm=np.asarray(particle_diameters_nm, dtype=float),
                expected_coupling_values=np.asarray(expected_coupling_values, dtype=float),
                dense_particle_diameters_nm=dense_particle_diameters_nm,
                dense_expected_coupling_values=dense_expected_coupling_values,
                simulated_curve_point_count=simulated_curve_point_count,
                diameter_axis_title="Diameter [nm]",
            )

        return figure.to_dict()
    except Exception:
        logger.exception(
            "Failed to build calibration standard Mie relation figure store from current_table_rows=%r",
            current_table_rows,
        )
        return plottings._make_info_figure("Failed to render calibration standard Mie relation graph.").to_dict()


def build_missing_input_result(
    message: str,
) -> CalibrationResult:
    """
    Build a calibration result for missing required inputs.
    """
    left_figure = plottings._make_info_figure(message)
    right_figure = plottings._make_info_figure(message)

    return CalibrationResult(
        figure_store=left_figure.to_dict(),
        model_figure_store=right_figure.to_dict(),
        calibration_store=None,
        bead_table_data=None,
        slope_out="",
        intercept_out="",
        r_squared_out="",
        apply_status=message,
    )


def style_response_plot(*, figure: go.Figure) -> None:
    """Expose available bands through the legend, leaving the curve clear initially."""
    if not any(trace.name == "Instrument response fit" for trace in figure.data):
        return
    figure.update_yaxes(title_text="Optical coupling", tickformat=".3~s", ticksuffix="W",
                        title_standoff=14, automargin=True)
    figure.update_xaxes(title_text="Measured signal (a.u.)", automargin=True, title_standoff=12,
                        tickformat=".3~s", tickfont_size=14, showgrid=False)
    figure.update_yaxes(tickfont_size=14, gridcolor="rgba(116, 144, 176, 0.19)")
    figure.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=12, r=28, b=12, t=24),
        showlegend=True,
        legend=dict(orientation="h", x=0, xanchor="left", y=1.02, yanchor="bottom", borderwidth=0,
                    itemclick="toggle", font=dict(size=13)),
    )
    for trace in figure.data:
        meta = trace.meta or {}
        if meta.get("signal_interval") or meta.get("signal_band") or meta.get("detector_band"):
            trace.visible = False
            trace.showlegend = False
        elif meta.get("bead_band"):
            trace.name = "Bead uncertainty"
            trace.visible = "legendonly" if len(trace.x) else False
            trace.showlegend = True
            trace.fillcolor = "rgba(8, 159, 146, 0.18)"
            trace.line.update(color="#089f92", width=1)
            trace.zorder = -1
        elif trace.name == "Calibration standards":
            trace.name = "Bead standards"
            if trace.text:
                # Plotly stores numeric arrays as binary data after Dash serialization.
                # The displayed labels remain aligned with the signal order via customdata.
                if trace.customdata is not None:
                    trace.textposition = list(trace.customdata)
                trace.textfont.size = 14
            trace.marker.update(size=10, color="#2865cc", line=dict(width=1.5, color="#fff"))
            trace.hovertemplate = "%{text}<br>Signal %{x:.5g} a.u.<br>Coupling %{y:.4~s}W<extra></extra>"
        elif trace.name == "Instrument response fit":
            trace.name = "Calibration fit"
            trace.line.update(color="#13877f", width=2.5)
            trace.hovertemplate = "Signal %{x:.5g} a.u.<br>Coupling %{y:.4~s}W<extra></extra>"


def describe_response_fit(*, figure: go.Figure) -> str:
    """Summarize the measured range and largest relative signal residual."""
    standards, fit = figure["data"][:2]
    signal = np.asarray(standards["x"], dtype=float)
    coupling = np.asarray(standards["y"], dtype=float)
    predicted = np.interp(coupling, fit["y"], fit["x"])
    residual = np.abs(predicted / signal - 1)
    worst = int(np.argmax(residual))
    return (
        f"{signal.size} standards · {signal.min():.4g}–{signal.max():.4g} a.u. · "
        f"Largest signal deviation {residual[worst]:.2%} at {standards['text'][worst]}"
    )


def add_model_band(*, figure: go.Figure, uncertainty: dict[str, Any] | None, source: str) -> str:
    """Add a source-specific 95% coupling band at fixed measured signals."""
    if not uncertainty:
        return ""
    if uncertainty["nonlinear"]:
        return f"{source} response is nonlinear. Band withheld."
    lower, upper = uncertainty["coupling_factors_95"]
    fit = next(trace for trace in figure.data if trace.name == "Instrument response fit")
    signal, coupling = np.asarray(fit.x), np.asarray(fit.y)
    key = "detector_band" if source == "Detector" else "bead_band"
    figure.add_trace(go.Scatter(
        name=f"{source} (≈95%)", mode="lines", fill="toself",
        x=np.r_[signal, signal[::-1]].tolist(),
        y=np.r_[coupling * lower, coupling[::-1] * upper].tolist(),
        visible="legendonly", showlegend=True,
        line=dict(color="rgba(0,0,0,0)", width=0), hoverinfo="skip",
        meta={key: True, "relative_sd": uncertainty["log_slope_sd"]},
    ))
    return f"{source} {lower - 1:+.2%} / {upper - 1:+.2%}".replace("-", "−")


def calibration_bands(*, figure, metadata):
    """Display bead uncertainty only. Keep the full budget in the calibration metadata."""
    # Keep legend choices across axis changes, reset them for a fresh fit.
    figure.update_layout(legend_uirevision=uuid4().hex)
    text = add_model_band(figure=figure, uncertainty=metadata.get("bead_uncertainty"), source="Beads")
    return f"Approximate 95% coupling range at fixed signal · {text}" if text else ""


def run_solid_sphere_calibration(
    *,
    uploaded_fcs_path: str,
    detector_column: str,
    current_table_rows: list[dict[str, Any]],
    optical_parameters: scattering.OpticalParameters,
    detector_angular_weighting_json: Any = None,
    force_zero_intercept: bool,
    simulated_curve_point_count: int,
    bead_uncertainties: dict[str, float | None] | None = None,
    detector_uncertainties: dict[str, Any] | None = None,
) -> CalibrationResult:
    """
    Run solid sphere scattering instrument response calibration.
    """
    if optical_parameters.particle_refractive_index is None:
        raise ValueError("particle_refractive_index is required for Solid Sphere calibration.")

    scattering_backend = BackEnd()
    scattering_backend.fcs_file_path = uploaded_fcs_path
    parsed_sphere_rows = scattering.parse_sphere_rows_for_fit(rows=current_table_rows)

    if parsed_sphere_rows.row_count < 2:
        left_figure = plottings._make_info_figure(
            "Enter at least 2 valid standard rows with particle diameter and measured peak position."
        )
        right_figure = plottings._make_info_figure("You may need to click Compute Standard Coupling first.")
        return CalibrationResult(
            figure_store=left_figure.to_dict(),
            model_figure_store=right_figure.to_dict(),
            calibration_store=None,
            bead_table_data=None,
            slope_out="",
            intercept_out="",
            r_squared_out="",
            apply_status="Need at least 2 valid calibration standard rows.",
        )

    model = scattering_backend.compute_modeled_coupling_from_diameters
    parameters = dict(
        particle_diameters_nm=parsed_sphere_rows.particle_diameters_nm,
        wavelength_nm=optical_parameters.wavelength_nm,
        source_numerical_aperture=optical_parameters.source_numerical_aperture,
        optical_power_watt=optical_parameters.optical_power_watt,
        detector_numerical_aperture=optical_parameters.detector_numerical_aperture,
        medium_refractive_index=optical_parameters.medium_refractive_index,
        particle_refractive_index=float(optical_parameters.particle_refractive_index),
        detector_cache_numerical_aperture=optical_parameters.modeling_detector_cache_numerical_aperture,
        detector_phi_offset_degree=optical_parameters.detector_phi_angle_degree,
        detector_gamma_offset_degree=optical_parameters.detector_gamma_angle_degree,
        polarization_angle_degree=optical_parameters.polarization_angle_degree,
        detector_sampling=optical_parameters.detector_sampling,
        detector_angular_weights=optical_parameters.detector_angular_weights,
    )

    modeled_coupling_result = model(**parameters)
    measured_peak_positions = np.asarray(parsed_sphere_rows.measured_peak_positions, dtype=float).reshape(-1)
    particle_diameters_nm = np.asarray(modeled_coupling_result.particle_diameters_nm, dtype=float).reshape(-1)
    expected_coupling_values = np.asarray(modeled_coupling_result.expected_coupling_values, dtype=float).reshape(-1)

    dense_particle_diameters_nm, dense_expected_coupling_values = build_solid_sphere_dense_simulated_coupling_curve(
        particle_diameters_nm=particle_diameters_nm,
        optical_parameters=optical_parameters,
        simulated_curve_point_count=simulated_curve_point_count,
    )

    uncertainty = propagate_bead_uncertainty(
        model=model, parameters=parameters, signals=measured_peak_positions,
        coupling=expected_coupling_values, rows=[current_table_rows[index] for index in parsed_sphere_rows.row_indices],
        **(bead_uncertainties or {}),
    )
    detector_error = propagate_detector_uncertainty(
        model=model, parameters=parameters, signals=measured_peak_positions, coupling=expected_coupling_values,
        optics=optical_parameters, deviations=detector_uncertainties, angular_weighting=detector_angular_weighting_json,
    ) if force_zero_intercept or detector_uncertainties else None
    if (uncertainty or detector_error) and not force_zero_intercept:
        raise ValueError("Uncertainty requires the zero-intercept fit.")
    metadata = {
        "uncertainty_budget": build_uncertainty_budget(detector_error=detector_error, bead_error=uncertainty),
        **({"bead_uncertainty": uncertainty} if uncertainty else {}),
        **({"detector_uncertainty": detector_error} if detector_error else {}),
        "measured_channel": str(detector_column),
        "uploaded_fcs_path": str(uploaded_fcs_path),
    }

    build_result = scattering.build_solid_sphere_scattering_calibration_from_standard_data(
        detector_column=str(detector_column),
        current_table_rows=current_table_rows,
        measured_peak_positions=measured_peak_positions,
        particle_diameters_nm=particle_diameters_nm,
        expected_coupling_values=expected_coupling_values,
        dense_particle_diameters_nm=dense_particle_diameters_nm,
        dense_expected_coupling_values=dense_expected_coupling_values,
        optical_parameters=optical_parameters,
        metadata=metadata,
        force_zero_intercept=bool(force_zero_intercept),
    )

    left_figure = build_instrument_response_figure(
        measured_peak_positions=build_result.measured_peak_positions,
        expected_coupling_values=build_result.standard_coupling_values,
        particle_diameters_nm=build_result.standard_diameters_nm,
        slope=build_result.instrument_response.slope,
        intercept=build_result.instrument_response.intercept,
        force_zero_intercept=bool(force_zero_intercept),
    )
    status = calibration_bands(figure=left_figure, metadata=metadata)
    right_figure = build_calibration_standard_mie_relation_figure(
        particle_diameters_nm=particle_diameters_nm,
        expected_coupling_values=expected_coupling_values,
        dense_particle_diameters_nm=dense_particle_diameters_nm,
        dense_expected_coupling_values=dense_expected_coupling_values,
        simulated_curve_point_count=simulated_curve_point_count,
        diameter_axis_title="Diameter [nm]",
    )

    return CalibrationResult(
        figure_store=left_figure.to_dict(),
        model_figure_store=right_figure.to_dict(),
        calibration_store=build_result.calibration.to_dict(),
        bead_table_data=build_result.updated_table_rows,
        slope_out=f"{1 / build_result.instrument_response.slope:.6g}",
        intercept_out=f"{-build_result.instrument_response.intercept / build_result.instrument_response.slope or 0.0:.6g}",
        r_squared_out=f"{build_result.instrument_response.r_squared:.6g}",
        fit_summary=describe_response_fit(figure=left_figure),
        apply_status=status or "Instrument response fitted successfully.",
    )


def run_core_shell_calibration(
    *,
    uploaded_fcs_path: str,
    detector_column: str,
    current_table_rows: list[dict[str, Any]],
    optical_parameters: scattering.OpticalParameters,
    detector_angular_weighting_json: Any = None,
    force_zero_intercept: bool,
    simulated_curve_point_count: int,
    bead_uncertainties: dict[str, float | None] | None = None,
    detector_uncertainties: dict[str, Any] | None = None,
) -> CalibrationResult:
    """
    Run core shell sphere scattering instrument response calibration.
    """
    if optical_parameters.core_refractive_index is None:
        raise ValueError("core_refractive_index is required for Core/Shell Sphere calibration.")

    if optical_parameters.shell_refractive_index is None:
        raise ValueError("shell_refractive_index is required for Core/Shell Sphere calibration.")

    scattering_backend = BackEnd()
    scattering_backend.fcs_file_path = uploaded_fcs_path
    parsed_core_shell_rows = scattering.parse_core_shell_rows_for_fit(rows=current_table_rows)

    if parsed_core_shell_rows.row_count < 2:
        left_figure = plottings._make_info_figure(
            "Enter at least 2 valid core shell standard rows with measured peak positions."
        )
        right_figure = plottings._make_info_figure("You may need to click Compute Standard Coupling first.")
        return CalibrationResult(
            figure_store=left_figure.to_dict(),
            model_figure_store=right_figure.to_dict(),
            calibration_store=None,
            bead_table_data=None,
            slope_out="",
            intercept_out="",
            r_squared_out="",
            apply_status="Need at least 2 valid core shell standard rows.",
        )

    model = scattering_backend.compute_modeled_coupling_from_core_shell_dimensions
    parameters = dict(
        core_diameters_nm=parsed_core_shell_rows.core_diameters_nm,
        shell_thicknesses_nm=parsed_core_shell_rows.shell_thicknesses_nm,
        wavelength_nm=optical_parameters.wavelength_nm,
        source_numerical_aperture=optical_parameters.source_numerical_aperture,
        optical_power_watt=optical_parameters.optical_power_watt,
        detector_numerical_aperture=optical_parameters.detector_numerical_aperture,
        medium_refractive_index=optical_parameters.medium_refractive_index,
        core_refractive_index=float(optical_parameters.core_refractive_index),
        shell_refractive_index=float(optical_parameters.shell_refractive_index),
        detector_cache_numerical_aperture=optical_parameters.modeling_detector_cache_numerical_aperture,
        detector_phi_offset_degree=optical_parameters.detector_phi_angle_degree,
        detector_gamma_offset_degree=optical_parameters.detector_gamma_angle_degree,
        polarization_angle_degree=optical_parameters.polarization_angle_degree,
        detector_sampling=optical_parameters.detector_sampling,
        detector_angular_weights=optical_parameters.detector_angular_weights,
    )

    modeled_coupling_result = model(**parameters)
    measured_peak_positions = np.asarray(parsed_core_shell_rows.measured_peak_positions, dtype=float).reshape(-1)
    outer_diameters_nm = np.asarray(modeled_coupling_result.particle_diameters_nm, dtype=float).reshape(-1)
    expected_coupling_values = np.asarray(modeled_coupling_result.expected_coupling_values, dtype=float).reshape(-1)

    dense_outer_diameters_nm, dense_expected_coupling_values = build_core_shell_dense_simulated_coupling_curve(
        core_diameters_nm=parsed_core_shell_rows.core_diameters_nm,
        shell_thicknesses_nm=parsed_core_shell_rows.shell_thicknesses_nm,
        optical_parameters=optical_parameters,
        simulated_curve_point_count=simulated_curve_point_count,
    )

    uncertainty = propagate_bead_uncertainty(
        model=model, parameters=parameters, signals=measured_peak_positions,
        coupling=expected_coupling_values, rows=[current_table_rows[index] for index in parsed_core_shell_rows.row_indices],
        **(bead_uncertainties or {}),
    )
    detector_error = propagate_detector_uncertainty(
        model=model, parameters=parameters, signals=measured_peak_positions, coupling=expected_coupling_values,
        optics=optical_parameters, deviations=detector_uncertainties, angular_weighting=detector_angular_weighting_json,
    ) if force_zero_intercept or detector_uncertainties else None
    if (uncertainty or detector_error) and not force_zero_intercept:
        raise ValueError("Uncertainty requires the zero-intercept fit.")
    metadata = {
        "uncertainty_budget": build_uncertainty_budget(detector_error=detector_error, bead_error=uncertainty),
        **({"bead_uncertainty": uncertainty} if uncertainty else {}),
        **({"detector_uncertainty": detector_error} if detector_error else {}),
        "measured_channel": str(detector_column),
        "uploaded_fcs_path": str(uploaded_fcs_path),
    }

    build_result = scattering.build_core_shell_scattering_calibration_from_standard_data(
        detector_column=str(detector_column),
        current_table_rows=current_table_rows,
        measured_peak_positions=measured_peak_positions,
        core_diameters_nm=parsed_core_shell_rows.core_diameters_nm,
        shell_thicknesses_nm=parsed_core_shell_rows.shell_thicknesses_nm,
        outer_diameters_nm=outer_diameters_nm,
        expected_coupling_values=expected_coupling_values,
        dense_outer_diameters_nm=dense_outer_diameters_nm,
        dense_expected_coupling_values=dense_expected_coupling_values,
        optical_parameters=optical_parameters,
        metadata=metadata,
        force_zero_intercept=bool(force_zero_intercept),
    )

    left_figure = build_instrument_response_figure(
        measured_peak_positions=build_result.measured_peak_positions,
        expected_coupling_values=build_result.standard_coupling_values,
        particle_diameters_nm=build_result.standard_diameters_nm,
        slope=build_result.instrument_response.slope,
        intercept=build_result.instrument_response.intercept,
        force_zero_intercept=bool(force_zero_intercept),
    )
    status = calibration_bands(figure=left_figure, metadata=metadata)
    right_figure = build_calibration_standard_mie_relation_figure(
        particle_diameters_nm=outer_diameters_nm,
        expected_coupling_values=expected_coupling_values,
        dense_particle_diameters_nm=dense_outer_diameters_nm,
        dense_expected_coupling_values=dense_expected_coupling_values,
        simulated_curve_point_count=simulated_curve_point_count,
        diameter_axis_title="Outer diameter [nm]",
    )

    return CalibrationResult(
        figure_store=left_figure.to_dict(),
        model_figure_store=right_figure.to_dict(),
        calibration_store=build_result.calibration.to_dict(),
        bead_table_data=build_result.updated_table_rows,
        slope_out=f"{1 / build_result.instrument_response.slope:.6g}",
        intercept_out=f"{-build_result.instrument_response.intercept / build_result.instrument_response.slope or 0.0:.6g}",
        r_squared_out=f"{build_result.instrument_response.r_squared:.6g}",
        fit_summary=describe_response_fit(figure=left_figure),
        apply_status=status or "Core shell instrument response fitted successfully.",
    )


def run_scattering_calibration(
    *,
    uploaded_fcs_path: Any,
    detector_column: Any,
    mie_model: Any,
    bead_table_data: list[dict[str, Any]] | None,
    medium_refractive_index: Any,
    particle_refractive_index: Any,
    core_refractive_index: Any,
    shell_refractive_index: Any,
    wavelength_nm: Any,
    detector_numerical_aperture: Any,
    detector_cache_numerical_aperture: Any,
    blocker_bar_numerical_aperture: Any,
    detector_sampling: Any,
    detector_phi_angle_degree: Any,
    detector_gamma_angle_degree: Any,
    detector_configuration_preset: Any = None,
    detector_angular_weighting_json: Any = None,
    force_zero_intercept: Any = True,
    simulated_curve_point_count: int,
    logger: logging.Logger,
    bead_uncertainties: dict[str, float | None] | None = None,
    detector_uncertainties: dict[str, Any] | None = None,
) -> CalibrationResult:
    """
    Run the scattering calibration workflow.
    """
    logger.debug(
        "run_scattering_calibration called with uploaded_fcs_path=%r detector_column=%r mie_model=%r table_row_count=%r force_zero_intercept=%r",
        uploaded_fcs_path,
        detector_column,
        mie_model,
        None if bead_table_data is None else len(bead_table_data),
        bool(force_zero_intercept),
    )

    try:
        current_table_rows = [dict(row) for row in (bead_table_data or []) if isinstance(row, dict)]
        resolved_mie_model = scattering.resolve_mie_model(mie_model)

        if not uploaded_fcs_path:
            return build_missing_input_result("Missing FCS file.")

        if not detector_column:
            return build_missing_input_result("Missing scattering detector.")

        medium_refractive_index = resolve_table_refractive_index(
            current_table_rows,
            column_name="medium_refractive_index",
            fallback_value=medium_refractive_index,
            wavelength_nm=wavelength_nm,
        )

        if resolved_mie_model == "Solid Sphere":
            particle_refractive_index = resolve_table_refractive_index(
                current_table_rows,
                column_name="particle_refractive_index",
                fallback_value=particle_refractive_index,
                wavelength_nm=wavelength_nm,
            )
        else:
            core_refractive_index = resolve_table_refractive_index(
                current_table_rows,
                column_name="core_refractive_index",
                fallback_value=core_refractive_index,
                wavelength_nm=wavelength_nm,
            )
            shell_refractive_index = resolve_table_refractive_index(
                current_table_rows,
                column_name="shell_refractive_index",
                fallback_value=shell_refractive_index,
                wavelength_nm=wavelength_nm,
            )

        optical_parameters = scattering.parse_optical_parameters(
            medium_refractive_index=medium_refractive_index,
            particle_refractive_index=particle_refractive_index,
            core_refractive_index=core_refractive_index,
            shell_refractive_index=shell_refractive_index,
            wavelength_nm=wavelength_nm,
            detector_numerical_aperture=detector_numerical_aperture,
            detector_cache_numerical_aperture=detector_cache_numerical_aperture,
            blocker_bar_numerical_aperture=blocker_bar_numerical_aperture,
            detector_sampling=detector_sampling,
            detector_phi_angle_degree=detector_phi_angle_degree,
            detector_gamma_angle_degree=detector_gamma_angle_degree,
            detector_configuration_preset=detector_configuration_preset,
            detector_angular_weighting_json=detector_angular_weighting_json,
        )

        logger.debug("Resolved optical parameters=%r", optical_parameters)

        if resolved_mie_model == "Core/Shell Sphere":
            return run_core_shell_calibration(
                bead_uncertainties=bead_uncertainties,
                detector_uncertainties=detector_uncertainties,
                detector_angular_weighting_json=detector_angular_weighting_json,
                uploaded_fcs_path=str(uploaded_fcs_path),
                detector_column=str(detector_column),
                current_table_rows=current_table_rows,
                optical_parameters=optical_parameters,
                force_zero_intercept=bool(force_zero_intercept),
                simulated_curve_point_count=simulated_curve_point_count,
            )

        return run_solid_sphere_calibration(
            bead_uncertainties=bead_uncertainties,
            detector_uncertainties=detector_uncertainties,
            detector_angular_weighting_json=detector_angular_weighting_json,
            uploaded_fcs_path=str(uploaded_fcs_path),
            detector_column=str(detector_column),
            current_table_rows=current_table_rows,
            optical_parameters=optical_parameters,
            force_zero_intercept=bool(force_zero_intercept),
            simulated_curve_point_count=simulated_curve_point_count,
        )
    except Exception as exc:
        logger.exception("Scattering instrument response calibration failed.")
        left_figure = plottings._make_info_figure("Instrument response fitting failed.")
        right_figure = plottings._make_info_figure("Calibration standard Mie relation failed.")
        return CalibrationResult(
            figure_store=left_figure.to_dict(),
            model_figure_store=right_figure.to_dict(),
            calibration_store=None,
            bead_table_data=None,
            slope_out="",
            intercept_out="",
            r_squared_out="",
            apply_status=f"{type(exc).__name__}: {exc}",
        )


def build_section(*args, **kwargs):
    """
    Build the scattering s05_calibration section instance.
    """
    from .main import Calibration

    return Calibration(*args, **kwargs)
