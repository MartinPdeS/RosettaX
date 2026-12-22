"""Rebuild the RosettaX SPIE figures from the sample FCS and validation exports."""

import argparse
import base64
import json
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.patches import Arc, Circle, FancyBboxPatch, Polygon
import numpy as np
from RosettaX.utils.reader import FCSFile
from scipy.interpolate import RegularGridInterpolator


ASSETS = Path(__file__).resolve().parents[1] / "RosettaX" / "assets"
VALIDATION = ASSETS / "validation"
ROSETTA_RECORDING = ASSETS / "sample-files/scatter_calibration/beckman_coulter_cytoflex_s_cal003_2023-01-05.fcs"
SCATTERING = "scattering-beckman-coulter-cytoflex-s-cal003-2023-01-05.json"
FLUORESCENCE = "fluorescence-apogee-a60-apc-mesf-01-638dred-peak.json"
INK = "#143448"
TEAL = "#08786D"
ORANGE = "#B34818"
BLUE = "#346888"
MUTED = "#52717D"
GRID = "#DCE7E9"
ROSETTA_PRESET = ASSETS / "scatterer_presets/02_rosetta_mix.json"
FLUORESCENT_MARKERS_NM = (140, 380)


def series(*, trace, key):
    """Decode a numeric column from a Plotly validation trace."""
    column = trace[key]
    return np.frombuffer(base64.b64decode(column["bdata"]), dtype=column["dtype"])


def canvas(*, width, height):
    """Create a white figure sized in Keynote points."""
    figure = plt.figure(figsize=(width / 72, height / 72), facecolor="white")
    figure.add_artist(
        FancyBboxPatch(
            (0.002, 0.003), 0.996, 0.994, transform=figure.transFigure,
            boxstyle="round,pad=0,rounding_size=0.012",
            linewidth=1, edgecolor="#BDD0D4", facecolor="white", zorder=-10,
        )
    )
    return figure


def axes(*, figure, rect, xlabel, ylabel):
    """Set up legible, lightly gridded axes with explicit units."""
    axis = figure.add_axes(rect)
    axis.set(xlabel=xlabel, ylabel=ylabel)
    axis.xaxis.label.set_size(18)
    axis.yaxis.label.set_size(18)
    axis.tick_params(labelsize=15, length=4, color=MUTED)
    axis.set_axisbelow(True)
    axis.grid(color=GRID, linewidth=1)
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color(MUTED)
    return axis


def diagram(*, figure, rect=(0, 0, 1, 1)):
    """Create a coordinate space for schematic marks."""
    axis = figure.add_axes(rect, xlim=(0, 1), ylim=(0, 1))
    axis.set_axis_off()
    return axis


def caption(*, axis, x, y, text, size=17, color=INK, bold=False, align="center"):
    """Place a readable label on a schematic."""
    axis.text(x, y, text, fontsize=size, color=color, ha=align, va="center",
              weight="bold" if bold else "normal")


def arrow(*, axis, start, end, color=MUTED):
    """Draw a directional connection between two diagram positions."""
    axis.annotate("", xy=end, xytext=start, arrowprops={"arrowstyle": "-|>",
                  "linewidth": 2, "color": color, "mutation_scale": 17})


def cover_art(*, peaks, coupling):
    """Use the log-scaled bead coordinates as an unlabeled cover motif."""
    figure = plt.figure(figsize=(960 / 72, 540 / 72), facecolor="white")
    axis = figure.add_axes((0, 78 / 540, 1, 462 / 540), xlim=(0, 960), ylim=(0, 462),
                           facecolor="#0C3040")
    axis.set_xticks([])
    axis.set_yticks([])
    axis.spines[:].set_visible(False)
    x = 565 + 335 * np.log(peaks / peaks.min()) / np.log(peaks.max() / peaks.min())
    y = 55 + 343 * np.log(coupling / coupling.min()) / np.log(coupling.max() / coupling.min())
    center = (735, 220)
    for radius in range(45, 416, 30):
        axis.add_patch(Circle(center, radius, fill=False, color="#59B3B1", alpha=0.15, linewidth=0.8))
    axis.plot(x, y, color="#7BDFCC", linewidth=2)
    axis.scatter(x, y, s=118, facecolor="#0C3040", edgecolor="#7BDFCC", linewidth=2, zorder=3)
    return figure


