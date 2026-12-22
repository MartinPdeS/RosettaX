"""Task guides shared by the documentation index and individual guide pages."""

import dash_bootstrap_components as dbc
from .components import build_documentation_container, build_documentation_guide_header
from dash import dcc, html
from typing import NamedTuple


class Guide(NamedTuple):
    """Describe a task, its ordered steps and links to supporting evidence."""

    title: str
    summary: str
    action: tuple[str, str]
    steps: tuple[tuple[str, str], ...]
    related: tuple[tuple[str, str], ...]


GUIDES = {
    "fluorescence": Guide(
        "Calibrate fluorescence",
        "Map bead peaks to reference units such as MESF.",
        ("Open fluorescence", "/fluorescence"),
        (
            ("Choose the channel", "Upload the bead FCS file. Match the fluorescence channel to the dye and the measurement used for your samples. Check whether the channel records area or height."),
            ("Identify the populations", "Run peak detection. Compare the markers with the histogram and the expected bead populations. If two peaks overlap, review the events before assigning either reference."),
            ("Pair peaks with standards", "Enter the reference value for each population from the bead lot sheet. Check the units and pairing row by row. The log–log fit requires positive values on both axes."),
            ("Review and save", "Create the calibration. Look for individual points that deviate from the fitted curve, even when R² is high. Confirm the output channel and units before saving the calibration JSON."),
        ),
        (("Peak identification", "/documentation/peak-scripts"), ("Fluorescence validation", "/documentation/validation/fluorescence"), ("Apply calibration", "/documentation/apply")),
    ),
    "scattering": Guide(
        "Calibrate scattering",
        "Relate measured peaks to modeled Mie coupling.",
        ("Open scattering", "/scattering"),
        (
            ("Check the recording", "Upload the bead FCS file and review data quality. Select the scatter channel used for your samples. Check the instrument and acquisition settings before continuing."),
            ("Verify bead assignments", "Run peak detection. For Rosetta, open Rosetta details and compare the evidence with the assigned diameters. Check each population against the bead standards."),
            ("Compute coupling", "In Setup, confirm the brand, model and detector. Verify bead diameters in nm and the particle and medium refractive indices. Select Compute coupling, then open Results."),
            ("Read the two axes", "Diameter is on the horizontal axis. Read modeled coupling in watts on the left and measured peak position on the right. Error bars, when available, describe measured peak uncertainty. The two scales are independent."),
            ("Review and save", "Create the calibration and inspect the zero-intercept fit. Recheck any outlying standard before saving the JSON. You choose the target particle model when applying this calibration."),
        ),
        (("3D detector geometry", "/documentation/supported-cytometers"), ("Scattering validation", "/documentation/validation/scattering"), ("Apply calibration", "/documentation/apply")),
    ),
    "apply": Guide(
        "Apply a calibration",
        "Convert sample FCS files with a saved JSON.",
        ("Open Apply calibration", "/calibrate"),
        (
            ("Select the calibration", "Load the JSON and check its source channel, instrument settings and output units against the sample acquisition."),
            ("Preview the files", "Upload the experimental FCS files. Check that the source channel is present in every file. Inspect the histogram for signals outside the calibrated range."),
            ("For scattering, check the target", "Choose a particle model and inspect its Mie relation. A signal can correspond to several diameters. Review the selected branch and any extrapolation before interpreting sizes."),
            ("Export and verify", "Choose the output channels and run Apply and export. Inspect the calibrated columns in one output file and keep the PDF report with the export and calibration JSON."),
        ),
        (("Compatibility checks", "/documentation/apply-checks"), ("Reports", "/documentation/reports"), ("FCS tools", "/documentation/fcs-tools")),
    ),
    "fcs-tools": Guide(
        "Inspect and prepare FCS files",
        "Check metadata, plot events, slice or merge files.",
        ("Open FCS Inspector", "/fcs-inspector"),
        (
            ("Inspect the recording", "Check instrument metadata and detector names in FCS Inspector. Confirm the channel and measurement type before comparing acquisitions."),
            ("Plot events", "Use Visualize data to inspect distributions and compare channels. Look for clipped signals or poorly separated populations before fitting."),
            ("Select events", "In Gating, drag a rectangle or histogram range, or click around a population and finish the polygon. Biexponential axes show negative and positive signals using a symmetric scale with cofactor 150. Log axes exclude nonpositive values even when inverted. Select multiple recordings to apply one gate to their shared channels. Switch the preview to review each file and download the nonempty selections as separate FCS files in one ZIP. Save the gate as JSON for reuse. Reuse gates only with matching channels, units and instrument settings."),
            ("Keep selected channels", "Use Slice FCS files to select columns. If a removed channel appears in the spillover matrix, keep it or explicitly omit spillover metadata. Preserve the original FCS files."),
            ("Combine compatible acquisitions", "Use Merge FCS files for acquisitions with matching settings and FCS revisions. Verify the input order and detector compatibility. Keep run-specific metadata with the original files."),
        ),
        (("Visualize data", "/visualization"), ("Gating", "/fcs-gating"), ("Slice files", "/fcs-slicer"), ("Merge files", "/fcs-merge")),
    ),
}


def guide_layout(*, slug: str, **_kwargs) -> dbc.Container:
    """Render the steps and reference links for a registered guide slug."""
    guide = GUIDES[slug]
    label, href = guide.action
    return build_documentation_container([
        build_documentation_guide_header(
            hero_id=f"documentation-{slug}",
            title=guide.title,
            description=guide.summary,
            related=list(guide.related),
        ),
        html.Ol([
            html.Li([html.H2(title), html.P(detail)]) for title, detail in guide.steps
        ], className="rosettax-docs-steps"),
        dcc.Link(label, href=href, className="btn btn-primary"),
    ], class_name="rosettax-docs-guide")
