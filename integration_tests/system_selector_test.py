"""Verify the fluorescence and scattering upload summaries through the Dash callback endpoint."""

if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))

import dash
import pytest
from RosettaX.pages.p02_fluorescence.ids import Ids as FluorescenceIds
from RosettaX.pages.p03_scattering.ids import Ids as ScatteringIds
from RosettaX.workflow.upload import system
from unittest.mock import Mock


@pytest.mark.parametrize("ids", [FluorescenceIds.State, ScatteringIds.State])
def test_upload_identifies_and_restores_the_detected_system(monkeypatch, ids):
    """Report a known system, restore it on reload, and handle an unknown file."""
    app = dash.Dash(__name__)
    app.layout = dash.html.Div([
        dash.dcc.Store(id=ids.page_state_store),
        system.build_detected_system_summary(ids=ids),
    ])
    monkeypatch.setattr(dash, "callback", app.callback)
    match_uploaded_instrument = Mock(side_effect=[
        {
            "manufacturer": "Apogee",
            "model": "A60-Micro Modified",
            "catalog_key": "apogee_a60_micro_modified",
        },
        None,
    ])
    monkeypatch.setattr(system, "_match_uploaded_instrument", match_uploaded_instrument)
    system.register_detected_system_summary(ids=ids)
    callback_id, callback = next(iter(app.callback_map.items()))
    client = app.server.test_client()

    def summarize(*, file_path, saved_detection=None, current_model=None):
        """Post the current recording state and return changed Dash properties."""
        response = client.post("/_dash-update-component", json={
            "output": callback_id,
            "outputs": [
                {"id": output.component_id, "property": output.component_property}
                for output in callback["output"]
            ],
            "inputs": [
                {"id": ids.page_state_store, "property": "data", "value": {"uploaded_fcs_path": file_path}},
            ],
            "state": [
                {"id": ids.system_detection, "property": "data", "value": saved_detection},
                {"id": ids.system_model, "property": "value", "value": current_model},
            ],
        })
        assert response.status_code == 200
        return response.json["response"]

    detected = summarize(file_path="apogee.fcs")
    assert detected[ids.system_model]["value"] == "apogee_a60_micro_modified"
    assert detected[ids.system_status]["children"] == "Apogee A60-Micro Modified"
    assert "is-recognized" in detected[ids.system_status]["className"].split()
    saved_detection = detected[ids.system_detection]["data"]
    assert saved_detection == {
        "file": "apogee.fcs",
        "key": "apogee_a60_micro_modified",
        "brand": "Apogee",
        "model": "A60-Micro Modified",
    }

    restored = summarize(file_path="apogee.fcs", saved_detection=saved_detection)
    assert restored[ids.system_status]["children"] == "Apogee A60-Micro Modified"
    assert restored[ids.system_model]["value"] == "apogee_a60_micro_modified"
    assert ids.system_detection not in restored
    match_uploaded_instrument.assert_called_once_with(file_path="apogee.fcs")

    unknown = summarize(
        file_path="unknown.fcs", saved_detection=saved_detection,
        current_model="apogee_a60_micro_modified",
    )
    assert unknown[ids.system_status]["children"] == "System not recognized"
    assert "is-unrecognized" in unknown[ids.system_status]["className"].split()
    assert unknown[ids.system_model]["value"] == ""
    assert unknown[ids.system_detection]["data"] == {"file": "unknown.fcs"}
