"""Generate packaged per-recording plots from the source FCS files and validation reports."""

import csv
import json
import numpy as np
import plotly.graph_objects as go
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from RosettaX.pages.p03_scattering.sections.s05_calibration.main import (  # noqa: E402
    Calibration,
)
from RosettaX.pages.p03_scattering.sections.s05_calibration.services import (  # noqa: E402
    run_scattering_calibration,
)
from RosettaX.pages.p02_fluorescence.sections.s04_calibration.callbacks import _finalize_figure_size
from RosettaX.pages.p02_fluorescence.sections.s04_calibration.services import build_calibration_figure, fit_log10_calibration
from RosettaX.workflow.peak.adapters.fluorescence import BackEnd
from RosettaX.workflow.peak.scripts.automatic_1d_peaks import Automatic1DPeaksProcess
from RosettaX.workflow.peak.callbacks.graph import (  # noqa: E402
    add_grouped_payload_traces,
    apply_peak_graph_layout,
)
from RosettaX.workflow.peak.core.graphing import (  # noqa: E402
    add_peak_workflow_post_layout_overlays,
    build_peak_workflow_graph_figure,
)
from RosettaX.workflow.peak.scripts.rosetta_mix_mixture import (  # noqa: E402
    MixtureRosettaScatterPeakProcess,
)
from RosettaX.application.recording_validation import (  # noqa: E402
    resolve_optical_settings,
)
from RosettaX.workflow.validation_recordings import (  # noqa: E402
    SAMPLE_DIRECTORY,
    validation_case_slug,
)

DESTINATION = ROOT / "RosettaX/assets/validation"


def fluorescence_plots(*, path: Path, row: dict, reference: dict, profile: dict) -> tuple[go.Figure, go.Figure | None]:
    """Render the detector histogram and any reported MESF fit using the app workflows."""
    detector = row["Detector"]
    backend = BackEnd(fcs_file_path=str(path))
    process = Automatic1DPeaksProcess()
    mesf = np.asarray(reference["mesf"][: reference.get("visible_peak_count")])
    result = process.run_automatic_action(
        backend=backend, detector_channels={"primary": detector}, peak_count=len(mesf),
        max_events_for_analysis=100_000,
    )
    peaks = np.asarray(result.new_peak_positions if result else [], dtype=float)
    reported = np.fromstring(row["Peak positions (a.u.)"], sep=",")
    if peaks.shape != reported.shape or not np.allclose(peaks, reported, rtol=5e-5, atol=0):
        raise ValueError(f"Automatic 1D peaks differ from the report for {path.name}, {detector}")
    settings = profile["calibration"]
    scales = [f"{axis}_log" for axis in ("x", "y") if settings[f"histogram_{axis}scale"] == "log"]
    histogram = build_peak_workflow_graph_figure(
        backend=backend, uploaded_fcs_path=str(path), process_name=process.process_name,
        detector_dropdown_ids=[{"process": process.process_name, "channel": "primary"}],
        detector_dropdown_values=[detector], process_setting_ids=[], process_setting_values=[],
        graph_toggle_value=True, data_filter_value=["enabled"], xscale_selection=scales,
        yscale_selection=scales, nbins=settings["n_bins_for_plots"],
        peak_lines_payload=result.peak_lines_payload if result else None,
        max_events_for_plots=100_000, runtime_config_data=profile,
    )
    histogram = apply_peak_graph_layout(figure=histogram)
    if row["Fitted R²"] == "—":
        return histogram, None
    start = int(reference.get("exclude_first_from_fit", False))
    peaks, mesf = peaks[start:], mesf[start:]
    if len(peaks) != len(mesf) or len(peaks) != int(row["Peaks fitted"]):
        raise ValueError(f"Fit point count differs for {path.name}, {detector}")
    fit = fit_log10_calibration(intensity_au=peaks, intensity_calibrated_units=mesf)
    if not np.isclose(fit.r_squared, float(row["Fitted R²"]), atol=0.0001):
        raise ValueError(f"Fluorescence fit differs from the report for {path.name}, {detector}")
    y = fit.intensity_calibrated_units_log10
    figure = build_calibration_figure(
        x_log10=fit.intensity_au_log10, y_log10=y, slope=fit.slope, intercept=fit.intercept,
    )
    return histogram, _finalize_figure_size(figure=figure, runtime_config_data=profile)