def overview(*, peaks, coupling, fit_x, fit_y):
    """Show the measurement, seven-point fit and event conversion in sequence."""
    figure = plt.figure(figsize=(866 / 72, 170 / 72), facecolor="white")
    for index in range(3):
        axis = diagram(figure=figure, rect=(index / 3 + 0.03, 0.09, 0.27, 0.82))
        if index == 0:
            # Schematic peak silhouettes introduce the measurement step.
            positions = np.linspace(0.06, 0.94, 400)
            for center, height, color in [(0.23, 0.45, TEAL), (0.50, 0.72, TEAL), (0.78, 0.51, TEAL)]:
                curve = 0.12 + height * np.exp(-0.5 * ((positions - center) / 0.05) ** 2)
                axis.fill_between(positions, 0.12, curve, color=color, alpha=0.15)
                axis.plot(positions, curve, linewidth=2.6, color=color)
        elif index == 1:
            axis.set(xscale="log", yscale="log", xlim=(0.012, 4), ylim=(0.04, 16))
            axis.plot(fit_x, fit_y, linewidth=2.5, color=TEAL)
            axis.scatter(peaks, coupling, color=INK, s=50, zorder=3)
        else:
            for x, marker in zip((0.2, 0.5, 0.8), ("o", "s", "D")):
                axis.scatter(x, 0.79, marker=marker, s=120, color=BLUE)
                arrow(axis=axis, start=(x, 0.65), end=(x, 0.34), color=MUTED)
                axis.scatter(x, 0.21, marker=marker, s=120, color=TEAL)
    return figure


def comparison():
    """Compare measured side-scatter peaks for shared CAL003 bead diameters."""
    instruments = (
        ("BD FACSymphony A1", "scattering-bd-facsymphony-a1-cal003-2022-02-18.json", BLUE),
        ("CytoFLEX S", SCATTERING, ORANGE),
    )
    measurements = []
    for _, filename, _ in instruments:
        standards = json.loads((VALIDATION / filename).read_text())[1]["data"][0]
        measurements.append(dict(zip(standards["text"], series(trace=standards, key="x"), strict=True)))
    sizes = [size for size in measurements[0] if size in measurements[1]]
    figure = canvas(width=866, height=267)
    axis = figure.add_axes((0.155, 0.245, 0.81, 0.57))
    axis.set(xscale="log", xlim=(180, 40000000), ylim=(len(sizes) - 0.5, -0.5))
    axis.spines[:].set_visible(False)
    axis.set_yticks(range(len(sizes)), labels=sizes)
    axis.set_xticks([1000, 10000, 100000, 1000000], labels=["1,000", "10,000", "100,000", "1,000,000"])
    axis.minorticks_off()
    axis.tick_params(length=0, labelsize=16, pad=6)
    axis.grid(axis="x", color=GRID, linestyle=":")
    axis.set_xlabel("Raw side scatter (a.u., log scale)", fontsize=16, labelpad=5)
    for row, size in enumerate(sizes):
        values = [measurement[size] for measurement in measurements]
        axis.plot(values, [row, row], color="#BAD0D5", linewidth=2.5)
        for index, (value, (_, _, color)) in enumerate(zip(values, instruments)):
            axis.scatter(value, row, s=105, color=color, zorder=3)
            axis.annotate(f"{value:,.0f}", (value, row), xytext=(-12 if index == 0 else 12, 0),
                          textcoords="offset points", va="center", ha="right" if index == 0 else "left",
                          fontsize=16, color=color, weight="bold", bbox=dict(fc="white", ec="none", pad=1))
    figure.text(0.145, 0.874, "Bead size", ha="right", fontsize=17, weight="bold")
    for x, (name, _, color) in zip((0.34, 0.78), instruments):
        figure.text(x, 0.874, name, ha="center", color=color, fontsize=18, weight="bold")
    return figure


