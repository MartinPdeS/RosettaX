import dash
import dash_bootstrap_components as dbc
import importlib.metadata
import json
import logging
import re
import time
from dash import dcc, html
from RosettaX import __version__
from RosettaX.utils import ui_forms, usage_metrics
from urllib import error, request
from urllib.parse import quote

logger = logging.getLogger(__name__)
LATEST_GITHUB_TAG_API_URL = (
    "https://api.github.com/repos/MartinPdeS/RosettaX/tags?per_page=1"
)
GITHUB_TAG_REQUEST_TIMEOUT_SECONDS = 2.0
GITHUB_TAG_CACHE_TTL_SECONDS = 300.0

_cached_github_tag_label: str | None = None
_cached_github_tag_expires_at = 0.0


def resolve_software_version_label() -> str:
    """Show the installed version, with a fallback for source and bundled runs."""
    try:
        installed_version = importlib.metadata.version("RosettaX")
    except importlib.metadata.PackageNotFoundError:
        installed_version = None

    for version in (installed_version, __version__):
        if not isinstance(version, str):
            continue
        version = version.strip().removeprefix("v")
        release = re.match(r"^(\d+(?:\.\d+)*)", version)
        if release and any(int(part) for part in release.group(1).split(".")):
            return f"v{version}"
    return "Unavailable"


def _fetch_latest_github_tag_label() -> str | None:
    request_headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "RosettaX",
    }
    github_request = request.Request(
        LATEST_GITHUB_TAG_API_URL,
        headers=request_headers,
    )

    try:
        with request.urlopen(
            github_request,
            timeout=GITHUB_TAG_REQUEST_TIMEOUT_SECONDS,
        ) as response:
            payload = json.load(response)
    except (error.URLError, error.HTTPError, OSError, TimeoutError, ValueError) as exc:
        logger.debug(
            "Failed to fetch latest GitHub tag from %s: %s",
            LATEST_GITHUB_TAG_API_URL,
            exc,
        )
        return None

    if not isinstance(payload, list) or not payload:
        logger.debug(
            "GitHub tag payload was empty or invalid: %r",
            payload,
        )
        return None

    latest_tag_name = str(payload[0].get("name", "")).strip()

    if not latest_tag_name:
        logger.debug(
            "Latest GitHub tag payload did not include a tag name: %r", payload[0]
        )
        return None

    if latest_tag_name.lower().startswith("v"):
        return latest_tag_name

    return f"v{latest_tag_name}"


def resolve_latest_github_tag_label() -> str:
    global _cached_github_tag_label
    global _cached_github_tag_expires_at

    current_time = time.monotonic()

    if (
        _cached_github_tag_label is not None
        and current_time < _cached_github_tag_expires_at
    ):
        return _cached_github_tag_label

    fetched_label = _fetch_latest_github_tag_label()

    if fetched_label is not None:
        _cached_github_tag_label = fetched_label
        _cached_github_tag_expires_at = current_time + GITHUB_TAG_CACHE_TTL_SECONDS
        return fetched_label

    _cached_github_tag_expires_at = current_time + GITHUB_TAG_CACHE_TTL_SECONDS

    if _cached_github_tag_label is not None:
        return _cached_github_tag_label

    try:
        local_version = importlib.metadata.version("RosettaX")
        return (
            f"v{local_version}" if not local_version.startswith("v") else local_version
        )
    except importlib.metadata.PackageNotFoundError:
        return "Unavailable"


_HOME_ICONS = {
    "views": '<path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="2.5"/>',
    "citation": '<path d="M12 6C9 4 6 4 3 5v13c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1Zm0 0v13"/>',
    "lab": '<path d="M3 22h18M10 22v-4m-3 0h8a5 5 0 0 0 2-9m-3 5-5-5 5-5 5 5-5 5Zm1-9 2-2 3 3-2 2M7 15h5"/>',
    "install": '<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
}