def rosetta_plot(
    *, path: Path, scatter: str, fluorescence: str, profile: dict
) -> tuple[go.Figure, list[dict]]:
    """Build the app's density scatter, gates and guides from the validation detection result."""
    process = MixtureRosettaScatterPeakProcess()
    backend = SimpleNamespace(fcs_file_path=str(path))
    channels = {"scattering": scatter, "green_fluorescence": fluorescence}
    result = process.run_automatic_action(
        backend=backend,
        detector_channels=channels,
        peak_count=10,
        max_events_for_analysis=100_000,
        process_settings={},
    )
    if result is None:
        raise ValueError(f"No Rosetta result for {path.name}")
    payload = result.peak_lines_payload
    bins = profile["calibration"]["n_bins_for_plots"]
    scales = ["x_log", "y_log", "colormap_log"]
    figure = build_peak_workflow_graph_figure(
        backend=backend,
        uploaded_fcs_path=str(path),
        process_name=process.process_name,
        detector_dropdown_ids=[{"process": process.process_name, "channel": role} for role in channels],
        detector_dropdown_values=list(channels.values()),
        process_setting_ids=[],
        process_setting_values=[],
        graph_toggle_value=True,
        data_filter_value=["enabled"],
        xscale_selection=scales,
        yscale_selection=scales,
        nbins=bins,
        peak_lines_payload=payload,
        max_events_for_plots=100_000,
        runtime_config_data=profile,
    )
    figure = add_grouped_payload_traces(
        figure=figure, peak_lines_payload=payload, nbins=bins, x_log_scale=True, y_log_scale=True
    )
    figure = apply_peak_graph_layout(figure=figure)
    figure = add_peak_workflow_post_layout_overlays(
        figure=figure,
        process_name=process.process_name,
        peak_lines_payload=payload,
    )
    # Limit only the packaged event layer after computing density, ranges, and annotations.
    events = next(trace for trace in figure.data if trace.name == "Events")
    indices = np.linspace(0, len(events.x) - 1, min(5000, len(events.x)), dtype=int)
    for field in ("x", "y", "customdata"):
        events[field] = np.asarray(events[field])[indices].astype("float32")
    events.marker.color = np.asarray(events.marker.color)[indices].astype("float32")
    return figure, result.table_prefill_rows or []


def generate(*, workflows: tuple[str, ...] = ("fluorescence", "scattering")) -> None:
    """Build event and available fit graphs once for offline use by the Dash app."""
    references = json.loads((ROOT / "integration_tests/fixtures/fluorescence/mesf.json").read_text())
    profile = json.loads((ROOT / "RosettaX/assets/profiles/default_profile.json").read_text())
    for workflow in workflows:
        seen = set()
        with (DESTINATION / f"{workflow}.csv").open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        for row in rows:
            filename = row["Recording"]
            fit = None
            if workflow == "fluorescence":
                path = SAMPLE_DIRECTORY / "fluorescence_calibration" / filename
                events, fit = fluorescence_plots(
                    path=path, row=row, reference=references[filename]["channels"][row["Detector"]], profile=profile
                )
            else:
                path = SAMPLE_DIRECTORY / "scatter_calibration" / filename
                scatter, fluorescence = row["Scatter"], row["Fluorescence"]
                events, peaks = rosetta_plot(
                    path=path, scatter=scatter, fluorescence=fluorescence, profile=profile
                )
                if row["R²"] != "—":
                    calibration = run_scattering_calibration(
                        uploaded_fcs_path=str(path),
                        detector_column=scatter,
                        bead_table_data=[peak for peak in peaks if peak.get("particle_diameter_nm")],
                        simulated_curve_point_count=100,
                        **resolve_optical_settings(path=path, scatter=scatter),
                    )
                    observed = calibration.calibration_store["instrument_response"]["r_squared"]
                    if not np.isclose(observed, float(row["R²"]), atol=0.001):
                        raise ValueError(f"Scattering fit differs from the report for {filename}: {observed}")
                    fit = Calibration.style_calibration_figure(
                        figure=go.Figure(calibration.figure_store), runtime_config_data=profile
                    )
                    fit.update_layout(title=f"Scattering calibration · R² {row['R²']}")
            figures = [events]
            if fit is not None:
                figures.append(fit)
            slug = validation_case_slug(row=row)
            if slug in seen:
                raise ValueError(f"Duplicate validation case {slug}")
            seen.add(slug)
            output = DESTINATION / f"{workflow}-{slug}.json"
            output.write_text("[" + ",".join(figure.to_json() for figure in figures) + "]\n")


if __name__ == "__main__":
    generate()