def rosetta_mix(*, mix_diameters, fitted_diameters):
    """Distinguish fluorescent markers from the fitted size standards."""
    figure = canvas(width=497, height=348)
    axis = figure.add_axes((0.12, 0.24, 0.80, 0.59))
    axis.set(xscale="log", xlim=(58, 1120), ylim=(0.0, 1.0))
    axis.spines[["top", "left", "right"]].set_visible(False)
    axis.spines["bottom"].set_color(MUTED)
    axis.set_yticks([])
    axis.set_xticks([70, 100, 200, 400, 600, 1000], labels=["70", "100", "200", "400", "600", "1,000"])
    axis.tick_params(labelsize=14, length=4, color=MUTED)
    axis.minorticks_off()
    axis.set_xlabel("Nominal bead diameter (nm)", fontsize=17)
    axis.grid(axis="x", color=GRID)
    axis.set_axisbelow(True)
    for diameter in mix_diameters:
        if diameter in FLUORESCENT_MARKERS_NM:
            axis.scatter(diameter, 0.75, marker="D", s=140, color=TEAL)
            axis.annotate(f"{diameter:.0f} nm", (diameter, 0.75), xytext=(0, 11),
                          textcoords="offset points", ha="center", color=TEAL,
                          fontsize=16, fontweight="bold")
        else:
            fitted = diameter in fitted_diameters
            color = INK
            axis.scatter(diameter, 0.31, s=84,
                         facecolors=color if fitted else "white",
                         edgecolors=color if fitted else MUTED, linewidths=1.5)
    figure.text(0.12, 0.89, "Green-fluorescent markers", color=TEAL, weight="bold", fontsize=18)
    figure.text(0.12, 0.51, "Scatter populations", color=INK, weight="bold", fontsize=18)
    figure.text(0.12, 0.07, f"Filled circles = {len(fitted_diameters)} standards in this fit",
                color=MUTED, fontsize=14)
    return figure


def event_density(*, events):
    """Interpolate event density in log space at each measured position."""
    scatter_edges = np.geomspace(10, 3900, 241)
    fluorescence_edges = np.geomspace(125, 150000, 161)
    scatter_values = events["SSC_1-H"] / 1e3
    fluorescence_values = events["FL1-H"]
    in_range = ((scatter_values >= scatter_edges[0]) & (scatter_values <= scatter_edges[-1])
                & (fluorescence_values >= fluorescence_edges[0])
                & (fluorescence_values <= fluorescence_edges[-1]))
    scatter_values = scatter_values[in_range]
    fluorescence_values = fluorescence_values[in_range]
    counts, _, _ = np.histogram2d(
        scatter_values, fluorescence_values, bins=(scatter_edges, fluorescence_edges)
    )
    log_scatter_edges = np.log10(scatter_edges)
    log_fluorescence_edges = np.log10(fluorescence_edges)
    scatter_centers = (log_scatter_edges[:-1] + log_scatter_edges[1:]) / 2
    fluorescence_centers = (log_fluorescence_edges[:-1] + log_fluorescence_edges[1:]) / 2
    interpolate_counts = RegularGridInterpolator((scatter_centers, fluorescence_centers), counts)
    log_scatter = np.clip(np.log10(scatter_values), scatter_centers[0], scatter_centers[-1])
    log_fluorescence = np.clip(np.log10(fluorescence_values), fluorescence_centers[0], fluorescence_centers[-1])
    events_per_bin = np.maximum(1, interpolate_counts((log_scatter, log_fluorescence)))
    # Draw dense populations last so sparse points cannot cover their centers.
    order = np.argsort(events_per_bin)
    return (
        scatter_edges, fluorescence_edges, scatter_values[order],
        fluorescence_values[order], events_per_bin[order],
    )


def event_plot(*, density, peaks, markers):
    """Show both marker populations and the scatter peaks used in this fit."""
    figure = canvas(width=866, height=267)
    rect = (0.12, 0.25, 0.84, 0.68)
    axis = axes(figure=figure, rect=rect, xlabel="SSC_1-H (a.u.)", ylabel="FL1-H (a.u.)")
    scatter_edges, fluorescence_edges, scatter_values, fluorescence_values, events_per_bin = density
    axis.set(xscale="log", yscale="log", xlim=(scatter_edges[0], scatter_edges[-1]),
             ylim=(fluorescence_edges[0], fluorescence_edges[-1]))
    scatter_ticks = [10, 30, 100, 300, 1000, 3000]
    axis.set_xticks(scatter_ticks, labels=[f"{tick * 1000:,}" for tick in scatter_ticks])
    axis.set_yticks([200, 1000, 10000, 100000], labels=["200", "1,000", "10,000", "100,000"])
    axis.minorticks_off()
    axis.scatter(
        scatter_values, fluorescence_values, c=events_per_bin,
        s=0.8, linewidths=0, cmap="jet", norm=LogNorm(vmin=1, vmax=events_per_bin[-1]),
    )
    axis.vlines(peaks * 1000, 135, 250, linewidth=2, color=INK)
    for diameter, height, position in [(140, 1600, (0.17, 0.68)), (380, 60500, (0.64, 0.62))]:
        axis.annotate(f"{diameter} nm marker", xy=(markers[diameter], height), xytext=position,
                      textcoords="axes fraction", fontsize=16, fontweight="bold", color=TEAL,
                      arrowprops={"arrowstyle": "->", "color": TEAL, "linewidth": 1.6})
    figure.text(0.96, 0.045, "Short ticks mark fitted peaks", ha="right", fontsize=13, color=MUTED)
    return figure


