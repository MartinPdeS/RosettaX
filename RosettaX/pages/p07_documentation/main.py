import dash
import dash_bootstrap_components as dbc
from .components import build_documentation_container
from .guides import GUIDES, guide_layout
from .validation import (
    VALIDATION_PATH,
    WORKFLOWS,
    validation_detail_layout,
    validation_layout,
)
from dash import dcc, html
from functools import partial

DOCUMENTATION_TOPICS = (
    ("Calibration guides", tuple(
        (GUIDES[slug].title, f"/documentation/{slug}", GUIDES[slug].summary)
        for slug in ("fluorescence", "scattering", "apply")
    )),
    ("Getting started", (
        ("Install RosettaX", "/documentation/install-local", "Run a local copy on your computer."),
        ("Tutorials", "/tutorials", "Follow a guided workflow."),
        ("Sample files", "/sample-files", "Download bead recordings to practice with."),
    )),
    ("Instruments and optics", (
        ("Supported cytometers & 3D geometry", "/documentation/supported-cytometers", "Rotate detector presets and check channel names."),
        ("System model and optics", "/documentation/system-model", "Review illumination and angular collection."),
        ("Refractive index", "/documentation/refractive-index", "Look up particle and medium properties."),
    )),
    ("Peaks and calibration models", (
        ("Peak identification", "/documentation/peak-scripts", "Compare automatic scripts and Rosetta assignments."),
        ("Regression models", "/documentation/regression-models", "Review fit equations and assumptions."),
        ("Application checks", "/documentation/apply-checks", "Check channel compatibility and sizing limits."),
    )),
    ("Files and reports", (
        (GUIDES["fcs-tools"].title, "/documentation/fcs-tools", GUIDES["fcs-tools"].summary),
        ("Calibration file format", "/documentation/calibration-payload", "Find saved coefficients and metadata in JSON."),
        ("Reports and provenance", "/documentation/reports", "Trace exported results to their settings."),
    )),
    ("Validation and support", (
        ("Fluorescence validation", f"{VALIDATION_PATH}/fluorescence", "Compare peak counts and MESF fits by recording."),
        ("Scattering validation", f"{VALIDATION_PATH}/scattering", "Inspect bead sizes and fits across instruments."),
        ("Troubleshooting", "/help", "Resolve upload, peak, fit and export problems."),
    )),
)


class DocumentationPage:
    """Index of the RosettaX technical guides."""

    def __init__(self) -> None:
        self.page_name = "documentation"

    def _id(self, name: str) -> str:
        return f"{self.page_name}-{name}"

    def layout(self, **_kwargs) -> dbc.Container:
        """Build the documentation index with guides grouped by topic."""
        return build_documentation_container(
            [
                html.Header([
                    html.H1("Documentation", id=self._id("hero")),
                    html.Label("Search guides", htmlFor=self._id("search"), className="visually-hidden"),
                    dbc.Input(id=self._id("search"), type="search", placeholder="Search guides, methods and tools…"),
                ], className="rosettax-docs-intro rosettax-docs-heading rosettax-page-banner"),
                html.Div(id=self._id("matches"), role="status", className="rosettax-docs-matches"),
                html.Nav(
                    [
                        html.Section(
                            [
                                html.H2(topic),
                                html.Ul(
                                    [
                                        html.Li(
                                            dcc.Link(
                                                [
                                                    html.Span(title, className="rosettax-docs-link-title"),
                                                    html.Span(description, className="rosettax-docs-link-description"),
                                                    html.Span("→", className="rosettax-docs-link-arrow", **{"aria-hidden": "true"}),
                                                ],
                                                href=href,
                                            )
                                        )
                                        for title, href, description in guides
                                    ]
                                ),
                            ]
                        )
                        for topic, guides in DOCUMENTATION_TOPICS
                    ],
                    className="rosettax-docs-topics",
                    **{"aria-label": "Documentation topics"},
                ),
            ],
            class_name="rosettax-docs-index",
        )


_page = DocumentationPage()
layout = _page.layout


dash.register_page(
    __name__,
    path="/documentation",
    name="Documentation",
    order=5,
    layout=layout,
)

for slug, guide in GUIDES.items():
    dash.register_page(
        f"{__name__}.{slug}",
        path=f"/documentation/{slug}",
        name=guide.title,
        layout=partial(guide_layout, slug=slug),
    )

dash.register_page(
    f"{__name__}.validation",
    path=VALIDATION_PATH,
    name="Calibration validation",
    layout=validation_layout,
)

for workflow in WORKFLOWS:
    dash.register_page(
        f"{__name__}.validation_{workflow}",
        path=f"{VALIDATION_PATH}/{workflow}",
        name=f"{workflow.title()} validation",
        layout=partial(validation_layout, workflow=workflow),
    )

dash.register_page(
    f"{__name__}.validation_detail",
    path_template=f"{VALIDATION_PATH}/<workflow>/<case>",
    name="Validation recording plots",
    layout=validation_detail_layout,
)
