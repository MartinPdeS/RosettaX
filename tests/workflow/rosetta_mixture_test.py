"""Numerical recovery and workflow routing for Rosetta mixture detection."""

if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))

import numpy as np
import pytest
from scipy.special import ndtri
from dataclasses import replace
from RosettaX.workflow.peak.scripts import rosetta_mix
from RosettaX.workflow.peak.scripts.base import PeakProcessResult
from RosettaX.workflow.peak.scripts.rosetta_mix_mixture import (
    MixtureRosettaScatterPeakProcess,
)
from RosettaX.workflow.peak.scripts.rosetta_mix_mixture_fitting import (
    centers_in_observed_valleys,
    _verify_window_peak,
    fit_marker_regions,
    find_mixture_scatter_peaks,
)
from RosettaX.workflow.peak.scripts.rosetta_mix_models import RosettaEventData
from types import SimpleNamespace


def fit_populations(*, values, peak_count=8):
    """Fit synthetic intensities with the new acceptance criteria."""
    return find_mixture_scatter_peaks(
        values=values, peak_count=peak_count, minimum_peak_fraction=0.03,
        minimum_events_per_peak=35, fit_r2_threshold=0.99,
        fit_cv_threshold=1.0, saturation_intensity=float("inf"),
    )


def test_separated_populations_recover_centers_and_memberships():
    """Recover unequal lognormal populations and conserve effective membership."""
    generator = np.random.default_rng(81)
    centers = np.array([3.0, 3.6, 4.2])
    values = np.concatenate([
        10**generator.normal(center, 0.09, count)
        for center, count in zip(centers, [2500, 4000, 1800], strict=True)
    ])
    result = fit_populations(values=values)
    assert len(result["validated_peaks"]) == 3
    np.testing.assert_allclose(
        np.log10([peak["mean"] for peak in result["validated_peaks"]]), centers, atol=0.015,
    )
    assert abs(sum(peak["count"] for peak in result["all_peaks"]) - len(values)) <= 2
    assert all(peak["r2"] is None for peak in result["all_peaks"])


def test_single_population_is_not_split_and_result_is_deterministic():
    """A single known lognormal population remains a single stable detection."""
    values = 10**np.random.default_rng(13).normal(4, 0.18, 4000)
    result = fit_populations(values=values)
    assert len(result["validated_peaks"]) == 1
    assert result == fit_populations(values=values)
    peak = result["validated_peaks"][0]
    lower, upper = peak["position_ci95"]
    assert lower < peak["mean"] < upper
    assert np.sqrt(lower * upper) == pytest.approx(peak["mean"])
    expected = ndtri(0.975) * np.std(np.log10(values)) / np.sqrt(len(values))
    assert np.log10(upper / peak["mean"]) == pytest.approx(expected, rel=0.03)


def test_truncation_diagnostics_distinguish_a_regional_fit_window():
    """Trace a cropped population to its fit window when the observed range is wider."""
    observed_log_values = np.random.default_rng(17).normal(4.0, 0.11, 8000)
    in_window = (observed_log_values > 3.92) & (observed_log_values < 4.08)
    values = 10 ** observed_log_values[in_window]
    whole_range = fit_populations(values=values, peak_count=1)
    regional = find_mixture_scatter_peaks(
        values=values, peak_count=1, minimum_peak_fraction=0.03,
        minimum_events_per_peak=35, fit_r2_threshold=0.99,
        fit_cv_threshold=1.0, saturation_intensity=np.inf,
        observed_log_bounds=(float(observed_log_values.min()), float(observed_log_values.max())),
    )

    assert not whole_range["validated_peaks"]
    assert not regional["validated_peaks"]
    assert [peak["mean"] for peak in whole_range["all_peaks"]] == [peak["mean"] for peak in regional["all_peaks"]]
    assert any("observed scatter range" in reason for reason in whole_range["all_peaks"][0]["rejection_reasons"])
    assert any("marker-bounded fit window" in reason for reason in regional["all_peaks"][0]["rejection_reasons"])


def test_resolved_valley_rejects_a_midpoint_but_preserves_population_centers():
    """Use known asymmetric Gaussian densities to distinguish peaks from a blend."""
    centers = np.linspace(3, 5, 401)
    counts = (
        1000 * np.exp(-0.5 * ((centers - 3.7) / 0.14)**2)
        + 700 * np.exp(-0.5 * ((centers - 4.3) / 0.14)**2)
    )
    result = centers_in_observed_valleys(
        fitted_centers=np.array([3.7, 4.0, 4.3, 3.0, 5.0]),
        histogram_centers=centers, smoothed_counts=counts,
        count_variance=counts, observed_modes=np.array([140, 260]),
    )
    assert result.tolist() == [False, True, False, False, False]


