"""Evaluate one reusable gate in display coordinates on the original FCS events."""

import numpy as np
from FCSBridge import FCSFile
from matplotlib.path import Path as Polygon
from pathlib import Path
from RosettaX.utils.fcs_export import dataset_to_fcs_bytes
from zipfile import ZipFile


def describe_batch(*, paths: list[Path]) -> dict:
    """Return the total event count and unambiguous channels in first-file order."""
    shared = None
    events = 0
    for path in paths:
        with FCSFile(path=path) as acquisition:
            names = [channel.name for channel in acquisition.channels]
            events += acquisition.summary.event_count
        shared = [
            name
            for name in (names if shared is None else shared)
            if names.count(name) == 1
        ]
        if not shared:
            raise ValueError(
                f"No common channels after adding {path.name}. Choose recordings with matching channel names."
            )
    return dict(channels=shared, events=events)


def write_gate_archive(*, paths: list[Path], gate: dict, output) -> None:
    """Write one gated acquisition at a time to a seekable ZIP stream."""
    with ZipFile(output, "w") as archive:
        for index, path in enumerate(paths, start=1):
            payload = gate_recording(path=path, gate=gate, export=True)
            archive.writestr(f"{index:03d}-{path.stem}-gated.fcs", payload)
            del payload
    output.seek(0)


def gate_recording(
    *, path: Path, gate: dict, export: bool = False, counts_only: bool = False
) -> dict | bytes:
    """Preview a density plot and selection or export the same events.

    Parameters
    ----------
    path : Path
        Staged FCS acquisition.
    gate : dict
        Versioned axes and plot vertices. Set channel_units for numerical
        rectangle or range bounds in recorded units. Empty vertices
        request a plot without a selection. Biexponential axes use a symmetric
        inverse scale of 150 sinh(t ln(10)) in channel units.
    export : bool
        Serialize selected rows with all original channels.
    counts_only : bool
        Skip density estimation for recordings outside the current preview.

    Returns
    -------
    dict or bytes
        Sparse bin counts, axis limits and event statistics, or an FCS file.
    """
    if not isinstance(gate, dict) or gate.get("schema") != "rosettax_gate_v1":
        raise ValueError("Choose a RosettaX gate JSON file.")
    shape = gate["shape"]
    axes = gate["axes"]
    dimensions = 1 if shape == "range" else 2
    if (
        shape not in ("range", "rectangle", "polygon")
        or not isinstance(axes, list)
        or len(axes) != dimensions
    ):
        raise ValueError("Check the gate shape and channels.")
    vertices = gate["vertices"]
    if not isinstance(vertices, list) or not isinstance(gate["invert"], bool):
        raise ValueError("Invalid gate definition.")
    if vertices:
        if not (
            3 <= len(vertices) <= 128 if shape == "polygon" else len(vertices) == 2
        ):
            raise ValueError("Use two endpoints or 3–128 polygon corners.")
        if any(
            not isinstance(row, list)
            or any(type(value) not in (int, float) for value in row)
            for row in vertices
        ):
            raise ValueError("Gate coordinates must be numbers.")
        points = np.asarray(vertices, dtype=float)
        if (
            points.shape != (len(vertices), dimensions)
            or not np.isfinite(points).all()
            or np.any(abs(points) > 1e100)
        ):
            raise ValueError("Invalid gate coordinates.")
        if gate.get("channel_units"):
            if shape == "polygon" or np.any(points[0] >= points[1]):
                raise ValueError("Enter increasing channel limits for a rectangle or range.")
            # Use the same NumPy transforms as the events so inclusive edges match.
            for index, axis in enumerate(axes):
                if axis["scale"] == "log":
                    if points[0, index] <= 0:
                        raise ValueError("Log limits must be positive. Use linear or biexponential for zero.")
                    points[:, index] = np.log10(points[:, index])
                elif axis["scale"] == "biexponential":
                    points[:, index] = np.arcsinh(points[:, index] / 150) / np.log(10)
        lower, upper = points.min(axis=0), points.max(axis=0)
        if np.any(lower == upper):
            raise ValueError("Draw a wider selection.")
        if shape == "polygon":
            x, y = points.T
            signed_area = np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))
            if signed_area == 0:
                raise ValueError("Draw a polygon enclosing an area.")
    requested = [axis["channel"] for axis in axes]
    with FCSFile(path=path) as acquisition:
        available = [channel.name for channel in acquisition.channels]
        if (
            any(available.count(name) != 1 for name in requested)
            or len(set(requested)) != dimensions
        ):
            raise ValueError("Choose distinct channels present in this recording.")
        dataset = (
            acquisition.read()
            if export
            else acquisition.read(channels=requested, drop_spillover=True)
        )
        version = acquisition.summary.version
    names = [channel.name for channel in dataset.channels]
    columns = []
    valid = np.ones(len(dataset.events), dtype=bool)
    for axis in axes:
        name, scale = axis["channel"], axis["scale"]
        values = dataset.events[:, names.index(name)].astype(float)
        if scale == "log":
            valid &= values > 0
            np.log10(values, out=values, where=values > 0)
        elif scale == "biexponential":
            values = np.arcsinh(values / 150) / np.log(10)
        elif scale != "linear":
            raise ValueError("Unknown axis scale.")
        valid &= np.isfinite(values)
        columns.append(values)
    if not valid.any() and not counts_only:
        raise ValueError("No visible events. Try linear or biexponential axes.")
    selected = valid.copy()
    if vertices:
        if shape == "polygon":
            polygon = Polygon(points)
            coordinates = np.column_stack(columns)
            # Include edges for both clockwise and counterclockwise drawings.
            radius = np.copysign(np.max(upper - lower) * 1e-12, signed_area)
            selected &= polygon.contains_points(coordinates, radius=radius)
        else:
            for index, values in enumerate(columns):
                selected &= (values >= lower[index]) & (values <= upper[index])
        if gate["invert"]:
            selected = valid & ~selected
    if export:
        if not vertices or not selected.any():
            raise ValueError("Select at least one event before exporting.")
        return dataset_to_fcs_bytes(
            dataset=dataset.select_events(mask=selected), version=version
        )
    if counts_only:
        return dict(
            total=len(valid),
            hidden=int((~valid).sum()),
            selected=int(selected.sum()) if vertices else None,
        )
    visible = [values[valid] for values in columns]
    limits = []
    for values in visible:
        start, end = float(values.min()), float(values.max())
        padding = (end - start) * 0.035 or max(1, abs(start) * 0.05)
        limits.append([start - padding, end + padding])
    bins = [240, 150][:dimensions]
    counts, _ = np.histogramdd(visible, bins=bins, range=limits)
    indices = np.nonzero(counts)
    return dict(
        total=len(valid),
        hidden=int((~valid).sum()),
        selected=int(selected.sum()) if vertices else None,
        **({"plot_vertices": points.tolist()} if vertices and gate.get("channel_units") else {}),
        limits=limits,
        bins=bins,
        density=np.column_stack((*indices, counts[indices])).astype(int).tolist(),
    )
