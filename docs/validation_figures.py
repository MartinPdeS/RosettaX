"""Build the Sphinx validation figures and tables from the published recording reports."""

import csv
import json
import numpy as np
import re
from html import unescape
from matplotlib.figure import Figure
from pathlib import Path


def read_report(*, path: Path) -> list[dict[str, str]]:
    """Read the generated Markdown table, decoding the scattering report's nowrap entities."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("|"):
            cells = re.split(r"(?<!\\)\|", line.strip()[1:-1])
            rows.append(
                [
                    unescape(cell.strip()).replace("\u2060", "").replace("\xa0", " ").replace(r"\|", "|")
                    for cell in cells
                ]
            )
    return [dict(zip(rows[0], row, strict=True)) for row in rows[2:]]


def draw_fluorescence(*, rows: list[dict], references: dict, directory: Path) -> None:
    """Plot MESF assignments and log-log fits by instrument using the reported peak positions in a.u."""
    for brand in ("Apogee", "BD", "Cytek"):
        selected = [row for row in rows if row["Recording"].startswith(brand)]
        columns = 3
        height = (len(selected) + columns - 1) // columns
        figure = Figure(figsize=(10, 2.55 * height), layout="constrained")
        axes = figure.subplots(height, columns, squeeze=False).flat
        for axis, row in zip(axes, selected):
            channel = row["Detector"]
            file = Path(row["Recording"])
            axis.set_title(
                f"{file.stem.split('_', 1)[1]} · {channel}\n{row['Status']}   |   peaks {row['Found / expected']}",
                fontsize=9,
            )
            if row["Fitted R²"] == "—":
                axis.text(0.5, 0.5, "No reported fit", transform=axis.transAxes, ha="center")
                axis.set_axis_off()
                continue
            case = references[file.name]["channels"][channel]
            signals = np.array([float(value) for value in row["Peak positions (a.u.)"].split(",")])
            brightness = np.array(case["mesf"][: case.get("visible_peak_count")])
            start = int(case.get("exclude_first_from_fit", False))
            signals, brightness = signals[start:], brightness[start:]
            if len(signals) != int(row["Peaks fitted"]) or len(signals) != len(brightness):
                raise ValueError(f"Peak assignment mismatch for {file.name}, {channel}")
            # The workbook fits signal on MESF. Use the two OLS slopes' product (R²)
            # and their common centroid to express its line in the application's direction.
            log_mesf = np.log10(brightness)
            reference_signal = case["slope"] * log_mesf + case["intercept"]
            expected_slope = case["r_squared"] / case["slope"]
            domain = np.array([signals.min(), signals.max()])
            slope, intercept = np.polyfit(np.log10(signals), log_mesf, 1)
            axis.loglog(domain, 10 ** (slope * np.log10(domain) + intercept), color="#176778")
            reference_domain = np.array([reference_signal.min(), reference_signal.max()])
            axis.loglog(
                10**reference_domain,
                10 ** (log_mesf.mean() + expected_slope * (reference_domain - reference_signal.mean())),
                "--",
                color="#a34e1c",
            )
            axis.scatter(signals, brightness, facecolors="white", edgecolors="#176778", zorder=3)
            axis.grid(alpha=0.22)
            axis.tick_params(labelsize=8)
        for empty in list(figure.axes)[len(selected) :]:
            empty.set_visible(False)
        figure.supxlabel("Detected fluorescence signal (a.u.)")
        figure.supylabel("Assigned brightness (MESF)")
        figure.savefig(directory / f"fluorescence-{brand.lower()}.png", dpi=155)


def draw_scattering(*, rows: list[dict], directory: Path) -> None:
    """Show detected and assigned peak counts and the reported fit R² for each FCS acquisition."""
    figure = Figure(figsize=(10.8, 9.5), layout="constrained")
    counts, fits = figure.subplots(1, 2, sharey=True, gridspec_kw={"width_ratios": [1.3, 1]})
    for index, row in enumerate(rows):
        if row["Sizes (nm)"] == "unavailable":
            counts.text(0, index, "Unavailable", va="center", fontsize=7)
        else:
            sizes = [] if row["Sizes (nm)"] == "none" else row["Sizes (nm)"].split(", ")
            counts.barh(index, len(sizes), color="#c7d2d6")
            counts.barh(index, sum(size != "?" for size in sizes), color="#176778")
        if row["R²"] == "—":
            fits.text(0.5, index, "No fit", va="center", ha="center", fontsize=7)
        else:
            fits.plot(float(row["R²"]), index, "o", color="#176778", markersize=5)
    counts.set_yticks(range(len(rows)), [Path(row["Recording"]).stem for row in rows], fontsize=7)
    counts.invert_yaxis()
    counts.set_xlabel("Peaks per recording")
    fits.set_xlabel("Scattering calibration R²")
    fits.set_xlim(0, 1.03)
    for axis in (counts, fits):
        axis.grid(axis="x", alpha=0.22)
        axis.set_axisbelow(True)
    figure.savefig(directory / "scattering.png", dpi=160)


def write_validation_assets(*, root: Path, directory: Path) -> None:
    """Generate the shared calibration figures and recording tables in a destination directory."""
    directory.mkdir(parents=True, exist_ok=True)
    fluorescence = read_report(path=root / "FLUORESCENCE_VALIDATION.md")
    scattering = read_report(path=root / "VALIDATION.md")
    for name, rows in (("fluorescence", fluorescence), ("scattering", scattering)):
        with (directory / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    references = root / "integration_tests/fixtures/fluorescence/mesf.json"
    draw_fluorescence(rows=fluorescence, references=json.loads(references.read_text()), directory=directory)
    draw_scattering(rows=scattering, directory=directory)


def setup(app) -> dict:
    """Register validation asset generation before Sphinx reads the page."""
    app.connect("builder-inited", lambda app: write_validation_assets(
        root=Path(app.srcdir).parents[1], directory=Path(app.srcdir) / "_generated/validation",
    ))
    return {"parallel_read_safe": True, "parallel_write_safe": True}

if __name__ == "__main__":
    repository = Path(__file__).resolve().parents[1]
    write_validation_assets(root=repository, directory=repository / "RosettaX/assets/validation")
