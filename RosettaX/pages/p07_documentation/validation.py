"""Recording tables and per-case plots for the local calibration validation guide."""

import csv
import dash_bootstrap_components as dbc
import json
from .components import build_documentation_container, build_documentation_guide_header
from dash import dcc, html
from RosettaX.utils.directories import asset_directory
from RosettaX.workflow.validation_recordings import validation_case_slug

VALIDATION_PATH = "/documentation/validation"
DIRECTORY = asset_directory / "validation"
WORKFLOWS = ("fluorescence", "scattering")


def recording_rows(*, workflow: str) -> list[dict[str, str]]:
    """Read a packaged report in the order of its Markdown table."""
    with (DIRECTORY / f"{workflow}.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def validation_layout(*, workflow: str = "", **_kwargs) -> dbc.Container:
    """Show the selected workflow table or links to both validation pages."""
    if workflow not in WORKFLOWS:
        return build_documentation_container([
            html.H1("Calibration validation", className="rosettax-page-banner"),
            dcc.Link("← Documentation", href="/documentation", className="rosettax-docs-back"),
            html.Ul([html.Li(dcc.Link(f"{name.title()} validation", href=f"{VALIDATION_PATH}/{name}")) for name in WORKFLOWS]),
        ])
    rows = recording_rows(workflow=workflow)
    columns = [name for name in rows[0] if name != "Status"]
    return build_documentation_container([
        build_documentation_guide_header(
            hero_id=f"documentation-validation-{workflow}",
            title=f"{workflow.title()} validation",
            description="Select View plots to inspect the events and any available fit for a recording.",
            related=[("Calibration guide", f"/documentation/{workflow}"), ("Regression models", "/documentation/regression-models")],
        ),
        dbc.Table(
            [
                html.Thead(html.Tr([html.Th("Status"), html.Th("Plots"), *[html.Th(name) for name in columns]])),
                html.Tbody(
                    [
                        html.Tr(
                            [
                                html.Td(row["Status"]),
                                html.Td(
                                    dcc.Link(
                                        "View plots",
                                        href=f"{VALIDATION_PATH}/{workflow}/{validation_case_slug(row=row)}",
                                        className="btn btn-outline-primary btn-sm text-nowrap",
                                    )
                                ),
                                *[html.Td(row[name]) for name in columns],
                            ],
                            className=f"validation-{row['Status'].lower()}",
                        )
                        for row in rows
                    ]
                ),
            ],
            responsive=True,
            className="rosettax-docs-table validation-table",
        ),
    ])


def validation_detail_layout(*, workflow: str = "", case: str = "", **_kwargs) -> dbc.Container:
    """Show measured events and the available calibration fit for a validated report row."""
    if workflow not in WORKFLOWS:
        return build_documentation_container([dcc.Link("Calibration validation", href=VALIDATION_PATH), html.H1("Validation recording unavailable")])
    back = dcc.Link(f"Back to {workflow} validation", href=f"{VALIDATION_PATH}/{workflow}")
    rows = recording_rows(workflow=workflow)
    row = next((record for record in rows if validation_case_slug(row=record) == case), None)
    if row is None:
        return build_documentation_container([back, html.H1("Validation recording unavailable")])
    figures = json.loads((DIRECTORY / f"{workflow}-{validation_case_slug(row=row)}.json").read_text())
    sections = [html.H1(row["Recording"], className="rosettax-page-banner"), back]
    if workflow == "fluorescence":
        sections.append(
            html.P(f"{row['Detector']} · {row['Status']} · Peaks found / expected: {row['Found / expected']}")
        )
    else:
        sections.append(
            html.P(f"{row['Model']} · {row['Status']} · Assigned sizes (nm): {row['Sizes (nm)']}")
        )
    sections.append(
        html.P(
            "Rosetta analyzes up to 100,000 events. Color shows event density. The plot displays up to "
            "5,000 events with the gates and peak guides from this recording."
            if workflow == "scattering" else
            "Automatic 1D shows the detector intensity histogram from up to 100,000 events. Vertical markers indicate detected peaks."
        )
    )
    for index, figure in enumerate(figures):
        if workflow == "fluorescence":
            sections.append(html.H2("Automatic 1D peak detection" if index == 0 else f"MESF calibration · R² {row['Fitted R²']}"))
        sections.append(dcc.Graph(
            figure=figure, config={"responsive": True, "displaylogo": False},
            style={"height": "clamp(320px, 65vh, 760px)"},
        ))
    if len(figures) == 1:
        sections.append(html.P("No calibration fit was reported for this comparison."))
    if row["Notes"]:
        sections.append(html.P(row["Notes"]))
    return build_documentation_container(sections)
