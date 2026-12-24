"""Regression tests for the native calibration and FCS workspaces."""

if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import io
import json
import pytest
from flask import Flask
from RosettaX.application import workbench, workspace
from RosettaX.workflow.apply_calibration import ApplyCalibrationFilesResult
from types import SimpleNamespace


@pytest.fixture
def client(monkeypatch):
    """Serve the native pages with no Dash application or persistent visit records."""
    monkeypatch.setattr(workbench, "record_request_page_visit", lambda path: None)
    server = Flask(__name__)
    server.register_blueprint(workbench.workbench)
    return server.test_client()


def test_home_document(client, monkeypatch):
    """Match the HTML signature expected by the container smoke test."""
    monkeypatch.setattr(workbench.usage_metrics, "record_home_page_visit", lambda: SimpleNamespace(home_page_visit_count=1))
    response = client.get("/")
    assert response.status_code == 200
    assert b"<!DOCTYPE html>" in response.data
    assert b"home_art.js" in response.data and b"home_hero_motion.js" in response.data
    assert b'data-banner="drift"' in response.data
    assert 'data-json-limit="1048576" data-json-label="1 MiB"' in response.text
    assert b'href="/scattering"' in response.data
    assert response.text.count('class="rosettax-sidebar-group"') == 3
    for label in ("Calibration", "FCS tools", "Learn"):
        assert f'<section class="rosettax-sidebar-group" aria-label="{label}">' in response.text


@pytest.mark.parametrize("design", ["drift", "contours", "trails", "unknown"])
def test_home_art_previews(client, monkeypatch, design):
    """Limit alternate artwork to explicit preview links on the home page."""
    monkeypatch.setattr(workbench.usage_metrics, "record_home_page_visit", lambda: SimpleNamespace(home_page_visit_count=1))
    response = client.get("/", query_string={"banner": design})
    assert response.status_code == 200
    assert b"home_art.js" in response.data
    expected = "drift" if design == "unknown" else design
    assert f'data-banner="{expected}"' in response.text
    assert b"home_hero_motion.js" in response.data
    assert b"home_art.js" not in client.get("/tutorials", query_string={"banner": design}).data


@pytest.mark.parametrize(
    "route",
    [
        *workbench.GROUPS["FCS tools"],
        *workbench.GROUPS["Learn"],
        "citation",
        *("documentation/" + key for key in workbench.GUIDES),
        "documentation/validation/scattering",
        "documentation/validation/fluorescence",
    ],
)
def test_native_routes(client, route):
    """Render each primary page independently of the classic renderer."""
    response = client.get("/" + route)
    assert response.status_code == 200
    assert b"/assets/workbench.js" in response.data
    assert b"Find a tool" not in response.data
    assert b"_dash-renderer" not in response.data


def test_access_and_classic_fallback(client):
    """Pass restricted settings and requests for advanced controls through to the host."""
    client.application.config["ROSETTAX_HOSTED"] = True
    assert client.get("/settings").status_code == 404
    assert client.get("/calibrate?advanced=1&selected_calibration=beads").location == "/calibrate?selected_calibration=beads"


@pytest.mark.parametrize("route", ["fluorescence", "scattering", "cross-calibration", "calibrate", "settings"])
def test_full_workflow_routes(client, route):
    """Leave normal navigation to Dash and normalize older bookmarks."""
    assert client.get("/" + route).status_code == 404
    assert client.get("/" + route + "?advanced=1").location == "/" + route


@pytest.mark.parametrize("inputs", [[], {}, {"tokens": []}, {"tokens": ["/tmp/example.fcs"]}])
def test_reject_invalid_uploads(client, inputs):
    """Only accept managed upload identifiers."""
    result = client.post("/api/workspace/inspect", json=inputs)
    assert result.status_code == 400
    assert result.json["error"]


def test_power_law_fit_and_review(monkeypatch, tmp_path):
    """Recover a known fluorescence response and check the reviewed signal gate."""
    monkeypatch.setattr(workspace, "describe_recording", lambda *, path: {"channels": ["FL1"]})
    inputs = dict(
        pairs=[[1, 10], [10, 1000], [100, 100000]],
        channel="FL1",
        kind="fluorescence",
        output="MESF",
        name="ladder",
        gate=[1, 100],
    )
    path = tmp_path / "example.fcs"
    record = workspace.calibrate(path=path, inputs=inputs)
    fit = workspace.diagnostics(record=record)
    assert fit["slope"] == pytest.approx(2)
    assert fit["intercept"] == pytest.approx(1)
    assert fit["residuals"] == pytest.approx([0, 0, 0], abs=1e-12)
    assert fit["intervals"] is None
    noisy = workspace.calibrate(path=path, inputs={**inputs, "pairs": [[1, 10], [10, 1020], [100, 100000]]})
    assert len(workspace.diagnostics(record=noisy)["intervals"]) == 3
    assert (
        workspace.read_records(records=[dict(record=record, filename="test.json")])[0]["payload"]
        == record["payload"]
    )
    with pytest.raises(ValueError, match="interval"):
        workspace.calibrate(path=path, inputs={**inputs, "gate": [2, 100]})
    with pytest.raises(ValueError, match="distinct"):
        workspace.calibrate(path=path, inputs={**inputs, "pairs": [[1, 10], [1, 30]]})