def test_shallow_valley_with_counting_noise_does_not_establish_a_blend():
    """Avoid rejecting a center when the dip has insufficient statistical support."""
    result = centers_in_observed_valleys(
        fitted_centers=np.array([4.0]), histogram_centers=np.array([3.7, 4.0, 4.3]),
        smoothed_counts=np.array([100, 90, 100]), count_variance=np.array([100, 90, 100]),
        observed_modes=np.array([0, 2]),
    )
    assert not result.any()


@pytest.mark.parametrize("values", [np.array([]), np.array([0, -1, np.nan, np.inf]), np.ones(100)])
def test_degenerate_data_does_not_create_a_peak(values):
    """Empty, invalid and constant intensities cannot produce calibrating peaks."""
    assert not fit_populations(values=values)["validated_peaks"]


def test_flat_log_background_has_no_validated_populations():
    """Mixture components approximating a flat background do not become peaks."""
    values = 10**np.linspace(2, 6, 8000)
    assert not fit_populations(values=values)["validated_peaks"]


def test_mixture_script_routes_both_scatter_stages_through_new_fitter(monkeypatch):
    """Fit both markers and all three non-fluorescent scatter intervals."""
    generator = np.random.default_rng(20)
    fluorescence = np.concatenate([
        10**generator.normal(center, 0.055, count)
        for center, count in [(2, 7000), (4, 2500), (5.5, 2000)]
    ])
    scattering = np.concatenate([
        10**generator.normal(4, 0.07, 3500),
        10**generator.normal(4.6, 0.07, 3500),
        10**generator.normal(4.2, 0.07, 2500),
        10**generator.normal(6, 0.07, 2000),
    ])
    monkeypatch.setattr(rosetta_mix, "load_rosetta_events", lambda **kwargs: RosettaEventData(
        scattering_values=scattering, fluorescence_values=fluorescence,
        removed_saturated_event_count=0,
    ))
    calls = []

    def track_fit(**kwargs):
        """Record actual numeric fits dispatched by each scatter stage."""
        calls.append(kwargs.get("center_bounds"))
        return find_mixture_scatter_peaks(**kwargs)

    process = MixtureRosettaScatterPeakProcess()
    monkeypatch.setattr(process, "scatter_fit_function", track_fit)
    result = process.run_automatic_action(
        backend=object(), detector_channels={"scattering": "SSC", "green_fluorescence": "Green"},
        peak_count=6, max_events_for_analysis=20000,
        process_settings={"fit_r2_threshold": 0.7},
    )
    assert len(calls) == 5
    assert calls[:2] == [None, None]
    left, middle, right = calls[2:]
    assert left[0] == 0 and left[1] == middle[0]
    assert middle[0] < middle[1] == right[0]
    assert right[1] == np.inf
    assert result is not None
    assert result.warning
    assert [row["particle_diameter_nm"] for row in result.table_prefill_rows] == ["", ""]
    assert not result.peak_lines_payload["rosetta_sizing"]["needs_confirmation"]
    assert result.peak_lines_payload["rosetta_sizing"]["state"] == "unresolved"
    assert result.peak_lines_payload["rosetta_sizing"]["assigned_row_count"] == 0
    assert result.peak_lines_payload["rosetta_sizing"]["rejection_reasons"]
    assert "Found 1 validated scatter peaks between" in result.status
    assert "Expected 3 (147, 203, 296 nm)" in result.status


def test_overlapping_populations_recover_distinct_observed_modes():
    """Resolve two unequal populations whose tails overlap in log intensity."""
    generator = np.random.default_rng(193)
    values = np.concatenate([
        10**generator.normal(4, 0.12, 6000),
        10**generator.normal(4.34, 0.12, 4000),
    ])
    result = fit_populations(values=values)
    assert len(result["validated_peaks"]) == 2
    np.testing.assert_allclose(
        np.log10([peak["mean"] for peak in result["validated_peaks"]]),
        [4, 4.34], atol=0.03,
    )


def test_weak_population_survives_a_large_population_and_background():
    """Recover a 1.8% narrow population without accepting the broad background."""
    generator = np.random.default_rng(721)
    values = 10**np.r_[
        generator.normal(3.5, 0.10, 9000),
        generator.normal(4.5, 0.07, 180),
        generator.uniform(2, 6, 1000),
    ]
    result = fit_populations(values=values)
    accepted = result["validated_peaks"]
    assert len(accepted) == 2
    np.testing.assert_allclose(
        np.log10([peak["mean"] for peak in accepted]), [3.5, 4.5], atol=0.025,
    )
    assert all(peak["bootstrap_drift_sigma"] < 0.35 for peak in accepted)
    assert accepted[1]["count"] > 100
    assert any(not peak["validated"] for peak in result["all_peaks"])


