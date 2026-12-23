"""Event-level regression tests for standalone FCS gating."""

if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import numpy as np
import pytest
from FCSBridge import Channel, FCSDataset, read_fcs, write_fcs
from io import BytesIO
from RosettaX.application.gating import (
    describe_batch,
    gate_recording,
    write_gate_archive,
)
from RosettaX.utils.calibrated_downloads import (
    resolve_calibrated_download,
    stage_calibrated_download,
)
from zipfile import ZipFile


@pytest.fixture
def recording(tmp_path):
    """Create a small acquisition with signed values and an extra channel."""
    path = tmp_path / "source.fcs"
    dataset = FCSDataset(
        events=np.array(
            [[-1, 0, 9], [0, 0, 8], [1, 2, 7], [2, 1, 6], [10, 5, 5]], dtype=np.float32
        ),
        channels=[Channel(name=name) for name in "ABC"],
        metadata={},
    )
    write_fcs(path=path, data=dataset)
    return path


@pytest.fixture
def gate():
    """Define a reversed rectangle with two events on its boundary."""
    return dict(
        schema="rosettax_gate_v1",
        axes=[dict(channel=name, scale="linear") for name in "AB"],
        shape="rectangle",
        vertices=[[2, 2], [1, 1]],
        invert=False,
    )


@pytest.mark.parametrize(
    "shape, vertices, indices",
    [
        ("rectangle", [[2, 2], [1, 1]], [2, 3]),
        ("polygon", [[0, 0], [3, 0], [0, 3]], [1, 2, 3]),
        ("polygon", [[0, 3], [3, 0], [0, 0]], [1, 2, 3]),
    ],
)
@pytest.mark.parametrize("invert", [True, False])
def test_gated_round_trip(recording, gate, tmp_path, shape, vertices, indices, invert):
    """Compare every exported row and channel to the expected source subset."""
    gate.update(shape=shape, vertices=vertices, invert=invert)
    if invert:
        indices = [index for index in range(5) if index not in indices]
    preview = gate_recording(path=recording, gate=gate)
    assert preview["selected"] == len(indices)
    assert sum(cell[-1] for cell in preview["density"]) == preview["total"] == 5
    output = tmp_path / "gated.fcs"
    output.write_bytes(gate_recording(path=recording, gate=gate, export=True))
    original = read_fcs(path=recording)
    result = read_fcs(path=output)
    assert result.channels == original.channels
    np.testing.assert_array_equal(result.events, original.events[indices])


@pytest.mark.parametrize(
    "scale, limits, count, hidden",
    [
        ("linear", [[-1], [1]], 3, 0),
        ("log", [[0], [0.5]], 2, 2),
        ("biexponential", [[-0.003], [0.003]], 3, 0),
    ],
)
def test_range_scales(recording, gate, scale, limits, count, hidden):
    """Verify signed signals and inversion within the displayed domain."""
    gate.update(shape="range", axes=[dict(channel="A", scale=scale)], vertices=limits)
    preview = gate_recording(path=recording, gate=gate)
    assert preview["selected"] == count
    assert preview["hidden"] == hidden
    assert sum(cell[-1] for cell in preview["density"]) == 5 - hidden
    gate["invert"] = True
    assert gate_recording(path=recording, gate=gate)["selected"] == 5 - hidden - count


@pytest.mark.parametrize(
    "change",
    [
        dict(schema="unknown"),
        dict(shape="polygon", vertices=[[0, 0], [1, 1], [2, 2]]),
        dict(vertices=[[1, 1], [2, float("nan")]]),
        dict(vertices=[[1, 1], [1, 2]]),
        dict(axes=[dict(channel="A", scale="linear")] * 2),
        dict(axes=[dict(channel=name, scale="linear") for name in "AZ"]),
    ],
)
def test_invalid_gate(recording, gate, change):
    """Reject incompatible or degenerate gate definitions."""
    with pytest.raises(ValueError):
        gate_recording(path=recording, gate=gate | change)


@pytest.mark.parametrize("vertices", [[], [[20, 20], [30, 30]]])
def test_empty_export(recording, gate, vertices):
    """Prevent downloads with no gate or no matching events."""
    with pytest.raises(ValueError, match="Select at least one"):
        gate_recording(path=recording, gate=gate | dict(vertices=vertices), export=True)


def test_batch_channel_order_and_archive(recording, gate, tmp_path, monkeypatch):
    """Match channels by name and preserve each source's columns even with duplicate filenames."""
    second = tmp_path / "other" / recording.name
    second.parent.mkdir()
    write_fcs(
        path=second,
        data=FCSDataset(
            events=np.array([[2, 1, 21], [10, 4, 22]], dtype=np.float32),
            channels=[Channel(name=name) for name in "BAD"],
            metadata={},
        ),
    )
    paths = [recording, second]
    assert describe_batch(paths=paths) == dict(channels=["A", "B"], events=7)
    assert gate_recording(path=second, gate=gate, counts_only=True) == dict(
        total=2, selected=1, hidden=0
    )
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    with BytesIO() as output:
        write_gate_archive(paths=paths, gate=gate, output=output)
        token = stage_calibrated_download(payload=output, filename="gated.zip")
    with ZipFile(resolve_calibrated_download(token=token)) as archive:
        assert archive.namelist() == ["001-source-gated.fcs", "002-source-gated.fcs"]
        for name, path, indices in zip(archive.namelist(), paths, [[2, 3], [0]]):
            exported = read_fcs(path=archive.extract(name, path=tmp_path))
            original = read_fcs(path=path)
            assert exported.channels == original.channels
            np.testing.assert_array_equal(exported.events, original.events[indices])


def test_batch_rejects_disjoint_channels(recording, tmp_path):
    """Identify the file that removes the last shared channel."""
    other = tmp_path / "other.fcs"
    write_fcs(
        path=other,
        data=FCSDataset(events=[[1]], channels=[Channel(name="Z")], metadata={}),
    )
    with pytest.raises(ValueError, match="other.fcs"):
        describe_batch(paths=[recording, other])


@pytest.mark.parametrize("scale", ["linear", "log", "biexponential"])
@pytest.mark.parametrize("shape", ["rectangle", "range"])
def test_numerical_limits_match_saved_gate(recording, gate, scale, shape):
    """Include both boundary events before and after serializing plot coordinates."""
    count = 1 if shape == "range" else 2
    gate.update(shape=shape, axes=gate["axes"][:count], vertices=[[1] * count, [2] * count], channel_units=True)
    for axis in gate["axes"]:
        axis["scale"] = scale
    preview = gate_recording(path=recording, gate=gate)
    assert preview["selected"] == 2
    gate.pop("channel_units")
    gate["vertices"] = preview["plot_vertices"]
    assert gate_recording(path=recording, gate=gate, counts_only=True)["selected"] == 2


def test_reject_invalid_limits(recording, gate):
    """Reject reversed numerical limits and zero on logarithmic axes."""
    gate["channel_units"] = True
    with pytest.raises(ValueError, match="increasing"):
        gate_recording(path=recording, gate=gate)
    gate["axes"][0]["scale"] = "log"
    gate["vertices"] = [[0, 0], [1, 1]]
    with pytest.raises(ValueError, match="positive"):
        gate_recording(path=recording, gate=gate)
