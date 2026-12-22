"""Fixed real-FCS regression cases for peak detection, calibration, and application."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import hashlib
import json
import logging
import numpy as np
import pytest
from pathlib import Path
from RosettaX.pages.p03_scattering.sections.s05_calibration.services import (
    run_scattering_calibration,
)
from RosettaX.utils.reader import FCSFile
from RosettaX.workflow.apply_calibration.scattering import (
    ScatteringTargetModelParameters,
    SolidSphereTargetModel,
)
from RosettaX.workflow.apply_calibration.scattering.mie_relation_builder import (
    build_target_mie_relation,
)
from RosettaX.workflow.peak.scripts.rosetta_mix import (
    FluorescenceGuidedScatterPeakProcess,
)
from RosettaX.workflow.scattering import ScatteringCalibration
from RosettaX.workflow.scattering.application import apply_scattering_calibration
from RosettaX.workflow.scattering.backend import BackEnd

REPOSITORY = Path(__file__).resolve().parents[1]
CASE_DIRECTORY = Path(__file__).with_name("fixtures") / "scattering"
CASE_PATHS = sorted(CASE_DIRECTORY.glob("*.json"))
if not CASE_PATHS:
    raise pytest.UsageError(f"No real-FCS scattering cases found in {CASE_DIRECTORY}")


@pytest.fixture(scope="module", params=CASE_PATHS, ids=lambda path: path.stem)
def scattering_case(request):
    """Validate a fixed FCS input and detect its configured scattering peaks."""
    case = json.loads(request.param.read_text())
    fcs_path = REPOSITORY / case["fcs_file"]
    assert hashlib.sha256(fcs_path.read_bytes()).hexdigest() == case["sha256"], (
        f"{fcs_path.name} changed; review the input and recorded baseline together."
    )
    with FCSFile(fcs_path) as fcs:
        assert fcs.text["Keywords"]["$TOT"] == case["expected_event_count"]
        assert set(case["detector_channels"].values()) <= set(fcs.get_column_names())
        # Keep real event values for verifying application after the file is closed.
        measured_values = fcs.column_copy(
            case["detector_channels"]["scattering"],
            dtype=float,
            n=case["peak_detection"]["max_events_for_analysis"],
        )
    backend = BackEnd()
    backend.fcs_file_path = str(fcs_path)
    detection = FluorescenceGuidedScatterPeakProcess().run_automatic_action(
        backend=backend,
        detector_channels=case["detector_channels"],
        **case["peak_detection"],
    )
    assert detection is not None
    return case, fcs_path, measured_values, detection


def test_real_fcs_scattering_peaks_match_recorded_positions(scattering_case):
    """Check usable peak count, ordering, and positions against the raw baseline."""
    case, _, _, detection = scattering_case
    expected = case["expected"]
    actual_peaks = np.asarray(detection.new_peak_positions, dtype=float)
    assert actual_peaks.shape == np.asarray(expected["raw_peak_positions"]).shape, (
        f"Unexpected number of calibration peaks: {actual_peaks.tolist()}\n{detection.status}"
    )
    assert np.all(np.isfinite(actual_peaks))
    assert np.all(np.diff(actual_peaks) > 0)
    np.testing.assert_allclose(
        actual_peaks,
        expected["raw_peak_positions"],
        rtol=expected["raw_peak_relative_tolerance"],
        atol=0,
        err_msg=f"Raw scattering peaks changed. Detection diagnostic:\n{detection.status}",
    )


@pytest.fixture(scope="module")
def calibrated_case(scattering_case):
    """Fit the trial reference assignments and reload the serialized calibration."""
    case, fcs_path, measured_values, detection = scattering_case
    # These are explicit trial assignments, never the algorithm's placeholder sizes.
    reference_rows = [
        {"particle_diameter_nm": diameter, "measured_peak_position": peak}
        for diameter, peak in zip(
            case["trial_standard_diameters_nm"],
            detection.new_peak_positions,
            strict=True,
        )
    ]
    result = run_scattering_calibration(
        uploaded_fcs_path=str(fcs_path),
        detector_column=case["detector_channels"]["scattering"],
        bead_table_data=reference_rows,
        logger=logging.getLogger(__name__),
        **case["calibration"],
    )
    assert result.calibration_store is not None, result.apply_status
    # Exercise the saved calibration boundary, rather than retaining a live fit.
    calibration = ScatteringCalibration.from_dict(
        json.loads(json.dumps(result.calibration_store))
    )
    return case, measured_values, detection, calibration


def test_real_fcs_scattering_calibration_matches_recorded_response(calibrated_case):
    """Check the saved response channel, fit quality, intercept, and slope."""
    case, _, _, calibration = calibrated_case
    expected = case["expected"]
    assert calibration.source_channel == case["detector_channels"]["scattering"]
    response = calibration.instrument_response
    assert response.r_squared == pytest.approx(expected["fit_r_squared"], abs=0.001)
    assert response.intercept == 0.0
    np.testing.assert_allclose(
        response.slope,
        expected["instrument_response_slope"],
        rtol=expected["instrument_response_relative_tolerance"],
        atol=0,
        err_msg="The trial configuration's scattering response changed.",
    )


def test_real_fcs_calibrated_peak_positions_match_recorded_baseline(calibrated_case):
    """Check calibrated peak outputs and histogram modes of real FCS events."""
    case, measured_values, detection, calibration = calibrated_case
    expected = case["expected"]
    relation = calibration.calibration_standard_mie_relation
    assert relation.is_monotonic, (
        "The trial diameter range no longer supports inversion."
    )
    peaks = np.asarray(detection.new_peak_positions)
    # With the trial assignments the fitted peaks straddle the standard grid.
    bounded = apply_scattering_calibration(
        calibration=calibration, measured_values=peaks, target_mie_relation=relation,
    )
    assert bounded.estimated_coupling[0] < min(relation.theoretical_coupling)
    assert bounded.estimated_coupling[1] > max(relation.theoretical_coupling)
    assert np.isnan(bounded.mie_equivalent_diameter_nm).all()
    assert any("outside the valid target" in warning for warning in bounded.warnings)

    target = build_target_mie_relation(
        calibration_payload=calibration.to_dict(),
        target_model_parameters=ScatteringTargetModelParameters(
            target_model=SolidSphereTargetModel(
                medium_refractive_index=case["calibration"]["medium_refractive_index"],
                particle_refractive_index=case["calibration"]["particle_refractive_index"],
                **case["target_grid"],
            ),
        ),
    )
    assert target.is_monotonic
    applied_peaks = apply_scattering_calibration(
        calibration=calibration,
        measured_values=peaks,
        target_mie_relation=target,
    )
    assert not applied_peaks.warnings, applied_peaks.warnings
    np.testing.assert_allclose(
        applied_peaks.estimated_coupling,
        expected["coupling_peak_positions"],
        rtol=expected["coupling_peak_relative_tolerance"],
        atol=0,
        err_msg="Calibrated coupling peak positions changed.",
    )
    np.testing.assert_allclose(
        applied_peaks.mie_equivalent_diameter_nm,
        expected["equivalent_diameter_peak_positions_nm"],
        rtol=0,
        atol=expected["equivalent_diameter_absolute_tolerance_nm"],
        err_msg="Trial Mie-equivalent diameter peak positions changed.",
    )
    # Apply the saved response to the FCS events, not only its calibration anchors.
    event_coupling = calibration.measured_to_coupling(measured_values)
    assert event_coupling.shape == measured_values.shape
    assert np.all(np.isfinite(event_coupling))
    # Histogram modes provide a second estimator on actual calibrated events.
    for histogram in expected["calibrated_event_histograms"]:
        lower, upper = histogram["coupling_range"]
        counts, bin_edges = np.histogram(
            event_coupling, bins=histogram["bin_count"], range=(lower, upper)
        )
        assert int(np.sum(counts)) >= histogram["minimum_population"]
        peak_bin = int(np.argmax(counts))
        measured_peak = (bin_edges[peak_bin] + bin_edges[peak_bin + 1]) / 2
        np.testing.assert_allclose(
            measured_peak,
            histogram["peak_position"],
            rtol=0,
            atol=(upper - lower) / histogram["bin_count"],
            err_msg="The calibrated FCS event histogram mode changed by more than one bin.",
        )
