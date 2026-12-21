"""Analytical reference cases for fit intervals and event coverage."""

if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest
from RosettaX.pages.p02_fluorescence.sections.s04_calibration.services import (
    build_calibration_figure,
)
from RosettaX.pages.p03_scattering.sections.s05_calibration.services import (
    build_instrument_response_figure,
)
from RosettaX.workflow.apply_calibration import quality, services
from RosettaX.workflow.apply_calibration.report import (
    build_apply_report_payload,
    build_apply_report_pdf_bytes,
)
from RosettaX.workflow.apply_calibration.report_charts import _fit_bars
from RosettaX.workflow.cross_calibration.services import build_result_figure
from RosettaX.workflow.peak.core.graph_overlays import _add_peak_ranges
from RosettaX.workflow.plotting.uncertainty import (
    add_signal_intervals,
    adjust_fit_bars_for_axis,
)
from RosettaX.workflow.scattering.calibration_builder import _fit_reference_table
from RosettaX.workflow.scattering.fitting import fit_linear_instrument_response
from RosettaX.workflow.scattering.mie_relation import MieRelation


@pytest.fixture
def fluorescence():
    """Return log10 standards with residuals (0.01, -0.02, 0.01)."""
    return {
        "source_channel": "FITC",
        "calibration_type": "fluorescence",
        "fit_model": "log10(y)=slope*log10(x)+intercept",
        "parameters": {"slope": 1, "intercept": 1},
        "reference_points": [
            {"measured_value": 10**index, "reference_value": 10 ** (index + 1 + error)}
            for index, error in enumerate([0.01, -0.02, 0.01])
        ],
    }


@pytest.fixture
def scattering():
    """Return a free linear fit with the same residuals in coupling units."""
    return {
        "instrument_response": {"slope": 2, "intercept": 1, "force_zero_intercept": False},
        "reference_table": [
            {"measured_peak_position": signal, "expected_coupling": target}
            for signal, target in [(1, 3.01), (2, 4.98), (3, 7.01)]
        ],
    }


def test_log_response(fluorescence):
    """Check geometric limits using the exact one-degree Cauchy quantile."""
    center, lower, upper = quality.response_interval(payload=fluorescence, signals=np.array([0, 1, 10, 101]))
    half_width = np.tan(0.475 * np.pi) * np.sqrt(0.0006 * np.array([5 / 6, 1 / 3]))
    np.testing.assert_allclose(center, [np.nan, 10, 100, np.nan])
    np.testing.assert_allclose(lower[1:3], 10 ** ([1, 2] - half_width), rtol=1e-9)
    np.testing.assert_allclose(upper[1:3], 10 ** ([1, 2] + half_width), rtol=1e-9)


def test_fixed_intercept():
    """Check one fitted coefficient, two residual degrees and uncentered leverage."""
    payload = {
        "instrument_response": {"slope": 2, "intercept": 0, "force_zero_intercept": True},
        "reference_table": [
            {"measured_peak_position": signal, "expected_coupling": target}
            for signal, target in [(1, 2.2), (2, 3.9), (3, 6)]
        ],
    }
    interval = quality.response_interval(payload=payload, signals=np.array([2]))
    half_width = 4.30265272975 * np.sqrt(0.025 * 4 / 14)
    np.testing.assert_allclose(interval, [[4], [4 - half_width], [4 + half_width]], rtol=1e-9)


@pytest.mark.parametrize("coupling", [[3, 5, 7], [7, 5, 3]])
def test_diameter_interval(scattering, coupling):
    """Reject partial extrapolation and preserve endpoint order on both slopes."""
    target = MieRelation(
        diameter_nm=[100, 200, 300], theoretical_coupling=coupling, parameters={},
        mie_model="test", is_monotonic=True, relation_role="target",
    )
    center, lower, upper = quality.diameter_interval(
        payload=scattering, signals=np.array([1, 2]), target=target,
    )
    width = 50 * np.tan(0.475 * np.pi) * np.sqrt(0.0002)
    assert np.isnan([center[0], lower[0], upper[0]]).all()
    np.testing.assert_allclose([center[1], lower[1], upper[1]], [200, 200 - width, 200 + width], rtol=1e-9)
    target.parameters["monotonic_approximation_enabled"] = True
    with pytest.raises(ValueError, match="strictly monotonic"):
        quality.diameter_interval(payload=scattering, signals=np.array([2]), target=target)


def test_insufficient_evidence(scattering):
    """Withhold limits when saved coefficients or residual degrees disagree."""
    scattering["instrument_response"]["slope"] = 3
    with pytest.raises(ValueError, match="reproduce"):
        quality.response_interval(payload=scattering, signals=np.array([2]))
    scattering["reference_table"].pop()
    assert "degrees of freedom" in quality.fit_summary(payload=scattering)[0][1]
    assert quality.coverage_counts(signals=np.array([1]), measured=np.array([]))["within"] is None