def optical_model(*, diameters, coupling):
    """Connect the side-scatter collection geometry to modeled bead power."""
    figure = canvas(width=866, height=267)
    axis = diagram(figure=figure, rect=(0.02, 0.05, 0.42, 0.88))
    caption(axis=axis, x=0.5, y=0.94, text="Side scatter · schematic", size=18, bold=True)
    for angle in range(-25, 211, 20):
        radians = np.deg2rad(angle)
        axis.plot([0.63, 0.63 + 0.20 * np.cos(radians)], [0.30, 0.30 + 0.26 * np.sin(radians)],
                  color="#BCD0D6", linewidth=1.1, zorder=0)
    axis.add_patch(Arc((0.63, 0.66), 0.32, 0.13, theta1=180, theta2=360, color=TEAL, linewidth=2.5))
    caption(axis=axis, x=0.64, y=0.78, text="Side-scatter detector", size=17)
    axis.add_patch(Polygon([(0.63, 0.29), (0.48, 0.68), (0.78, 0.68)], color="#C8E8E2"))
    axis.plot([0.48, 0.78], [0.68, 0.68], color=TEAL, linewidth=5)
    arrow(axis=axis, start=(0.10, 0.30), end=(0.59, 0.30), color=BLUE)
    caption(axis=axis, x=0.26, y=0.40, text="405 nm laser", size=16, color=BLUE)
    axis.scatter(0.63, 0.30, s=300, color=ORANGE, zorder=5)
    caption(axis=axis, x=0.63, y=0.15, text="Reference bead", size=19, color=ORANGE, bold=True)
    axis = axes(figure=figure, rect=(0.55, 0.24, 0.41, 0.65),
                xlabel="Bead diameter (nm)", ylabel="Modeled coupling (mW)")
    axis.set(yscale="log", ylim=(0.065, 15), xlim=(85, 1050))
    axis.set_xticks([200, 400, 600, 800, 1000])
    axis.set_yticks([0.1, 1, 10], labels=["0.1", "1", "10"])
    axis.minorticks_off()
    axis.plot(diameters, coupling, color=TEAL, linewidth=1.6, alpha=0.55)
    axis.scatter(diameters, coupling, s=55, color=TEAL, zorder=3)
    return figure


def scatter_axes(*, figure, rect, watts=False):
    """Use a consistent scatter-peak scale and explicit power units."""
    axis = axes(figure=figure, rect=rect, xlabel="SSC_1-H peak (a.u.)",
                ylabel="Estimated coupling (W)" if watts else "Modeled coupling (mW)")
    axis.set(xscale="log", yscale="log", xlim=(0.013, 3.4), ylim=(0.000035, 0.014) if watts else (0.035, 14))
    scatter_ticks = [0.02, 0.1, 0.3, 1]
    axis.set_xticks(scatter_ticks, labels=[f"{tick * 1e6:,.0f}" for tick in scatter_ticks])
    if watts:
        axis.set_yticks([0.0001, 0.001, 0.01], labels=["0.0001", "0.001", "0.01"])
    else:
        axis.set_yticks([0.1, 1, 10], labels=["0.1", "1", "10"])
    axis.minorticks_off()
    return axis


def reference_table(*, diameters, peaks, coupling):
    """Pair nominal diameters with measured peaks and modeled power."""
    figure = canvas(width=509, height=360)
    axis = diagram(figure=figure)
    columns = (0.18, 0.51, 0.83)
    for x, label in zip(columns, ("Size (nm)", "Peak (a.u.)", "Power (mW)")):
        caption(axis=axis, x=x, y=0.92, text=label, size=17, bold=True, color=TEAL)
    for index, (diameter, peak, power) in enumerate(zip(diameters, peaks, coupling)):
        y = 0.80 - index * 0.116
        if index % 2 == 0:
            axis.axhspan(y - 0.058, y + 0.058, color="#EAF5F3")
        for x, value in zip(columns, (str(diameter), f"{peak * 1e6:,.0f}", f"{power:.3f}")):
            caption(axis=axis, x=x, y=y, text=value, size=18)
    return figure