def test_reject_unversioned_calibration():
    """Reject unversioned envelopes before using their contents."""
    with pytest.raises(ValueError, match="schema"):
        workspace.read_records(records=[dict(record={"payload": {}}, filename="test.json")])


def test_scattering_fit_orientation():
    """Review signal residuals in the original fit direction of a constrained fit."""
    record = {
        "payload": dict(
            calibration_type="scattering",
            instrument_response=dict(slope=0.25, intercept=0, force_zero_intercept=True, r_squared=1),
            reference_table=[dict(expected_coupling=x, measured_peak_position=4 * x) for x in (1, 2, 3)],
        )
    }
    result = workspace.diagnostics(record=record)
    assert result["slope"] == 4
    assert result["residuals"] == [0, 0, 0]


def test_sample_library(client, monkeypatch, tmp_path):
    """Expose each catalog entry once with local and repository download targets."""
    local = client.get("/sample-files").text
    for label in ("Fluorescence calibration", "Scatter calibration", "Summer school"):
        assert label in local
    assert "cross_device" not in local
    monkeypatch.setattr(workbench, "SAMPLE_DIRECTORY", tmp_path)
    remote = client.get("/sample-files").text
    for path in workbench.SAMPLES:
        assert local.count(f'href="/assets/sample-files/{path}"') == 1
        assert remote.count(f'href="{workbench.SAMPLE_FILES_BASE_URL}/{path}"') == 1


def test_slicer_downloads_individual_files_and_archive(client, monkeypatch, tmp_path):
    """Keep both files when identically named recordings are sliced together."""
    monkeypatch.setattr(workbench, "resolve_streamed_upload", lambda token, **kwargs: SimpleNamespace(file_path=tmp_path / token / "test.fcs"))
    monkeypatch.setattr(workbench, "build_sliced_fcs_bytes", lambda **kwargs: kwargs["input_path"].parent.name.encode())
    monkeypatch.setattr(workbench.Path, "home", lambda: tmp_path)
    response = client.post("/api/workspace/slice", json={"tokens": ["a", "b"], "columns": ["TIME"]})
    archive, first, second = response.get_json()["downloads"]
    assert first["name"] != second["name"]
    with workbench.ZipFile(next(tmp_path.rglob("*.zip"))) as exported:
        assert exported.namelist() == [first["name"], second["name"]]
        assert [exported.read(name) for name in exported.namelist()] == [b"a", b"b"]


def test_apply_returns_one_complete_archive(client, monkeypatch, tmp_path):
    """Check the staged download with real PDF and Word generation."""
    monkeypatch.setattr(workbench.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(workbench, "resolve_streamed_upload", lambda *args, **kwargs: SimpleNamespace(file_path=tmp_path / "sample.fcs"))
    monkeypatch.setattr(workbench.usage_metrics, "record_apply_button_click", lambda: None)
    monkeypatch.setattr(workbench.usage_metrics, "record_calibrated_files", lambda **kwargs: None)
    result = ApplyCalibrationFilesResult(
        payload_bytes=b"events", download_filename="sample_RosettaX.fcs", source_channel="FL1",
        output_channels=["calibrated FL1"], file_count=1, warnings=[], status="Applied.",
    )
    monkeypatch.setattr(workspace, "apply_calibration_to_fcs_files", lambda **kwargs: result)
    record = dict(schema="rosettax_calibration_v1", name="reference",
                  payload=dict(calibration_type="fluorescence", source_channel="FL1", scale=2))
    response = client.post("/api/workspace/apply", json=dict(
        tokens=["sample"], columns=["FL1"], records=[dict(filename="reference.json", record=record)]
    ))
    assert response.status_code == 200
    assert not response.json["warnings"]
    download, = response.json["downloads"]
    assert download["name"] == "sample_RosettaX.zip"
    with workbench.ZipFile(next(tmp_path.rglob("*.zip"))) as archive:
        assert archive.read("sample_RosettaX.fcs") == b"events"
        assert json.loads(archive.read("01-reference.json")) == record
        pdf, = [name for name in archive.namelist() if name.endswith(".pdf")]
        assert archive.read(pdf).startswith(b"%PDF")
        draft, = [name for name in archive.namelist() if name.endswith(".docx")]
        with workbench.ZipFile(io.BytesIO(archive.read(draft))) as document:
            assert pdf.encode() in document.read("word/document.xml")