def test_background_does_not_pull_centers_or_veto_separated_populations():
    """Keep two known centers stable with 35% uniformly distributed contamination."""
    generator = np.random.default_rng(721)
    values = 10**np.r_[
        generator.normal(3.5, 0.12, 4500),
        generator.normal(4.5, 0.07, 2000),
        generator.uniform(2, 6, 3500),
    ]
    result = fit_populations(values=values)
    assert len(result["validated_peaks"]) == 2
    np.testing.assert_allclose(
        np.log10([peak["mean"] for peak in result["validated_peaks"]]),
        [3.5, 4.5], atol=0.02,
    )


@pytest.mark.parametrize("seed", [12, 39, 721])
def test_random_background_ripples_are_not_calibrating_peaks(seed):
    """Sensitive prominence detection must still reject random flat backgrounds."""
    values = 10**np.random.default_rng(seed).uniform(2, 6, 10000)
    assert not fit_populations(values=values)["validated_peaks"]


def test_marker_core_and_broad_tails_are_one_observed_population():
    """A second component modeling marker tails must not reject the narrow core."""
    generator = np.random.default_rng(106)
    values = 10**np.r_[
        generator.normal(6, 0.07, 8000),
        generator.normal(5.97, 0.22, 500),
    ]
    result = fit_populations(values=values, peak_count=1)
    assert len(result["validated_peaks"]) == 1
    assert abs(np.log10(result["validated_peaks"][0]["mean"]) - 6) < 0.015
    assert len(result["all_peaks"]) == 2
    rejected = [peak for peak in result["all_peaks"] if not peak["validated"]]
    assert any("same observed mode" in reason for reason in rejected[0]["rejection_reasons"])


@pytest.fixture
def complete_mixture_detection():
    """Provide a complete ordered mixture without assuming any intensity law."""
    positions = [100, 200, 300, 1100, 3000, 9000, 11000, 15000, 20000, 30000]
    scatter = [{"x": x, "y": 50, "kind": "non_fluorescent"} for x in positions]
    markers = [
        {"x": 1000, "y": 1000, "kind": "marker"},
        {"x": 10000, "y": 2000, "kind": "marker"},
    ]
    return PeakProcessResult(
        peak_positions=scatter,
        new_peak_positions=positions,
        peak_lines_payload={
            "points": [*scatter, *markers],
            "labels": [*[f"Scatter {index}" for index in range(len(scatter))], "Dim marker", "Bright marker"],
            "baseline_cutoff": 100,
        },
        status="Detected populations.",
        table_prefill_rows=[{"measured_peak_position": x} for x in positions],
    )


@pytest.mark.parametrize(("off_ceiling_count", "expect_boundary"), [(0, True), (1, True), (60, False)])
def test_bright_marker_at_shared_scatter_ceiling(*, off_ceiling_count, expect_boundary):
    """Recover a bright boundary even when most ceiling events belong to other populations."""
    fluorescence = np.r_[np.linspace(950, 1050, 100), np.linspace(3980, 4020, off_ceiling_count), 7000]
    edge_values = np.r_[np.full(60, 4000), np.full(100, 50)]
    events = RosettaEventData(
        scattering_values=np.linspace(100, 200, fluorescence.size), fluorescence_values=fluorescence,
        scatter_edge_values={"max": 1000}, scatter_edge_fluorescence={"max": edge_values},
        removed_saturated_event_count=edge_values.size,
    )
    analysis = rosetta_mix.RosettaFluorescenceAnalysis(
        analysis={}, baseline_peak=None, marker_peaks=[{"mean": 1000, "std": 50}, {"mean": 4000, "std": 100}],
        baseline_lower_gate=0, baseline_upper_gate=100, saturation_intensity=7000,
    )
    markers = rosetta_mix.find_marker_scatter_points(
        events=events, fluorescence=analysis, recover_clipped_marker=True,
        settings=rosetta_mix.RosettaRunSettings.from_raw_values(
            peak_count=10, max_events_for_analysis=10000, process_settings={},
        ),
    )
    bright = next(item for item in markers.diagnostics if item["marker_role"] == "Bright marker")
    assert bright.get("scatter_boundary") == (1000 if expect_boundary else None)


