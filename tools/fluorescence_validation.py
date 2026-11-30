"""Compare real fluorescence calibrations with the supplied MESF workbook."""

import hashlib
import json
import logging
import numpy as np
from pathlib import Path
from RosettaX.pages.p02_fluorescence.sections.s04_calibration.services import (
    run_calibration_workflow,
)
from RosettaX.utils.reader import FCSFile
from RosettaX.workflow.peak.adapters.fluorescence import BackEnd
from RosettaX.workflow.peak.scripts.automatic_1d_peaks import Automatic1DPeaksProcess
from RosettaX.workflow.validation_recordings import SAMPLE_DIRECTORY

REFERENCE_FILE = Path(__file__).resolve().parents[1] / "integration_tests/fixtures/fluorescence/mesf.json"
MAX_LOG_MESF_ERROR = 0.10
MAX_R_SQUARED_DIFFERENCE = 0.02


def validate_channel(*, path: Path, channel: str, scatter: str, reference: dict) -> dict:
    """Detect ordered bead peaks and compare the exported fit with a workbook row.

    Parameters
    ----------
    path : Path
        Reference bead recording.
    channel, scatter : str
        Recorded fluorescence and scattering channel names.
    reference : dict
        Workbook row with assigned MESF levels, visible peaks and log-log fit.

    Returns
    -------
    dict
        Outcome, detected peak positions in a.u., and observed fit metrics.
        A repeated reference brightness leaves the peak assignment unresolved.
    """
    mesf = np.array(reference["mesf"][: reference.get("visible_peak_count")], dtype=float)
    result = Automatic1DPeaksProcess().run_automatic_action(
        backend=BackEnd(fcs_file_path=str(path)),
        detector_channels={"primary": channel},
        peak_count=len(mesf),
        max_events_for_analysis=100_000,
    )
    peaks = np.asarray(result.new_peak_positions if result else [], dtype=float)
    outcome = dict(status="FAIL", fitted_peaks=0, peaks=peaks.tolist(), r_squared=None, error_dex=None, note="")
    if np.any(np.diff(mesf) <= 0):
        return dict(outcome, status="REVIEW", note="Repeated workbook MESF values")
    if len(peaks) != len(mesf):
        return dict(outcome, note=f"Detected {len(peaks)} of {len(mesf)} required peaks")
    if not np.all(np.isfinite(peaks) & (peaks > 0)) or np.any(np.diff(peaks) <= 0):
        return dict(outcome, note="Invalid or unordered peak positions")
    start = int(reference.get("exclude_first_from_fit", False))
    rows = [{"col1": brightness, "col2": signal} for brightness, signal in zip(mesf[start:], peaks[start:])]
    calibration = run_calibration_workflow(
        bead_file_path=str(path),
        table_data=rows,
        detector_column=channel,
        scattering_detector_column=scatter,
        scattering_threshold=None,
        logger=logging.getLogger(__name__),
    )
    payload = calibration.calibration_store
    if not isinstance(payload, dict) or payload["fit_metrics"]["point_count"] != len(rows):
        return dict(outcome, note=calibration.apply_status)
    # OLS slopes in opposite directions multiply to R². Both lines pass
    # through the centroid, whose signal coordinate follows from the workbook line.
    log_mesf = np.log10(mesf[start:])
    expected_signal = reference["slope"] * log_mesf + reference["intercept"]
    expected_slope = reference["r_squared"] / reference["slope"]
    expected_mesf = log_mesf.mean() + expected_slope * (expected_signal - expected_signal.mean())
    parameters = payload["parameters"]
    predicted_mesf = parameters["slope"] * expected_signal + parameters["intercept"]
    error = float(np.max(np.abs(predicted_mesf - expected_mesf)))
    r_squared = payload["fit_metrics"]["r_squared"]
    passed = (
        error <= MAX_LOG_MESF_ERROR and abs(r_squared - reference["r_squared"]) <= MAX_R_SQUARED_DIFFERENCE
    )
    return dict(
        outcome,
        status="PASS" if passed else "FAIL",
        fitted_peaks=payload["fit_metrics"]["point_count"],
        error_dex=error,
        r_squared=r_squared,
        note="" if passed else "Fit outside workbook tolerance",
    )


