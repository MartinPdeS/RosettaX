"""Package calibration outputs for the browser and classic interfaces."""

import json
import logging
from . import io, miflowcyt_ev, report
from .services import ApplyCalibrationFilesResult, ApplyCalibrationRequest
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CalibrationExportResult:
    """Prepared download, calibration details, and optional report status."""

    status: str
    payload_bytes: bytes | None = None
    download_filename: str | None = None
    report_payload: dict[str, Any] | None = None
    calibration_result: ApplyCalibrationFilesResult | None = None
    report_note: str = ""
    report_warning: bool = False


def prepare_download(
    *,
    request: ApplyCalibrationRequest,
    result: ApplyCalibrationFilesResult,
    calibration_summary: Any,
    records: list[dict] | None = None,
    report_progress: Callable[[str], None] | None = None,
) -> CalibrationExportResult:
    """Bundle the calibrated recordings and supporting documents.

    Parameters
    ----------
    request, result
        Applied calibrations and the corresponding FCS or ZIP output.
    calibration_summary
        Selected calibration details for the report.
    records
        Original JSON envelopes in application order, when available.
    report_progress
        Optional callback for export progress.

    Returns
    -------
    CalibrationExportResult
        Download and report state, retaining calibrated data on failure.
    """
    filename = Path(result.download_filename).with_suffix(".zip").name
    extra_files = {}
    warnings = []
    report_payload = None
    if report_progress:
        report_progress("Generating the calibration report…")
    try:
        report_payload = report.build_apply_report_payload(
            request=request,
            result=replace(result, download_filename=filename),
            calibration_summary=calibration_summary,
        )
        pdf_name = report.build_apply_report_download_filename(report_payload=report_payload)
        extra_files[pdf_name] = report.build_apply_report_pdf_bytes(report_payload=report_payload)
    except Exception:
        logger.exception("Could not generate the calibration report")
        warnings.append("Report generation failed. The calibrated data are still available.")
    else:
        try:
            draft_name = Path(pdf_name).stem.replace("rosettax_apply_report_", "rosettax_miflowcyt_ev_draft_", 1)
            extra_files[f"{draft_name}.docx"] = miflowcyt_ev.build_draft_docx(
                report_payload=report_payload, pdf_filename=pdf_name
            )
        except Exception:
            logger.exception("Could not generate the MIFlowCyt-EV draft")
            warnings.append("The MIFlowCyt-EV draft could not be included.")

    for index, calibration in enumerate(request.calibrations):
        try:
            stem = io.safe_filename_fragment(Path(calibration.selected_calibration).stem)
            # Older sessions may retain only the payload. Avoid inventing creation metadata.
            record = records[index] if records is not None else {
                "schema": "rosettax_calibration_v1",
                "payload": calibration.calibration_payload,
            }
            extra_files[f"{index + 1:02d}-{stem}.json"] = json.dumps(record, indent=2, allow_nan=False).encode()
        except (ValueError, TypeError):
            logger.exception("Could not serialize calibration %d", index + 1)
            warnings.append(f"Calibration {index + 1} could not be included as JSON.")

    try:
        if report_progress:
            report_progress("Preparing the ZIP archive…")
        batch = result.download_filename.lower().endswith(".zip")
        if not batch:
            extra_files = {result.download_filename: result.payload_bytes, **extra_files}
        download = io.append_files_to_zip_bytes(
            zip_bytes=result.payload_bytes if batch else None, extra_files=extra_files
        )
    except Exception:
        logger.exception("Could not package the calibration download")
        warnings.append("ZIP bundling failed. Download the original calibrated data.")
        filename = result.download_filename
        download = result.payload_bytes

    note = " ".join(warnings) or "Bundled report PDF, MIFlowCyt-EV draft and calibration records in the ZIP."
    return CalibrationExportResult(
        status=f"{result.status} {note}",
        payload_bytes=download,
        download_filename=filename,
        report_payload=report_payload,
        calibration_result=result,
        report_note=note,
        report_warning=bool(warnings),
    )
