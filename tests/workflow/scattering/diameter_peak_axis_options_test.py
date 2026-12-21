"""Shared axis controls for the scattering diameter plots."""

if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))

import dash
import plotly.graph_objs as go
import pytest
from RosettaX.pages.p03_scattering.ids import Ids
from RosettaX.pages.p03_scattering.sections.s05_calibration import services
from RosettaX.pages.p03_scattering.sections.s05_calibration.main import Calibration
from types import SimpleNamespace


@pytest.mark.parametrize("options, expected_x, expected_y", [
    ([], "linear", "linear"),
    (["x_log"], "log", "linear"),
    (["y_log"], "linear", "log"),
    (["x_log", "y_log"], "log", "log"),
])
def test_diameter_graphs_share_axis_options(monkeypatch, options, expected_x, expected_y):
    """Apply the same scale settings while retaining each saved graph’s data."""
    callbacks = {}
    specifications = {}

    def capture(*args, **kwargs):
        """Record the graph callback and its Dash dependencies."""
        def decorate(function):
            callbacks[function.__name__] = function
            specifications[function.__name__] = args
            return function
        return decorate

    monkeypatch.setattr(dash, "callback", capture)
    section = Calibration(page=SimpleNamespace(ids=Ids()), section_number=5)
    section._register_right_graph_callback()

    dependencies = specifications["update_right_graph"]
    assert any(item.component_id == section.ids.mie_relation_plot_options for item in dependencies)
    state = {
        "calibration_model_graph_payload": go.Figure(go.Scatter(x=[100, 200], y=[0.1, 0.2], mode="markers+text", text=["100 nm", "200 nm"])).to_dict(),
        "calibration_diameter_peak_graph_payload": go.Figure(go.Scatter(x=[100, 200], y=[10, 100])).to_dict(),
    }
    figure = callbacks["update_right_graph"](state, options, {})
    assert figure.layout.xaxis.type == expected_x
    assert figure.layout.yaxis.type == figure.layout.yaxis2.type == expected_y
    assert figure.layout.yaxis.tickformat == figure.layout.yaxis2.tickformat == ".3~s"
    assert figure.layout.yaxis.nticks == figure.layout.yaxis2.nticks == (5 if expected_y == "log" else 7)
    assert figure.layout.yaxis.title.text == "Optical coupling [W]"
    assert figure.layout.yaxis2.overlaying == "y"
    assert figure.layout.yaxis2.side == "right"
    assert figure.layout.yaxis2.showgrid is False
    assert figure.layout.yaxis2.title.text == "Measured peak position [a.u.]"
    coupling, measured = figure.data
    assert coupling.mode == "markers"
    assert "nm" in coupling.hovertemplate and "nm" in measured.hovertemplate
    assert measured.yaxis == "y2"
    assert list(coupling.x) == list(measured.x) == [100, 200]
    assert list(coupling.y) == [0.1, 0.2]
    assert list(measured.y) == [10, 100]
    assert measured.marker.symbol != coupling.marker.symbol

    state["calibration_diameter_peak_graph_payload"] = None
    single = callbacks["update_right_graph"](state, options, {})
    assert len(single.data) == 1
    assert single.layout.yaxis.tickformat == figure.layout.yaxis.tickformat
    assert single.layout.yaxis.nticks == figure.layout.yaxis.nticks
    assert "yaxis2" not in single.layout


@pytest.mark.parametrize("model, column", [
    ("Solid Sphere", "particle_diameter_nm"),
    ("Core/Shell Sphere", "outer_diameter_nm"),
])
@pytest.mark.parametrize("scale", ["linear", "log"])
def test_diameter_intervals_follow_measurements(model, column, scale):
    """Match asymmetric limits by measured position after sorting and table rounding."""
    rows = [
        {column: diameter, "measured_peak_position": peak, "expected_coupling": coupling}
        for diameter, peak, coupling in [(300, 31, 3), (150, 16, ""), (100, 11, 1), (200, 19, 2)]
    ]
    peaks = services.build_calibration_standard_diameter_peak_position_figure(
        current_table_rows=rows, mie_model=model,
        peak_payload={"peak_position_intervals": [
            {"position": 31.03, "limits": [30, 33]},
            {"position": 11, "limits": [9, 12]},
            {"position": 18, "limits": [17, 20]},
        ]},
    )
    model_plot = go.Figure(go.Scatter(x=[100, 200, 300], y=[1, 2, 3]))
    model_plot.update_yaxes(type=scale)
    figure = services.overlay_measured_peaks(figure=model_plot, peak_payload=peaks.to_dict())
    mie, measured = figure.data
    assert list(measured.y) == [11, 16, 19, 31]
    assert mie.error_y.array is None and measured.error_x.array is None
    assert measured.yaxis == "y2"
    assert list(measured.error_y.array) == [1, None, None, 2]
    assert list(measured.error_y.arrayminus) == [2, None, None, 1]
    assert "95% CI [30.0, 33.0]" in measured.customdata[-1]


@pytest.mark.parametrize("payload", [
    None,
    {"rosetta_settings_preview": True, "peak_position_intervals": [{"position": 10, "limits": [9, 11]}]},
    {"peak_position_intervals": [{"position": 10, "limits": [0, 11]}]},
    {"peak_position_intervals": [{"position": value, "limits": [9, 11]} for value in [10, 10.02]]},
])
def test_no_substitute_fit_bars(payload):
    """Do not infer measurement precision from the calibration residuals."""
    peaks = services.build_calibration_standard_diameter_peak_position_figure(
        current_table_rows=[
            dict(particle_diameter_nm=100, measured_peak_position=10, expected_coupling=1),
            dict(particle_diameter_nm=200, measured_peak_position=100, expected_coupling=2),
        ],
        mie_model="Solid Sphere", peak_payload=payload,
    )
    assert len(peaks.data) == 1
    assert peaks.data[0].error_y.array is None