def check_fluorescence(*, path: Path | None = None, markdown: Path | None = None) -> int:
    """Check registered FCS bytes and report workbook detector comparisons.

    Parameters
    ----------
    path : Path, optional
        Single registered acquisition. By default, check the entire inventory.
    markdown : Path, optional
        Write the printed report to this file.

    Returns
    -------
    int
        Zero when all requested detector comparisons pass, otherwise one.
    """
    references = json.loads(REFERENCE_FILE.read_text())
    directory = SAMPLE_DIRECTORY / "fluorescence"
    if path is None and {file.name for file in directory.glob("*.fcs")} - references.keys():
        raise ValueError("Fluorescence workbook inventory differs from the sample directory.")
    paths = [path] if path else [directory / name for name in references]
    lines = [
        "# Fluorescence calibration validation",
        "",
        "Reference: Test_files_meta_data_MESF.xlsx, Data sheet. Automatic 1D uses up to 100,000 events "
        "and requests at most the workbook's expected number of visible peaks. No scatter gate threshold was supplied. "
        "Peaks are paired in ascending order, with the workbook's stated exclusions. "
        "Repeated MESF values require review.",
        "",
        f"Provisional agreement limits: maximum fitted-line difference {MAX_LOG_MESF_ERROR:.2f} log10(MESF) "
        f"across the reference range and absolute R² difference {MAX_R_SQUARED_DIFFERENCE:.2f}. "
        "Workbook slopes and intercepts describe log10(signal) versus log10(MESF). "
        "The comparison converts that regression to the application's MESF-on-signal direction.",
        "",
        "| Recording | Detector | Found / expected | Peaks fitted | Fitted R² | Workbook R² | Max error (dex) | Peak positions (a.u.) | Status | Notes |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    statuses = []
    matching_counts = 0
    fitted_channels = 0
    for file in paths:
        if file.name not in references:
            raise ValueError(f"No workbook reference for {file.name}")
        record = references[file.name]
        try:
            with file.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != record["sha256"]:
                    raise ValueError("Recording fingerprint changed")
            with FCSFile(file) as reader:
                detectors = reader.get_column_names()
            file_issue = ""
        except (ValueError, OSError, RuntimeError) as error:
            detectors = []
            file_issue = str(error)
        for channel, reference in record["channels"].items():
            try:
                if file_issue:
                    raise ValueError(file_issue)
                if channel not in detectors or record["scatter"] not in detectors:
                    raise ValueError(f"Missing workbook channel: {channel} or {record['scatter']}")
                result = validate_channel(
                    path=file, channel=channel, scatter=record["scatter"], reference=reference
                )
            except (ValueError, OSError, RuntimeError) as error:
                result = dict(status="FAIL", peaks=None, fitted_peaks=0, r_squared=None, error_dex=None, note=str(error))
            statuses.append(result["status"])
            expected = reference.get("visible_peak_count", len(reference["mesf"]))
            found = len(result["peaks"]) if result["peaks"] is not None else None
            matching_counts += found == expected
            fitted_channels += result["r_squared"] is not None
            count = f"{found if found is not None else '—'} / {expected}"
            peaks = ", ".join(f"{peak:.5g}" for peak in (result["peaks"] or [])) or "—"
            metrics = [
                "—" if result[key] is None else f"{result[key]:.4f}" for key in ("r_squared", "error_dex")
            ]
            notes = ". ".join(filter(None, [result["note"], reference.get("note")]))
            lines.append(
                f"| {file.name} | {channel} | {count} | {result['fitted_peaks']} | {metrics[0]} | "
                f"{reference['r_squared']:.4f} | {metrics[1]} | {peaks} | {result['status']} | {notes} |"
            )
    lines.extend(
        [
            "",
            f"{len(paths)} recordings, {len(statuses)} detector comparisons. "
            f"{matching_counts}/{len(statuses)} matched the expected peak count. "
            f"{fitted_channels}/{len(statuses)} yielded a calibration fit. "
            f"{statuses.count('PASS')} passed, {statuses.count('FAIL')} failed, "
            f"{statuses.count('REVIEW')} require reference review.",
            "",
        ]
    )
    report = "\n".join(lines)
    print(report)
    if markdown:
        markdown.write_text(report, encoding="utf-8")
    return int(any(status != "PASS" for status in statuses))