def response_fit(*, peaks, coupling, fit_x, fit_y):
    """Draw the detector fit over the measured range."""
    figure = canvas(width=866, height=267)
    axis = scatter_axes(figure=figure, rect=(0.11, 0.23, 0.85, 0.67))
    axis.plot(fit_x, fit_y, color=TEAL, linewidth=3, label="Detector response fit")
    axis.fill_between([peaks[0], peaks[-1]], 0.035, 14, color=TEAL, alpha=0.045)
    axis.vlines([peaks[0], peaks[-1]], 0.035, 14, color=MUTED, linestyle=":", linewidth=1.2)
    axis.text(0.93, 0.09, "Range of standards", transform=axis.transAxes, ha="right",
              color=MUTED, fontsize=15)
    axis.scatter(peaks, coupling, s=90, color=INK, edgecolor="white", linewidth=1,
                 zorder=3, label="Bead standards")
    axis.legend(loc="upper left", frameon=False, fontsize=15)
    return figure


def residuals(*, diameters, coupling, fitted_at_peaks):
    """Expose signed deviations that are hard to read on the fitted curve."""
    figure = canvas(width=509, height=360)
    axis = axes(figure=figure, rect=(0.15, 0.20, 0.80, 0.65), xlabel="Bead diameter (nm)",
                ylabel="Deviation from fit (%)")
    deviations = 100 * (coupling - fitted_at_peaks) / fitted_at_peaks
    position = np.arange(len(diameters))
    colors = [ORANGE if value < 0 else TEAL for value in deviations]
    axis.bar(position, deviations, color=colors, width=0.64)
    axis.axhline(0, color=INK, linewidth=1.5)
    axis.set_xticks(position, labels=diameters)
    axis.set_ylim(-43, 55)
    axis.set_yticks([-20, 0, 20, 40])
    for index, value in enumerate(deviations):
        axis.annotate(f"{value:+.0f}%", (index, value), xytext=(0, 5 if value > 0 else -5),
                      textcoords="offset points", ha="center", va="bottom" if value > 0 else "top",
                      fontweight="bold", color=colors[index], fontsize=15)
    figure.text(0.15, 0.90, "100 × (modeled − fitted) / fitted", fontsize=16, color=MUTED)
    return figure


def event_conversion(*, fit_x, fit_y):
    """Trace one illustrative detector reading through the saved fit."""
    figure = canvas(width=509, height=360)
    axis = scatter_axes(figure=figure, rect=(0.20, 0.19, 0.75, 0.69), watts=True)
    axis.set_xlabel("SSC_1-H (a.u.)")
    axis.plot(fit_x, fit_y, color=TEAL, linewidth=3)
    x = 1.0
    y = np.interp(x, fit_x, fit_y)
    arrow(axis=axis, start=(x, axis.get_ylim()[0]), end=(x, y), color=BLUE)
    arrow(axis=axis, start=(x, y), end=(axis.get_xlim()[0], y), color=ORANGE)
    axis.scatter(x, y, s=85, c=ORANGE, edgecolor="white", linewidth=1.4, zorder=5)
    axis.annotate(f"{y:.5f} W", (x, y), xytext=(-10, 10), textcoords="offset points",
                  ha="right", fontsize=17, weight="bold", color=ORANGE)
    figure.text(0.20, 0.92, "Illustrative event on the measured fit", fontsize=15, color=MUTED)
    return figure


def sample_sizing():
    """Distinguish instrument calibration from the sample-specific inversion."""
    figure = canvas(width=497, height=348)
    axis = diagram(figure=figure)
    for y, label in [(0.88, "Scatter signal (a.u.)"), (0.5, "Collected power (W)"),
                     (0.12, "Mie-equivalent diameter (nm)")]:
        axis.axhspan(y - 0.095, y + 0.095, xmin=0.04, xmax=0.96, color="#E1F3EE")
        caption(axis=axis, x=0.5, y=y, text=label, size=21, bold=True)
    for y, label in [(0.69, "Detector fit"), (0.31, "Sample Mie model")]:
        arrow(axis=axis, start=(0.23, y + 0.08), end=(0.23, y - 0.08), color=TEAL)
        caption(axis=axis, x=0.56, y=y, text=label, color=TEAL, size=18)
    return figure