def test_truncated_leftmost_population_supports_order_only(complete_mixture_detection):
    """Use a truncated low-end population as evidence below two accepted peaks."""
    result = complete_mixture_detection
    payload = result.peak_lines_payload
    payload["points"].pop(0)
    payload["labels"].pop(0)
    payload["lower_range_scatter_positions"] = [100.0]
    result = replace(result, peak_positions=result.peak_positions[1:], table_prefill_rows=result.table_prefill_rows[1:])
    rows, _ = MixtureRosettaScatterPeakProcess().assign_particle_sizes(result=result)
    assert [(row["measured_peak_position"], row["particle_diameter_nm"]) for row in rows[:2]] == [(200, 100), (300, 125)]


def test_complete_mixture_is_assigned_by_region_and_order(complete_mixture_detection):
    """Assign all known sizes without moving a 400 nm label below its anchor."""
    rows, warning = MixtureRosettaScatterPeakProcess().assign_particle_sizes(result=complete_mixture_detection)
    assert "Lowest scatter population" in warning
    assert [row["particle_diameter_nm"] for row in rows] == ["", 100, 125, 147, 203, 296, 400, 600, 799, 994]
    assert rows[6]["measured_peak_position"] > 10000


@pytest.mark.parametrize("middle", [[], [1100], [1100, 9000], [1100, 3000, 5000, 9000]])
def test_incomplete_or_extra_middle_populations_leave_outer_sizes(complete_mixture_detection, middle):
    """An unresolved middle interval leaves the outer assignments available."""
    payload = dict(complete_mixture_detection.peak_lines_payload)
    points = payload["points"]
    labels = payload["labels"]
    retained = [(point, label) for point, label in zip(points, labels, strict=True)
                if point["kind"] == "marker" or not 1000 < point["x"] < 10000]
    payload["points"] = [point for point, _label in retained] + [
        {"x": x, "y": 50, "kind": "non_fluorescent"} for x in middle
    ]
    payload["labels"] = [label for _point, label in retained] + ["Scatter"] * len(middle)
    result = replace(complete_mixture_detection, peak_lines_payload=payload)
    rows, warning = MixtureRosettaScatterPeakProcess().assign_particle_sizes(result=result)
    assert [row["particle_diameter_nm"] for row in rows] == ["", 100, 125, "", "", "", 400, 600, 799, 994]
    assert warning.startswith(f"Partial result: Found {len(middle)} validated scatter peak")
    assert "Expected 3 (147, 203, 296 nm)" in warning


@pytest.mark.parametrize("below_count,above_count", [(0, 0), (1, 0), (0, 1), (2, 1), (3, 4)])
def test_incomplete_outer_regions_stay_unsized(complete_mixture_detection, below_count, above_count):
    """Missing outer populations must not fail an otherwise complete middle group."""
    below = [100, 200, 300][-below_count:] if below_count else []
    above = [11000, 15000, 20000, 30000][:above_count]
    positions = [*below, 1100, 3000, 9000, *above]
    payload = dict(complete_mixture_detection.peak_lines_payload)
    retained = [(point, label) for point, label in zip(payload["points"], payload["labels"], strict=True)
                if point["kind"] == "marker" or point["x"] in positions]
    payload["points"] = [point for point, _label in retained]
    payload["labels"] = [label for _point, label in retained]
    result = replace(
        complete_mixture_detection, peak_lines_payload=payload,
        peak_positions=[point for point in payload["points"] if point["kind"] == "non_fluorescent"],
        table_prefill_rows=[{"measured_peak_position": x} for x in positions],
    )
    rows, warning = MixtureRosettaScatterPeakProcess().assign_particle_sizes(result=result)
    assert bool(warning) == (below_count > 0 or above_count != 4)
    expected_below = {0: [], 1: [""], 2: ["", 125], 3: ["", 100, 125]}[below_count]
    expected_above = [400, 600, 799, 994] if above_count == 4 else [""] * above_count
    assert [row["particle_diameter_nm"] for row in rows] == [
        *expected_below, 147, 203, 296, *expected_above,
    ]


