"""Exports remain downloadable when report generation or ZIP bundling fails."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import io
import json
import pytest
import zipfile
from dataclasses import fields, replace
from RosettaX.pages.p04_calibrate.sections.s04_apply import services
from RosettaX.pages.p04_calibrate.sections.s04_apply.layout import build_export_feedback
from RosettaX.pages.p04_calibrate.sections.s04_apply.models import (
    ApplyCalibrationControls,
)
from RosettaX.workflow.apply_calibration import (
    ApplyCalibrationFilesResult,
    ApplyCalibrationRequest,
    CalibrationApplication,
    export,
)


@pytest.fixture
def controls():
    """Provide configured controls for the service tests."""
    return ApplyCalibrationControls(
        **{field.name: None for field in fields(ApplyCalibrationControls)}
    )


@pytest.fixture
def calibrated_result():
    """Provide a calibrated file result for export checks."""
    return ApplyCalibrationFilesResult(
        payload_bytes=b"calibrated events",
        download_filename="calibrated.fcs",
        source_channel="SSC",
        output_channels=["Diameter"],
        file_count=1,
        warnings=[],
        status="Applied calibration.",
    )


@pytest.fixture
def report(monkeypatch):
    """Provide deterministic report builders for export checks."""
    payload = {"report": "evidence"}
    monkeypatch.setattr(
        export.report, "build_apply_report_payload", lambda **_: payload
    )
    monkeypatch.setattr(
        export.report,
        "build_apply_report_download_filename",
        lambda **_: "report.pdf",
    )
    monkeypatch.setattr(
        export.report, "build_apply_report_pdf_bytes", lambda **_: b"PDF"
    )
    monkeypatch.setattr(export.miflowcyt_ev, "build_draft_docx", lambda **_: b"DOCX")
    return payload


def test_single_file_export_bundles_recordings_and_documents(
    controls, calibrated_result, report
):
    """Keep both calibration records even when their source filenames match."""
    request = ApplyCalibrationRequest(
        uploaded_fcs_paths=["input.fcs"], export_columns=[],
        calibrations=[
            CalibrationApplication(selected_calibration="same.json", calibration_payload={"source_channel": channel})
            for channel in ("SSC", "FSC")
        ],
    )
    controls = replace(controls, selected_calibration_summary=[
        {"record_metadata": {"name": name}} for name in ("first", "second")
    ])
    prepared = services.prepare_calibration_export(
        controls=controls, request=request, result=calibrated_result
    )
    assert prepared.download_filename == "calibrated.zip"
    with zipfile.ZipFile(io.BytesIO(prepared.payload_bytes)) as archive:
        assert archive.read("calibrated.fcs") == calibrated_result.payload_bytes
        assert archive.read("report.pdf") == b"PDF"
        assert archive.read("report.docx") == b"DOCX"
        assert json.loads(archive.read("01-same.json"))["name"] == "first"
        assert json.loads(archive.read("01-same.json"))["payload"]["source_channel"] == "SSC"
        assert json.loads(archive.read("02-same.json"))["payload"]["source_channel"] == "FSC"
    assert prepared.report_payload == report


def test_multiple_file_export_bundles_report_pdf(controls, calibrated_result, report):
    """Check multiple file export bundles report PDF."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("calibrated.fcs", b"calibrated events")
    result = replace(
        calibrated_result,
        payload_bytes=buffer.getvalue(),
        download_filename="calibrated.zip",
        file_count=2,
    )
    prepared = services.prepare_calibration_export(
        controls=controls, request=ApplyCalibrationRequest(uploaded_fcs_paths=[], export_columns=[]), result=result
    )
    with zipfile.ZipFile(io.BytesIO(prepared.payload_bytes)) as archive:
        assert archive.read("calibrated.fcs") == b"calibrated events"
        assert archive.read("report.pdf") == b"PDF"
    assert "Bundled report PDF" in prepared.status
    assert prepared.report_payload == report


@pytest.mark.parametrize(
    "failure_stage", ["build_apply_report_payload", "build_apply_report_pdf_bytes"]
)
def test_report_failure_preserves_calibrated_download(
    controls, calibrated_result, report, monkeypatch, failure_stage
):
    """Check report failure preserves calibrated download."""
    def fail(**_):
        """Raise the simulated error used by this test."""
        raise ValueError("report unavailable")

    monkeypatch.setattr(export.report, failure_stage, fail)
    prepared = services.prepare_calibration_export(
        controls=controls, request=ApplyCalibrationRequest(uploaded_fcs_paths=[], export_columns=[]), result=calibrated_result
    )
    with zipfile.ZipFile(io.BytesIO(prepared.payload_bytes)) as archive:
        assert archive.read("calibrated.fcs") == calibrated_result.payload_bytes
    assert "Report generation failed" in prepared.status
    assert prepared.report_payload == (
        None if failure_stage == "build_apply_report_payload" else report
    )
    status, details = build_export_feedback(result=prepared)
    assert status == "Prepared 1 calibrated file."
    assert details["open"] is False
    assert details["summary"] == "Export details (1 warning)"
    assert prepared.report_note in details["body"][-1].children[0].children


def test_zip_failure_preserves_original_download_and_report(
    controls, calibrated_result, report
):
    """Check ZIP failure preserves original download and report."""
    result = replace(calibrated_result, download_filename="invalid.zip")
    prepared = services.prepare_calibration_export(
        controls=controls, request=ApplyCalibrationRequest(uploaded_fcs_paths=[], export_columns=[]), result=result
    )
    assert prepared.payload_bytes == result.payload_bytes
    assert prepared.report_payload == report
    assert "ZIP bundling failed" in prepared.status


def test_invalid_request_clears_report_without_creating_download(controls, monkeypatch):
    """Check invalid request clears report without creating download."""
    monkeypatch.setattr(
        services.usage_metrics, "record_apply_button_click", lambda: None
    )
    result = services.apply_and_prepare_calibration_export(controls)
    assert (
        result.status
        == "Failed to apply and export calibration: ValueError: Upload at least one input FCS file first."
    )
    assert result.payload_bytes is None
    assert result.report_payload is None


def test_apply_orchestrator_passes_controls_and_prepares_result(
    controls, calibrated_result, report, monkeypatch
):
    """Check apply orchestrator passes controls and prepares result."""
    recorded = []
    request = ApplyCalibrationRequest(uploaded_fcs_paths=["input.fcs"], export_columns=[])

    def build_request(**values):
        """Check the supplied controls and return the prepared request."""
        assert values["uploaded_fcs_path"] == "input.fcs"
        return request

    def apply_request(*, request, report_progress):
        """Record the calibration request and return the prepared result."""
        report_progress("Calibrating file 1 of 1…")
        recorded.append(request)
        return calibrated_result

    monkeypatch.setattr(services, "build_apply_calibration_request", build_request)
    monkeypatch.setattr(
        services.apply_calibration, "apply_calibration_to_fcs_files", apply_request
    )
    monkeypatch.setattr(
        services.usage_metrics, "record_apply_button_click", lambda: None
    )
    monkeypatch.setattr(
        services.usage_metrics,
        "record_calibrated_files",
        lambda **values: recorded.append(values["file_count"]),
    )
    stages = []
    result = services.apply_and_prepare_calibration_export(
        replace(controls, uploaded_fcs_path="input.fcs"), report_progress=stages.append
    )
    assert stages == ["Calibrating file 1 of 1…", "Generating the calibration report…", "Preparing the ZIP archive…"]
    assert recorded == [request, 1]
    assert result.download_filename == "calibrated.zip"
    assert result.report_payload == report