def peak_review(*, events, peaks):
    """Overlay the fitted reference positions on the sample scatter histogram."""
    figure = canvas(width=509, height=360)
    axis = axes(figure=figure, rect=(0.19, 0.21, 0.75, 0.65),
                xlabel="SSC_1-H (a.u.)", ylabel="Events per bin")
    axis.hist(events["SSC_1-H"], bins=np.geomspace(10000, 4000000, 240), color=TEAL)
    axis.set(xscale="log", xlim=(10000, 4000000))
    axis.set_xticks([10000, 100000, 1000000], labels=["10,000", "100,000", "1,000,000"])
    axis.minorticks_off()
    for peak in peaks:
        axis.axvline(peak * 1e6, color=ORANGE, linewidth=1.6, linestyle="--")
    caption(axis=diagram(figure=figure), x=0.54, y=0.93, text="Dashed lines mark fitted peaks",
            size=17, color=ORANGE, bold=True)
    return figure


def references():
    """Contrast the sources of the reference values in the two workflows."""
    figure = canvas(width=497, height=348)
    axis = diagram(figure=figure)
    for y, title, origin, reference, color in (
        (0.68, "Scatter", "Bead size\n+ optics", "Modeled\ncoupling (W)", TEAL),
        (0.25, "Fluorescence", "APC bead\nstandard", "Assigned\nbrightness (MESF)", ORANGE),
    ):
        caption(axis=axis, x=0.08, y=y + 0.18, text=title, size=23, color=color, bold=True, align="left")
        caption(axis=axis, x=0.08, y=y, text=origin, size=20, align="left")
        arrow(axis=axis, start=(0.39, y), end=(0.51, y), color=color)
        caption(axis=axis, x=0.53, y=y, text=reference, size=18, color=color, bold=True, align="left")
    axis.plot([0.08, 0.92], [0.47, 0.47], color=GRID, linewidth=1.5)
    return figure


def apc_pair(*, figures):
    """Highlight APC peak 2 on the recorded histogram and fitted MESF curve."""
    figure = canvas(width=866, height=267)
    signal = figures[0]["data"][0]
    standards, fit = figures[1]["data"]
    peak_x = 10 ** series(trace=standards, key="x") / 1e3
    mesf = 10 ** series(trace=standards, key="y")
    peak_index = 1
    assert round(peak_x[peak_index] * 1e3) == 246973 and round(mesf[peak_index]) == 7174
    axis = axes(figure=figure, rect=(0.09, 0.22, 0.37, 0.64),
                xlabel="638DRed(Peak) (a.u.)", ylabel="Events per bin")
    trace_x = series(trace=signal, key="x") / 1e3
    trace_y = series(trace=signal, key="y")
    axis.plot(trace_x, trace_y, color=TEAL, linewidth=1.9)
    axis.axvline(peak_x[peak_index], color=ORANGE, linewidth=2.4)
    axis.set(xscale="log", xlim=(30, 1900), ylim=(0, 255))
    fluorescence_ticks = [50, 250, 1000]
    fluorescence_labels = [f"{tick * 1000:,}" for tick in fluorescence_ticks]
    axis.set_xticks(fluorescence_ticks, labels=fluorescence_labels)
    axis.minorticks_off()
    axis.annotate("Peak 2", xy=(peak_x[peak_index], 140), xytext=(0.17, 0.83),
                  textcoords="axes fraction", fontsize=18, weight="bold", color=ORANGE,
                  arrowprops={"arrowstyle": "->", "color": ORANGE, "linewidth": 1.8})
    axis = axes(figure=figure, rect=(0.57, 0.22, 0.39, 0.64),
                xlabel="638DRed(Peak) (a.u.)", ylabel="Brightness (MESF)")
    axis.set(xscale="log", yscale="log", xlim=(36, 1900), ylim=(650, 70000))
    axis.set_xticks(fluorescence_ticks, labels=fluorescence_labels)
    axis.set_yticks([1000, 10000, 50000], labels=["1,000", "10,000", "50,000"])
    axis.minorticks_off()
    axis.plot(10 ** series(trace=fit, key="x") / 1e3, 10 ** series(trace=fit, key="y"),
              linewidth=2.7, color=TEAL)
    axis.scatter(peak_x, mesf, s=75, color=INK, edgecolor="white", zorder=3)
    axis.scatter(peak_x[peak_index], mesf[peak_index], s=125, color=ORANGE,
                 edgecolor="white", zorder=4)
    axis.annotate("7,174 MESF", (peak_x[peak_index], mesf[peak_index]), xytext=(12, -20),
                  textcoords="offset points", color=ORANGE, fontsize=17, weight="bold")
    return figure