def test_partial_assignment_preserves_outer_rows_and_annotations(monkeypatch, complete_mixture_detection):
    """An unresolved middle interval retains only the outer size annotations."""
    payload = dict(complete_mixture_detection.peak_lines_payload)
    # Remove the middle 203 nm population from otherwise complete detections.
    payload["points"] = [point for point in payload["points"] if point["x"] != 3000]
    payload["labels"] = [label for index, label in enumerate(payload["labels"]) if index != 4]
    detection = replace(complete_mixture_detection, peak_lines_payload=payload)
    monkeypatch.setattr(rosetta_mix.FluorescenceGuidedScatterPeakProcess, "run_automatic_action", lambda *args, **kwargs: detection)
    result = MixtureRosettaScatterPeakProcess().run_automatic_action(
        backend=object(), detector_channels={}, peak_count=10,
        max_events_for_analysis=10000, process_settings={},
    )
    assert result.warning
    assert [row["particle_diameter_nm"] for row in result.table_prefill_rows] == ["", 100, 125, "", "", "", 400, 600, 799, 994]
    annotations = result.peak_lines_payload["scatter_guide_annotations"]
    assert all(entry["kind"] == "marker" or not 1000 < entry["x"] < 10000 for entry in annotations)
    assert result.status.startswith("Partial result: Found 2")
    sizing = result.peak_lines_payload["rosetta_sizing"]
    assert sizing["state"] == "partial"
    assert not sizing["needs_confirmation"]
    assert sizing["rejection_reasons"][0].startswith("Found 2 validated scatter peaks")



def test_complete_assignment_publishes_expected_size_annotations(monkeypatch, complete_mixture_detection):
    """Successful complete detections publish all rows and marker-aware labels."""
    monkeypatch.setattr(rosetta_mix.FluorescenceGuidedScatterPeakProcess, "run_automatic_action", lambda *args, **kwargs: complete_mixture_detection)
    result = MixtureRosettaScatterPeakProcess().run_automatic_action(
        backend=object(), detector_channels={}, peak_count=10,
        max_events_for_analysis=10000, process_settings={},
    )
    assert result.warning
    assert len(result.table_prefill_rows) == 10
    assert result.peak_lines_payload["rosetta_sizing"]["state"] == "partial"
    assert result.table_prefill_rows[0]["particle_diameter_nm"] == ""
    annotations = result.peak_lines_payload["scatter_guide_annotations"]
    assert [entry["label"] for entry in annotations if 1000 < entry["x"] < 10000] == ["147 nm", "203 nm", "296 nm"]
    assert all(entry["x"] > 10000 for entry in annotations if entry["label"] == "400 nm")


def test_successful_assignment_preserves_saturation_exclusion(monkeypatch, complete_mixture_detection):
    """Retain the exclusion reason and positions after successful size assignment."""
    payload = dict(complete_mixture_detection.peak_lines_payload)
    payload.update(
        saturation_guard_threshold=20000.0,
        saturation_guard_excluded_positions=[30000.0],
        saturation_guard_message="Saturation guard excluded 1 table peak.",
    )
    detection = replace(complete_mixture_detection, peak_lines_payload=payload)
    monkeypatch.setattr(
        rosetta_mix.FluorescenceGuidedScatterPeakProcess, "run_automatic_action",
        lambda *args, **kwargs: detection,
    )
    result = MixtureRosettaScatterPeakProcess().run_automatic_action(
        backend=object(), detector_channels={}, peak_count=10,
        max_events_for_analysis=10000, process_settings={},
    )
    assert result.warning
    assert payload["saturation_guard_message"] in result.status
    assert result.peak_lines_payload["saturation_guard_excluded_positions"] == [30000.0]
    assert all(
        entry["kind"] != "excluded"
        for entry in result.peak_lines_payload["scatter_guide_annotations"]
    )


def test_mixture_leaves_incomplete_single_marker_ladder_unsized(*, monkeypatch):
    """Leave sizes blank when a lone marker cannot establish the scatter ladder."""
    coupling = dict(zip(
        (70, 100, 125, 140, 147, 203, 296, 380, 400, 600, 799, 994),
        (1, 2.7, 5, 8, 11, 29, 66, 120, 133, 480, 750, 1300),
        strict=True,
    ))
    generator = np.random.default_rng(482)
    diameters = (100, 147, 296, 600, 380)
    scattering = np.concatenate([
        coupling[size] * 1000 * np.exp(generator.normal(0, 0.07, 2000))
        for size in diameters
    ])
    fluorescence = np.concatenate([
        10**generator.normal(center, 0.08, count)
        for center, count in [(2.0, 8000), (4.0, 2000)]
    ])
    monkeypatch.setattr(rosetta_mix, "load_rosetta_events", lambda **kwargs: RosettaEventData(
        scattering_values=scattering, fluorescence_values=fluorescence,
        removed_saturated_event_count=0,
    ))
    result = MixtureRosettaScatterPeakProcess().run_automatic_action(
        backend=SimpleNamespace(fcs_file_path="synthetic.fcs"),
        detector_channels={"scattering": "SSC", "green_fluorescence": "Green"},
        peak_count=6, max_events_for_analysis=10000,
        process_settings={"saturation_guard_enabled": False},
    )
    assert result is not None and result.warning
    assert not result.peak_lines_payload["rosetta_sizing"]["needs_confirmation"]
    assert result.table_prefill_rows
    assert all(not row["particle_diameter_nm"] for row in result.table_prefill_rows)