def test_report_coverage(monkeypatch, fluorescence):
    """Follow original signals through export and PDF generation."""
    def export(*, uploaded_fcs_path, input_export_columns, dataframe_transformer):
        """Apply the real transform while avoiding disk I/O."""
        dataframe_transformer(pd.DataFrame({"FITC": [-1, 1, 10, 100, 101, np.nan]}))
        return b"data"

    monkeypatch.setattr(services.io, "build_exported_fcs_bytes", export)
    request = services.ApplyCalibrationRequest(
        uploaded_fcs_paths=["/tmp/sample.fcs"], export_columns=[],
        calibrations=[services.CalibrationApplication(
            selected_calibration="test.json", calibration_payload=fluorescence,
        )],
    )
    result = services.apply_calibration_to_fcs_files(request=request)
    report = build_apply_report_payload(request=request, result=result)
    counts, = report["result"]["coverage"]
    assert counts == dict(file="sample.fcs", source="FITC", output=result.output_channels[0],
                          total=6, within=3, below=1, above=1, nonfinite=1)
    assert "calibration peaks (1 to 100 a.u.)" in result.status
    assert "Below lowest peak 1 (16.667%)" in result.status
    assert "within range 3 (50.000%)" in result.status
    assert "above highest peak 1 (16.667%)" in result.status
    assert "Missing or infinite signals 1" in result.status
    assert "not a detection limit" in result.status
    assert "Student t" in quality.fit_summary(payload=fluorescence)[0][1]
    assert build_apply_report_pdf_bytes(report_payload=report).startswith(b"%PDF")


def test_saved_precision_and_unassigned_rows(scattering):
    """Keep display rounding separate and exclude unassigned detector peaks."""
    rows = [{"measured_peak_position": 1, "expected_coupling": "1.23457"}]
    saved = _fit_reference_table(rows=rows, row_indices=[0], coupling=np.array([1.23456789012345]))
    assert float(saved[0]["expected_coupling"]) == 1.23456789012345
    assert rows[0]["expected_coupling"] == "1.23457"
    scattering["reference_table"].append({"measured_peak_position": 4, "expected_coupling": ""})
    center, _, _ = quality.response_interval(payload=scattering, signals=np.array([2, 4]))
    np.testing.assert_allclose(center, [5, np.nan])


def test_nonmonotonic_target(scattering):
    """Reject multiple possible diameters even when a grid claims monotonicity."""
    target = MieRelation(
        diameter_nm=[100, 200, 300], theoretical_coupling=[3, 7, 4], parameters={},
        mie_model="test", is_monotonic=True, relation_role="target",
    )
    with pytest.raises(ValueError, match="strictly monotonic"):
        quality.diameter_interval(payload=scattering, signals=np.array([2]), target=target)


def test_fluorescence_error_bars_match_pdf_and_fit(fluorescence):
    """The log-space plot and the exported log axes use the same fitted limits."""
    signals, targets = quality.reference_pairs(payload=fluorescence)
    figure = build_calibration_figure(x_log10=np.log10(signals), y_log10=np.log10(targets), slope=1, intercept=1)
    bars = figure.data[-1]
    expected = np.tan(0.475 * np.pi) * np.sqrt(0.0006 * np.array([5 / 6, 1 / 3, 5 / 6]))
    np.testing.assert_allclose(bars.y, [1, 2, 3])
    np.testing.assert_allclose(bars.error_y.array, expected, rtol=1e-9)
    np.testing.assert_allclose(bars.error_y.arrayminus, expected, rtol=1e-9)
    pdf = _fit_bars(chart_spec=dict(fit_payload=fluorescence, x_values=signals.tolist(), log_x=True, log_y=True))
    np.testing.assert_allclose(np.asarray(pdf)[:, 1:], bars.customdata)
    assert figure.data[0].error_y.array is None


def test_transfer_bars_are_asymmetric(fluorescence):
    """Back-transform each endpoint independently before drawing on raw axes."""
    signals, targets = quality.reference_pairs(payload=fluorescence)
    figure = build_result_figure(result=dict(
        points=[dict(x_value=x, y_value=y, bead_index=i) for i, (x, y) in enumerate(zip(signals, targets))],
        slope=1, intercept=1,
    ))
    trace = figure.data[-1]
    fitted, low, high = quality.response_interval(payload=fluorescence, signals=signals)
    np.testing.assert_allclose(trace.error_y.array, high - fitted)
    np.testing.assert_allclose(trace.error_y.arrayminus, fitted - low)