def coverage(*, peaks):
    """Mark the measured scatter range on a logarithmic scale."""
    figure = canvas(width=509, height=360)
    axis = diagram(figure=figure)
    positions = 0.13 + 0.74 * np.log(peaks / peaks.min()) / np.log(peaks.max() / peaks.min())
    caption(axis=axis, x=0.5, y=0.87, text="CytoFLEX S · SSC_1-H", size=21, bold=True)
    axis.axvspan(positions[0], positions[-1], 0.39, 0.69, color="#E1F3EE")
    axis.plot([0.04, 0.96], [0.46, 0.46], color=MUTED, linestyle="--")
    axis.plot(positions, np.full_like(positions, 0.46), color=TEAL, linewidth=3)
    axis.scatter(positions, np.full_like(positions, 0.46), color=INK, s=80, zorder=3)
    example_position = np.interp(0, np.log(peaks), positions)
    axis.annotate("1,000,000 a.u.", xy=(example_position, 0.46), xytext=(0.60, 0.22),
                  arrowprops={"arrowstyle": "->", "color": BLUE, "linewidth": 1.8},
                  fontsize=16, color=BLUE, ha="center", weight="bold")
    caption(axis=axis, x=0.5, y=0.60, text="Seven measured peaks", color=TEAL, bold=True)
    for x, value in zip(positions[[0, -1]], peaks[[0, -1]]):
        caption(axis=axis, x=x, y=0.32, text=f"{value * 1e6:,.0f}", size=16, bold=True)
    caption(axis=axis, x=0.5, y=0.095, text="Scatter pulse height (a.u.)", size=17)
    return figure


def main():
    """Render the deck's figures as high-resolution PNGs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    output = parser.parse_args().output_directory
    output.mkdir(parents=True, exist_ok=True)
    plt.switch_backend("Agg")
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK,
                         "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})
    raw_scatter, response = json.loads((VALIDATION / SCATTERING).read_text())
    apc = json.loads((VALIDATION / FLUORESCENCE).read_text())
    mix_diameters = json.loads(ROSETTA_PRESET.read_text())["particle_diameters_nm"]
    standards, fit = response["data"]
    diameters = [int(label.split()[0]) for label in standards["text"]]
    peaks = series(trace=standards, key="x") / 1e6
    coupling = series(trace=standards, key="y") * 1e3
    fit_x = series(trace=fit, key="x") / 1e6
    fit_y = series(trace=fit, key="y")
    markers = {
        diameter: next(10 ** annotation["x"] / 1e3 for annotation in raw_scatter["layout"]["annotations"]
                       if annotation["text"] == f"{diameter} nm")
        for diameter in FLUORESCENT_MARKERS_NM
    }
    with FCSFile(file_path=ROSETTA_RECORDING) as recording:
        events = recording.columns_copy(["SSC_1-H", "FL1-H"])
    density = event_density(events=events)
    figures = {
        1: cover_art(peaks=peaks, coupling=coupling),
        2: overview(peaks=peaks, coupling=coupling, fit_x=fit_x, fit_y=fit_y * 1e3),
        3: comparison(),
        4: rosetta_mix(mix_diameters=mix_diameters, fitted_diameters=diameters),
        5: event_plot(density=density, peaks=peaks, markers=markers),
        6: optical_model(diameters=diameters, coupling=coupling),
        7: reference_table(diameters=diameters, peaks=peaks, coupling=coupling),
        8: response_fit(peaks=peaks, coupling=coupling, fit_x=fit_x, fit_y=fit_y * 1e3),
        9: residuals(diameters=diameters, coupling=coupling,
                     fitted_at_peaks=np.interp(peaks, fit_x, fit_y) * 1e3),
        10: event_conversion(fit_x=fit_x, fit_y=fit_y),
        11: sample_sizing(),
        12: references(),
        13: apc_pair(figures=apc),
        14: coverage(peaks=peaks),
        15: peak_review(events=events, peaks=peaks),
    }
    for slide, figure in figures.items():
        figure.savefig(output / f"SPIE-slide-{slide:02}.png", dpi=250)
        plt.close(figure)


if __name__ == "__main__":
    main()