def test_complete_scatter_ladder_identifies_single_marker_by_rank():
    """Recover unique diameters when the complete CAL003 scatter ladder is visible."""
    scatter_positions = [100.0 * index for index in range(1, 11)]
    marker_position = 650.0
    scatter_points = [{"x": position, "y": 20.0, "kind": "non_fluorescent"} for position in scatter_positions]
    detection = PeakProcessResult(
        peak_positions=scatter_points,
        new_peak_positions=scatter_positions,
        status="",
        table_prefill_rows=[{"measured_peak_position": position} for position in scatter_positions],
        peak_lines_payload={
            "points": [*scatter_points, {"x": marker_position, "y": 1500.0, "kind": "marker"}],
            # The fluorescence fit cannot label a single gate by brightness alone.
            "labels": ["Scatter"] * 10 + ["Dim marker"],
            "marker_scatter_diagnostics": [
                {"marker_role": "Dim marker", "validated": True, "selected_peak": {"mean": marker_position}},
            ],
        },
    )
    resolved, rows, status = MixtureRosettaScatterPeakProcess().resolve_particle_sizes(result=detection)
    assert [row["particle_diameter_nm"] for row in rows] == [400, 600, 799, 994]
    assert resolved.peak_lines_payload["labels"][-1] == "Bright marker (assumed)"
    assert "dim fluorescent marker was not resolved" in status


@pytest.mark.parametrize("higher_peaks", [0, 2, 3, 4])
def test_dim_marker_ranks_lower_peaks_only(*, higher_peaks):
    """Rank outward below a confirmed dim marker and withhold the lowest peak."""
    scatter_positions = [12.5, 25.0, 50.0, 75.0, *[200.0 + 100.0 * index for index in range(higher_peaks)]]
    scatter_points = [{"x": position, "y": 20.0, "kind": "non_fluorescent"} for position in scatter_positions]
    detection = PeakProcessResult(
        peak_positions=scatter_points,
        new_peak_positions=scatter_positions,
        status="",
        table_prefill_rows=[{"measured_peak_position": position} for position in scatter_positions],
        peak_lines_payload={
            "points": [*scatter_points, {"x": 100.0, "y": 1500.0, "kind": "marker"}],
            "labels": ["Scatter"] * len(scatter_points) + ["Dim marker"],
            "marker_scatter_diagnostics": [
                {
                    "marker_role": "Dim marker", "validated": True,
                    "fluorescence_position": 1500.0, "selected_peak": {"mean": 100.0},
                },
                {"marker_role": "Bright marker", "validated": False, "fluorescence_position": 4000.0, "gated_event_count": 100},
            ],
        },
    )
    _, rows, status = MixtureRosettaScatterPeakProcess().resolve_particle_sizes(result=detection)
    assert [row["particle_diameter_nm"] for row in rows] == ["", 70, 100, 125] + [""] * higher_peaks
    assert "Lowest scatter population" in status


