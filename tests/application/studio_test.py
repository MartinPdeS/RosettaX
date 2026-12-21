"""Regression tests for the standalone fluorescence workspace."""

if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import pytest
from flask import Flask
from RosettaX.application.studio import studio
from RosettaX.pages.p02_fluorescence.ids import Ids


@pytest.fixture
def client():
    """Serve the workspace independently of Dash."""
    server = Flask(__name__)
    server.register_blueprint(studio)
    return server.test_client()


def test_studio_page(client):
    """Expose the current session key and the native plot without Dash scripts."""
    response = client.get("/studio/fluorescence")
    assert response.status_code == 200
    assert Ids.Calibration.calibration_store in response.text
    assert "/assets/studio.js" in response.text
    assert 'data-json-limit="1048576" data-json-label="1 MiB"' in response.text
    assert "_dash-component" not in response.text
    assert response.text.count("<details") == 3
    assert response.text.count("<details open") == 1
    assert '<details open id="pairs">' in response.text
    assert response.text.index("1. Review bead intensities") < response.text.index("2. Review calibration curve")
    assert response.text.index("2. Review calibration curve") < response.text.index("3. Export plot")


def test_fluorescence_power_law(client):
    """Recover y = 10 x² from three intensity pairs."""
    response = client.post("/api/studio/fluorescence", json=[[1, 10], [10, 1000], [100, 100000]])
    assert response.status_code == 200
    assert response.json == pytest.approx({"slope": 2, "intercept": 1, "r_squared": 1})


@pytest.mark.parametrize("pairs", [
    [], [[1, 2]], [[1, 2], [1, 4]], [[1, 2], [2, 2]], [[1, 2], [0, 4]],
    [[1, 2], [2, None]], [[1, 2], [True, 4]], [[1, 2], [2]], [[1, 2]] * 129,
])
def test_invalid_pairs(client, pairs):
    """Reject incomplete, degenerate and nonphysical input without dropping rows."""
    response = client.post("/api/studio/fluorescence", json=pairs)
    assert response.status_code == 400
    assert response.json["error"]