def test_scattering_interval_handles_log_axis_and_exact_fits():
    """Nonpositive limits disappear on log axes and return on linear axes."""
    settings = dict(
        expected_coupling_values=np.array([1., 2.]), particle_diameters_nm=np.array([100., 200.]),
        slope=0.5, intercept=0, force_zero_intercept=True,
    )
    figure = build_instrument_response_figure(measured_peak_positions=np.array([2.4, 3.8]), **settings)
    assert len(figure.data) == 2
    # Exercise the interval utility independently of the fixed-signal chart.
    add_signal_intervals(figure=figure, coupling=settings["expected_coupling_values"],
                         signals=np.array([2.4, 3.8]), slope=.5, intercept=0., constrained=True)
    band, trace = figure.data[-2:]
    np.testing.assert_allclose(figure.data[1].x[[0, -1]], [2, 4])
    assert trace.error_y.array is None
    assert trace.error_x.array[0] == pytest.approx(np.tan(0.475 * np.pi) * 0.2)
    assert band.fill == "toself"
    figure.update_xaxes(type="log")
    adjust_fit_bars_for_axis(figure=figure)
    assert list(trace.x) == [None, None]
    assert not len(band.x)
    figure.update_xaxes(type="linear")
    adjust_fit_bars_for_axis(figure=figure)
    np.testing.assert_allclose(trace.x, [2, 4])
    assert min(band.x) < 0
    exact = build_instrument_response_figure(measured_peak_positions=np.array([2., 4.]), **settings)
    assert len(exact.data) == 2


@pytest.mark.parametrize("constrained", [False, True])
def test_signal_fit_and_inverse_limits(constrained):
    """Check orthogonal signal residuals, PDF units and both inverted endpoints."""
    coupling = np.array([1., 2., 3.])
    offset = 0 if constrained else 1
    signals = 2 * coupling + offset + np.array([0.01, -0.02, 0.01])
    response = fit_linear_instrument_response(
        measured_peak_values=signals, theoretical_coupling_values=coupling,
        measured_channel="SSC", force_zero_intercept=constrained,
    )
    assert response.slope == pytest.approx(0.5)
    assert response.intercept == pytest.approx(-offset / 2)
    assert response.r_squared == pytest.approx(1 - 0.0006 / 8.0006)
    payload = dict(
        instrument_response=response.from_dict(response.to_dict()).to_dict(),
        reference_table=[dict(measured_peak_position=x, expected_coupling=y) for x, y in zip(signals, coupling)],
    )
    bars = _fit_bars(chart_spec=dict(fit_payload=payload, x_values=signals, y_values=coupling))
    assert bars[1][0] == 2
    assert (bars[1][1] + bars[1][2]) / 2 == pytest.approx(4 + offset)
    estimate, lower, upper = quality.response_interval(payload=payload, signals=np.array([4. + offset]))
    assert estimate[0] == pytest.approx(2)
    for endpoint in (lower, upper):
        leverage = endpoint**2 / 14 if constrained else 1 / 3 + (endpoint - 2)**2 / 2
        critical = 4.30265272975 if constrained else np.tan(0.475 * np.pi)
        width = critical * np.sqrt(leverage * 0.0006 / (2 if constrained else 1))
        np.testing.assert_allclose(abs(4 - 2 * endpoint), width, rtol=1e-8)


def test_unbounded_inverse_signal_interval():
    """Avoid reporting finite coupling bounds when the gain interval includes zero."""
    payload = dict(
        instrument_response=dict(
            slope=0.5, intercept=0, force_zero_intercept=True, fit_direction="signal_from_coupling",
        ),
        reference_table=[
            dict(measured_peak_position=2.4, expected_coupling=1),
            dict(measured_peak_position=3.8, expected_coupling=2),
        ],
    )
    with pytest.raises(ValueError, match="unbounded"):
        quality.response_interval(payload=payload, signals=np.array([3.]))


def test_peak_ranges_use_only_visible_supported_centers():
    """Draw asymmetric repeat ranges on scatter and skip incomplete evidence."""
    figure = go.Figure()
    _add_peak_ranges(
        figure=figure,
        points=[dict(kind="marker", x=10, y=900), dict(kind="non_fluorescent", x=40, y=50),
                dict(kind="non_fluorescent", x=90, y=40)],
        payload=dict(
            marker_scatter_diagnostics=[dict(validated=True, selected_peak=dict(mean=10, bootstrap_positions=[9, 10, 12]))],
            scatter_bootstrap_positions=[dict(position=40, replicates=[42, 41, 43]),
                                         dict(position=90, replicates=[92, 94]),
                                         dict(position=130, replicates=[120, 122, 129])],
        ),
    )
    trace, = figure.data
    assert list(trace.x) == [10, 40]
    assert list(trace.error_x.array) == [2, 3]
    assert list(trace.error_x.arrayminus) == [1, 0]