@pytest.mark.parametrize(
    ("usable_marker", "removed_positions"),
    [("Dim marker", {1100}), ("Bright marker", {9000}), ("Dim marker", {30000}), ("Dim marker", {200}),
     ("Bright marker", {100}), ("Bright marker", {15000})],
)
def test_single_marker_does_not_shift_bead_identities(
    *, complete_mixture_detection, usable_marker, removed_positions,
):
    """Keep matching bright-side sizes or leave ambiguous peaks unsized."""
    process = MixtureRosettaScatterPeakProcess()
    reference, reference_rows, _ = process.resolve_particle_sizes(result=complete_mixture_detection)
    reference_by_position = {
        row["measured_peak_position"]: row["particle_diameter_nm"] for row in reference_rows
    }
    assert {entry["method"] for entry in reference.peak_lines_payload["rosetta_size_assignments"]} == {
        "Two measured markers",
    }

    payload = complete_mixture_detection.peak_lines_payload
    points_with_labels = list(zip(payload["points"], payload["labels"], strict=True))
    visible = [
        (point, label)
        for point, label in points_with_labels
        if point["x"] not in removed_positions
        and (point["kind"] != "marker" or label == usable_marker)
    ]
    diagnostics = [
        {
            "marker_role": label,
            "fluorescence_position": point["y"],
            "validated": label == usable_marker,
            "selected_peak": {"mean": point["x"]} if label == usable_marker else None,
            "gated_event_count": 1000,
        }
        for point, label in points_with_labels if point["kind"] == "marker"
    ]
    detection = replace(
        complete_mixture_detection,
        peak_lines_payload=dict(
            payload,
            points=[point for point, label in visible],
            labels=[label for point, label in visible],
            marker_scatter_diagnostics=diagnostics,
        ),
        peak_positions=[
            point for point in complete_mixture_detection.peak_positions
            if point["x"] not in removed_positions
        ],
        table_prefill_rows=[
            row for row in complete_mixture_detection.table_prefill_rows
            if row["measured_peak_position"] not in removed_positions
        ],
    )
    resolved, rows, status = process.resolve_particle_sizes(result=detection)
    assignments = {row["measured_peak_position"]: row["particle_diameter_nm"] for row in rows}
    assigned_sizes = [diameter for diameter in assignments.values() if diameter]
    bright_ladder_complete = usable_marker == "Bright marker" and not removed_positions.intersection(
        {11000, 15000, 20000, 30000},
    )
    dim_ladder_complete = usable_marker == "Dim marker"
    expected_sizes = ([125] if 200 in removed_positions else [100, 125]) if dim_ladder_complete else []
    if bright_ladder_complete:
        expected_sizes = [400, 600, 799, 994]
    assert assigned_sizes == expected_sizes
    assert all(
        diameter == reference_by_position[position]
        for position, diameter in assignments.items() if diameter
    )
    provenance = resolved.peak_lines_payload.get("rosetta_size_assignments", [])
    assert len(provenance) == len(assigned_sizes)
    assert all(entry["marker_diameters_nm"] == ([140.0] if dim_ladder_complete else [380.0]) for entry in provenance)
    if dim_ladder_complete:
        assert "above the 140 nm marker remain unsized" in status
    else:
        assert ("dim fluorescent marker was not resolved" if bright_ladder_complete else "Diameters are blank") in status


@pytest.mark.parametrize(("dim_count", "overlap", "retained"), [(300, 0.0, ["Bright marker"]), (850, 0.0, []), (300, 0.7, [])])
def test_reversed_marker_candidates_preserve_measured_peaks(
    *, complete_mixture_detection, dim_count, overlap, retained,
):
    """Keep visible evidence and only carry a distinctly stronger gate to sizing."""
    payload = dict(complete_mixture_detection.peak_lines_payload)
    points = [dict(point) for point in payload["points"]]
    points[-2]["x"], points[-1]["x"] = points[-1]["x"], points[-2]["x"]
    payload["points"] = points
    payload["marker_scatter_diagnostics"] = [
        {
            "marker_role": role, "fluorescence_position": point["y"], "validated": True,
            "selected_peak": {"mean": point["x"], "count": count},
            "gate_overlap": overlap, "above_baseline_fraction": 1.0, "gated_event_count": 1000,
        }
        for role, point, count in zip(
            ("Dim marker", "Bright marker"), points[-2:], (dim_count, 900), strict=True,
        )
    ]
    detection = replace(complete_mixture_detection, peak_lines_payload=payload)
    reviewed, rows, status = MixtureRosettaScatterPeakProcess().resolve_particle_sizes(result=detection)
    assert reviewed.peak_lines_payload["points"] == points
    assert reviewed.peak_lines_payload["labels"][-2:] == ["Fluorescent marker candidate"] * 2
    assert [item["marker_role"] for item in reviewed.peak_lines_payload["marker_scatter_diagnostics"]
            if item["validated"]] == retained
    assert all(row["particle_diameter_nm"] == "" for row in rows)
    assert "1e+04 a.u. scatter" in status and "1000 a.u." in status
    assert "Compute coupling" in status


def _ordered_population(*, center: float, count: int = 1000) -> np.ndarray:
    """Generate exact quantiles from a lognormal population in detector units."""
    quantiles = (np.arange(count) + 0.5) / count
    return center * np.exp(0.2 * ndtri(quantiles))


@pytest.mark.parametrize("scale", [0.01, 1.0, 1000.0])
def test_window_recovery_is_scale_invariant(scale):
    """Recover a measured mode cropped by the lower marker in the middle region."""
    half = np.concatenate([_ordered_population(center=value) for value in (110, 400, 1500)])
    result = fit_marker_regions(
        values=scale * np.tile(half, 2), lower=100 * scale, upper=4000 * scale, peak_count=10,
        fit=find_mixture_scatter_peaks,
        fit_options=dict(minimum_events_per_peak=35, minimum_peak_fraction=0.03,
                         fit_r2_threshold=0.8, fit_cv_threshold=1.0, saturation_intensity=np.inf),
    )
    recovered = [peak for peak in result["validated_peaks"] if "split_positions" in peak]
    assert len(recovered) == 1
    assert recovered[0]["mean"] == pytest.approx(110 * scale, rel=0.05)
    np.testing.assert_allclose(recovered[0]["split_positions"], 110 * scale, rtol=0.03)


