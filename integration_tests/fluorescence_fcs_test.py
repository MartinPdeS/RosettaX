"""Exercise fluorescence peak detection and MESF calibration on real FCS recordings."""

if __name__ == "__main__":
    import pytest
    import sys

    raise SystemExit(pytest.main([__file__, *sys.argv[1:]]))

import hashlib
import json
import pytest
from RosettaX.utils.reader import FCSFile
from tools.fluorescence_validation import (
    REFERENCE_FILE,
    SAMPLE_DIRECTORY,
    validate_channel,
)

REFERENCES = json.loads(REFERENCE_FILE.read_text())
BASELINE = json.loads(REFERENCE_FILE.with_name("automatic_1d_baseline.json").read_text())
DIRECTORY = SAMPLE_DIRECTORY / "fluorescence"


def test_fluorescence_inventory() -> None:
    """Require a reference for every sample and a regression result for every workbook row."""
    assert set(REFERENCES) == {path.name for path in DIRECTORY.glob("*.fcs")}
    rows = [
        str(case["workbook_row"]) for record in REFERENCES.values() for case in record["channels"].values()
    ]
    assert sorted(rows) == sorted(BASELINE)


@pytest.mark.parametrize("name", REFERENCES)
def test_workbook_channels_and_recording_identity(*, name: str) -> None:
    """Verify the exact FCS bytes and the reviewed scatter and fluorescence channel names."""
    path = DIRECTORY / name
    record = REFERENCES[name]
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == record["sha256"]
    with FCSFile(path) as reader:
        assert {record["scatter"], *record["channels"]} <= set(reader.get_column_names())


@pytest.mark.parametrize(
    ("name", "channel"),
    [(name, channel) for name, record in REFERENCES.items() for channel in record["channels"]],
)
def test_real_fluorescence_calibration(*, name: str, channel: str) -> None:
    """Detect regressions in peak placement, fitted R² and independent workbook agreement."""
    record = REFERENCES[name]
    reference = record["channels"][channel]
    baseline = BASELINE[str(reference["workbook_row"])]
    result = validate_channel(
        path=DIRECTORY / name, channel=channel, scatter=record["scatter"], reference=reference
    )
    assert result["status"] == baseline["status"], result
    assert len(result["peaks"]) == len(baseline["peaks"])
    expected_count = reference.get("visible_peak_count", len(reference["mesf"]))
    if result["r_squared"] is not None:
        assert len(result["peaks"]) == expected_count
        assert result["fitted_peaks"] == expected_count - int(reference.get("exclude_first_from_fit", False))
    else:
        assert result["fitted_peaks"] == 0
    assert result["peaks"] == pytest.approx(baseline["peaks"], rel=0.005)
    if baseline["r_squared"] is None:
        assert result["r_squared"] is None
    else:
        assert result["r_squared"] == pytest.approx(baseline["r_squared"], abs=0.001)
