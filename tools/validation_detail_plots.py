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
from RosettaX.application.recording_validation import (  # noqa: E402
    resolve_optical_settings,
)
from RosettaX.pages.p03_scattering.sections.s05_calibration.main import (  # noqa: E402
    Calibration,
)
from RosettaX.pages.p03_scattering.sections.s05_calibration.services import (  # noqa: E402
    run_scattering_calibration,
)
from RosettaX.utils.reader import FCSFile  # noqa: E402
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
from RosettaX.workflow.validation_recordings import (  # noqa: E402
    SAMPLE_DIRECTORY,
    validation_case_slug,
)

DESTINATION = ROOT / "RosettaX/assets/validation"


def event_plot(*, path: Path, scatter: str, fluorescence: str) -> go.Figure:
    """Show paired positive signals (a.u.) sampled from the first 100,000 acquired events."""
    with FCSFile(path) as reader:
        x = reader.column_copy(scatter, n=100_000)
        y = reader.column_copy(fluorescence, n=100_000)
    valid = np.flatnonzero(np.isfinite(x) & np.isfinite(y) & (x > 0) & (y > 0))
    indices = valid[np.linspace(0, valid.size - 1, min(1200, valid.size), dtype=int)]
    figure = go.Figure(
        go.Scattergl(
            x=x[indices].astype("float32"),
            y=y[indices].astype("float32"),
            mode="markers",
            marker={"size": 4, "opacity": 0.4, "color": "#176778"},
            name="FCS events",
        )
    )
    figure.update_layout(
        title=f"Event scatter · {len(indices):,} of {len(valid):,} positive paired events",
        xaxis={"title": f"{scatter} (a.u.)", "type": "log"},
        yaxis={"title": f"{fluorescence} (a.u.)", "type": "log"},
    )
    return figure


def fluorescence_fit(*, row: dict, reference: dict) -> go.Figure:
    """Reconstruct the reported MESF fit using the published peak positions and workbook exclusions."""
    peaks = np.array([float(value) for value in row["Peak positions (a.u.)"].split(",")])
    mesf = np.asarray(reference["mesf"][: reference.get("visible_peak_count")])
    start = int(reference.get("exclude_first_from_fit", False))
    peaks, mesf = peaks[start:], mesf[start:]
    if len(peaks) != len(mesf) or len(peaks) != int(row["Peaks fitted"]):
        raise ValueError(f"Fit point count differs for {row['Recording']}, {row['Detector']}")
    x, y = np.log10(peaks), np.log10(mesf)
    slope, intercept = np.polyfit(x, y, 1)
    if not np.isclose(np.corrcoef(x, y)[0, 1] ** 2, float(row["Fitted R²"]), atol=0.0001):
        raise ValueError("Reconstructed fluorescence fit differs from the published R²")
    limits = np.array([x.min(), x.max()])
    figure = go.Figure(go.Scatter(x=peaks, y=mesf, mode="markers", name="Assigned peaks"))
    figure.add_scatter(x=10**limits, y=10 ** (slope * limits + intercept), mode="lines", name="RosettaX fit")
    workbook_signal = reference["slope"] * y + reference["intercept"]
    limits = np.array([workbook_signal.min(), workbook_signal.max()])
    expected = y.mean() + reference["r_squared"] / reference["slope"] * (limits - workbook_signal.mean())
    figure.add_scatter(x=10**limits, y=10**expected, mode="lines", line={"dash": "dash"}, name="Workbook fit")
    figure.update_layout(
        title=f"Fluorescence calibration · R² {row['Fitted R²']}",
        xaxis={"title": f"{row['Detector']} (a.u.)", "type": "log"},
        yaxis={"title": "Assigned brightness (MESF)", "type": "log"},
    )
    return figure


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


def generate() -> None:
    """Build event and available fit graphs once for offline use by the Dash app."""
    references = json.loads((ROOT / "integration_tests/fixtures/fluorescence/mesf.json").read_text())
    profile = json.loads((ROOT / "RosettaX/assets/profiles/default_profile.json").read_text())
    for workflow in ("fluorescence", "scattering"):
        seen = set()
        with (DESTINATION / f"{workflow}.csv").open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        for row in rows:
            filename = row["Recording"]
            fit = None
            if workflow == "fluorescence":
                path = SAMPLE_DIRECTORY / "fluorescence" / filename
                reference = references[filename]
                scatter, fluorescence = reference["scatter"], row["Detector"]
                events = event_plot(path=path, scatter=scatter, fluorescence=fluorescence)
                if row["Fitted R²"] != "—":
                    fit = fluorescence_fit(row=row, reference=reference["channels"][fluorescence])
            else:
                path = SAMPLE_DIRECTORY / "cross_device" / filename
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
            for figure in figures:
                if workflow == "fluorescence":
                    figure.layout.template = None
            output = DESTINATION / f"{workflow}-{slug}.json"
            output.write_text("[" + ",".join(figure.to_json() for figure in figures) + "]\n")


if __name__ == "__main__":
    generate()