@pytest.mark.parametrize("problem", ["drift", "clipped", "neighbor", "absent", "flat"])
def test_window_recovery_rejects_unsupported_modes(problem):
    """Reject drift, true detector clipping, overlapping peaks and background."""
    half = _ordered_population(center=120)
    values = np.tile(half, 2)
    neighbors = []
    if problem == "drift":
        values = np.r_[half * 0.94, half * 1.06]
    elif problem == "clipped":
        values = values[values > 90]
    elif problem == "neighbor":
        neighbors = [{"mean": 140, "cv": 0.2}]
    elif problem == "absent":
        values = np.r_[half, half * 3]
    else:
        values = np.tile(np.geomspace(30, 480, 2000), 2)
    assert _verify_window_peak(
        peak={"mean": 120, "cv": np.sinh(0.2)}, values=values, start=100, stop=4000,
        neighbors=neighbors, minimum_events=35,
    ) is None


def test_recovered_region_does_not_authorize_calibration(complete_mixture_detection):
    """Expose the possible order and keep the affected region out of the fit."""
    result = complete_mixture_detection
    first_middle = result.table_prefill_rows[3]["measured_peak_position"]
    result.peak_lines_payload["rosetta_debug_diagnostics"] = {
        "scatter_peaks": [{"position": first_middle, "split_positions": [first_middle, first_middle]}],
    }
    process = MixtureRosettaScatterPeakProcess()
    rows, warning = process.assign_particle_sizes(result=result)
    assert [row["particle_diameter_nm"] for row in rows] == ["", 100, 125, "", "", "", 400, 600, 799, 994]
    assert "147, 203, 296 nm" in warning
    assert "Validate bead assignments" in warning


def test_detector_review_keeps_the_complete_measured_table(complete_mixture_detection):
    """Match the original table even when some measured rows lack a size."""
    process = MixtureRosettaScatterPeakProcess()
    result = complete_mixture_detection
    result.peak_lines_payload["scatter_bootstrap_positions"] = [
        {"position": position, "replicates": [position] * 3} for position in result.peak_positions
    ]
    assignment = process._assign_particle_sizes(result=result)
    updated, _ = process._finalize_size_assignment(result=result, assignment=assignment)
    evidence = updated.peak_lines_payload["rosetta_assignment_evidence"]
    assert evidence["rows"] == assignment.rows
    assert evidence["rows"][0]["particle_diameter_nm"] == ""
    assignment.rows[0]["particle_diameter_nm"] = 70
    assert evidence["rows"][0]["particle_diameter_nm"] == ""


@pytest.mark.parametrize("condition", ["distinct", "common", "drifting", "reversed"])
def test_scatter_support_for_dim_marker(condition):
    """Distinguish a dim marker from a shared background or a transient signal."""
    common = _ordered_population(center=200 if condition == "common" else 20, count=6000)
    dim_signal = _ordered_population(center=200)
    bright_signal = _ordered_population(center=100 if condition == "reversed" else 2000)
    fluorescence = np.repeat([10.0, 100.0, 1000.0], [6000, 1000, 1000])
    events = RosettaEventData(
        fluorescence_values=np.tile(fluorescence, 2),
        scattering_values=np.r_[common, dim_signal, bright_signal, common,
                                dim_signal * (4 if condition == "drifting" else 1), bright_signal],
        removed_saturated_event_count=0,
    )
    background = {"mean": 10, "count": 12000, "validated": False}
    dim = {"mean": 100, "std": 10, "count": 2000, "validated": True}
    bright = {"mean": 1000, "std": 100, "count": 2000, "validated": True}
    original = rosetta_mix.RosettaFluorescenceAnalysis(
        analysis={"all_peaks": [background, dim, bright]}, baseline_peak=dim,
        marker_peaks=[bright], baseline_lower_gate=0, baseline_upper_gate=130, saturation_intensity=2000,
    )
    recovered = rosetta_mix._recover_dim_marker(
        events=events, fluorescence=original, fit_function=find_mixture_scatter_peaks,
        settings=rosetta_mix.RosettaRunSettings.from_raw_values(
            peak_count=10, max_events_for_analysis=20000, process_settings={},
        ),
    )
    assert original.baseline_peak is dim
    if condition == "distinct":
        alternative, markers = recovered
        assert alternative.baseline_peak["mean"] == 10
        assert markers.diagnostics[0]["recovered_from_baseline"]
        np.testing.assert_allclose(markers.guide_positions, [200, 2000], rtol=0.02)
    else:
        assert recovered is None