def _home_icon(*, name: str) -> html.Span:
    """Return a decorative icon that follows the link or metric color."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="black" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        f"{_HOME_ICONS[name]}</svg>"
    )
    return html.Span(
        className="home-small-icon",
        style={"--home-icon-mask": f'url("data:image/svg+xml,{quote(svg)}")'},
        **{"aria-hidden": "true"},
    )


class HomePage:
    """
    Home page for RosettaX.

    Responsibilities
    ----------------
    - Present RosettaX in one clear message.
    - Help users choose one of the main workflows.
    - Keep support and external resource links secondary.
    - Avoid help content that belongs on the help page.
    """

    def __init__(self) -> None:
        self.page_name = "home"

        self.github_url = "https://github.com/MartinPdeS/RosettaX"
        self.pypi_url = "https://pypi.org/project/RosettaX/"
        self.anaconda_url = (
            "https://anaconda.org/channels/MartinPdeS/packages/Rosettax/overview"
        )
        self.documentation_url = "/documentation"
        self.install_local_release_url = "/documentation/install-local"
        self.support_url = "https://github.com/sponsors/MartinPdeS"
        self.lab_url = "https://www.vesiclecenter.com/"
        self.contact_email = "martin.poinsinet.de.sivry@gmail.com"
        self.citation_url = "/citation"
        self.zenodo_badge_url = "https://zenodo.org/badge/1087203577.svg"

    def _id(
        self,
        name: str,
    ) -> str:
        return f"{self.page_name}-{name}"

    def layout(
        self,
        **_kwargs,
    ) -> dbc.Container:
        try:
            metrics = usage_metrics.record_home_page_visit()
        except Exception:
            logger.exception("Failed to record home page visit metric.")
            metrics = usage_metrics.load_usage_metrics()

        return dbc.Container(
            [
                self._hero_section(metrics=metrics),
                self._workflow_shortcuts(),
                self._resource_links(),
            ],
            fluid=True,
            className="home-page",
        )

    def _github_tag_widget(self) -> html.Div:
        """Display the running version inside the home banner."""
        return html.Div(
            [html.Span("RosettaX"), html.Strong(resolve_software_version_label())],
            className="home-hero-version",
        )

    def _hero_section(self, *, metrics: usage_metrics.UsageMetrics) -> html.Section:
        """Introduce the application and place project actions inside the banner."""
        return html.Section(
            [
                html.Div(
                    html.Div(
                        [
                            self._github_tag_widget(),
                            html.H1(
                                ["Flow cytometry ", html.Span("calibration")],
                                id=self._id("title"),
                                className="home-hero-title",
                            ),
                            html.P(
                                "Calibrate fluorescence and scattering from bead measurements, then apply the results to your FCS files.",
                                className="home-hero-description",
                            ),
                            html.Div(
                                [
                                    dcc.Link(
                                        ["Apply calibration", html.Span("→", **{"aria-hidden": "true"})],
                                        href="/calibrate",
                                        refresh=False,
                                        className="home-hero-link",
                                    ),
                                    dcc.Link("View guides", href=self.documentation_url, refresh=False, className="home-hero-guide"),
                                ],
                                className="home-hero-actions",
                            ),
                        ],
                        className="home-hero-copy",
                    ),
                    className="home-hero-main",
                ),
                self._support_strip(metrics=metrics),
            ],
            className="home-hero",
            **{"aria-labelledby": self._id("title")},
        )

    def _support_strip(self, *, metrics: usage_metrics.UsageMetrics) -> html.Div:
        """Show tracked home page views beside the project support links."""
        return html.Div(
            [
                html.Div(
                    [
                        _home_icon(name="views"),
                        html.Strong(f"{metrics.home_page_visit_count:,}", className="home-view-count"),
                        html.Span("Home page views"),
                    ],
                    className="home-view-metric",
                ),
                self._support_actions(),
            ],
            className="home-support-strip",
        )

    def _support_actions(self) -> html.Div:
        return html.Div(
            [
                html.A(
                    [
                        html.Span(
                            "♥",
                            className="home-support-icon",
                            **{"aria-hidden": "true"},
                        ),
                        html.Span("Support Developer", className="home-support-label"),
                        html.Span(
                            "↗",
                            className="home-support-arrow",
                            **{"aria-hidden": "true"},
                        ),
                    ],
                    id=self._id("support-developer"),
                    href=self.support_url,
                    target="_blank",
                    rel="noopener noreferrer",
                    className="home-support-button",
                ),
                html.A(
                    [
                        html.Span(
                            "☆",
                            className="home-support-icon",
                            **{"aria-hidden": "true"},
                        ),
                        html.Span(
                            "Star on GitHub", className="home-support-label"
                        ),
                        html.Span(
                            "↗",
                            className="home-support-arrow",
                            **{"aria-hidden": "true"},
                        ),
                    ],
                    id=self._id("star-repository"),
                    href=self.github_url,
                    target="_blank",
                    rel="noopener noreferrer",
                    className="home-support-button home-star-button",
                ),
            ],
            className="home-support-actions",
        )

    def _workflow_shortcuts(self) -> html.Nav:
        """Show calibration methods and file tools without nested menus."""
        methods = (
            ("Fluorescence", "/fluorescence", "Match bead peaks to reference intensities such as MESF."),
            ("Scattering", "/scattering", "Relate scatter signals to modeled or tabulated standards."),
            ("Cross-calibration", "/cross-calibration", "Transfer a calibration between measurements."),
        )
        file_tools = (
            ("FCS Inspector", "/fcs-inspector"),
            ("Visualize data", "/visualization"),
            ("Gating", "/fcs-gating"),
            ("Slice FCS files", "/fcs-slicer"),
            ("Merge FCS files", "/fcs-merge"),
        )
        return html.Nav(
            [
                html.Div([
                    html.H2("Build a calibration"),
                    html.A("Explore a fluorescence fit ↗", href="/studio/fluorescence"),
                ], className="studio-heading"),
                html.Div([
                    dcc.Link([
                        html.Span(className="studio-illustration", **{"aria-hidden": "true"}),
                        html.Strong([title, html.Span("→", **{"aria-hidden": "true"})]),
                        html.Span(description),
                    ], href=href, refresh=False, className="studio-method")
                    for title, href, description in methods
                ], className="studio-methods"),
                html.Div([
                    html.Section([
                        html.H2("FCS tools"),
                        *[dcc.Link(label, href=href, refresh=href == "/fcs-gating") for label, href in file_tools],
                    ]),
                    html.Section([
                        html.H2("Sample files & tutorials"),
                        dcc.Link("Sample files", href="/sample-files", refresh=False),
                        dcc.Link("Tutorials", href="/tutorials", refresh=False),
                    ]),
                ], className="studio-tools"),
            ],
            className="studio-launcher",
            **{"aria-label": "Workflow shortcuts"},
        )

    def _resource_links(self) -> html.Nav:
        """Link to the citation, lab, and local installation instructions."""
        return html.Nav(
            [
                dcc.Link([_home_icon(name="citation"), "Cite RosettaX"], href=self.citation_url, refresh=False),
                html.A(
                    [_home_icon(name="lab"), "Amsterdam Vesicle Center"],
                    href=self.lab_url,
                    target="_blank",
                    rel="noopener noreferrer",
                ),
                dcc.Link([_home_icon(name="install"), "Install locally"], href=self.install_local_release_url, refresh=False),
            ],
            className="home-resource-links",
            **{"aria-label": "Project resources"},
        )

    def _secondary_actions_card(self) -> dbc.Card:
        card = dbc.Card(
            [
                dbc.CardHeader(
                    [
                        html.Div(
                            "Project resources",
                            style={
                                "fontWeight": "750",
                                "fontSize": "1.02rem",
                            },
                        ),
                        html.Div(
                            "Documentation, source code, package links, and project support.",
                            style={
                                "fontSize": "0.86rem",
                                "opacity": 0.76,
                                "marginTop": "3px",
                            },
                        ),
                    ]
                ),
                dbc.CardBody(
                    [
                        dbc.Row(
                            [
                                dbc.Col(
                                    self._resource_button(
                                        label="Documentation",
                                        href=self.documentation_url,
                                        color="primary",
                                        outline=False,
                                        target="_self",
                                    ),
                                    md=3,
                                ),
                                dbc.Col(
                                    self._resource_button(
                                        label="GitHub",
                                        href=self.github_url,
                                        color="dark",
                                        outline=True,
                                        target="_blank",
                                    ),
                                    md=2,
                                ),
                                dbc.Col(
                                    self._resource_button(
                                        label="PyPI",
                                        href=self.pypi_url,
                                        color="secondary",
                                        outline=True,
                                        target="_blank",
                                    ),
                                    md=2,
                                ),
                                dbc.Col(
                                    self._resource_button(
                                        label="Anaconda",
                                        href=self.anaconda_url,
                                        color="secondary",
                                        outline=True,
                                        target="_blank",
                                    ),
                                    md=2,
                                ),
                                dbc.Col(
                                    self._resource_button(
                                        label="Support Developer",
                                        href=self.support_url,
                                        color="warning",
                                        outline=False,
                                        target="_blank",
                                    ),
                                    md=2,
                                ),
                            ],
                            className="g-2",
                        ),
                        html.Div(
                            [
                                html.Span(
                                    "Contact: ",
                                    style={
                                        "fontWeight": "600",
                                    },
                                ),
                                html.A(
                                    self.contact_email,
                                    href=f"mailto:{self.contact_email}",
                                    id=self._id("email-link"),
                                ),
                            ],
                            style={
                                "fontSize": "0.86rem",
                                "opacity": 0.75,
                                "marginTop": "12px",
                            },
                        ),
                    ],
                    style={
                        "padding": "16px",
                    },
                ),
            ]
        )

        return ui_forms.apply_workflow_section_card_style(
            card=card,
            header_font_weight="750",
            header_font_size="1.02rem",
        )

    def _resource_button(
        self,
        *,
        label: str,
        href: str,
        color: str,
        outline: bool,
        target: str,
    ) -> dbc.Button:
        return dbc.Button(
            label,
            href=href,
            color=color,
            outline=outline,
            target=target,
            rel="noopener noreferrer",
            style={
                "width": "100%",
            },
        )

    def _footer_links(self) -> html.Div:
        return html.Div(
            "RosettaX is an open source scientific calibration tool for flow cytometry.",
            style={
                "fontSize": "0.82rem",
                "opacity": 0.62,
                "textAlign": "center",
                "paddingTop": "4px",
            },
        )


_page = HomePage()
layout = _page.layout

dash.register_page(
    __name__,
    path="/",
    redirect_from=["/home"],
    name="RosettaX - Amsterdam Vesicle Center",
    order=0,
    layout=layout,
)
