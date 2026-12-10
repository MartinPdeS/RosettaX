
import dash
import dash_bootstrap_components as dbc
import logging
from .ids import SIDEBAR_NAVIGATION_ID
from dash import dcc, html
from RosettaX.utils import styling
from RosettaX.utils.browser_profiles import (
    BROWSER_PROFILES_STORE_ID,
    BrowserProfileLibrary,
)
from RosettaX.utils.runtime_config import RuntimeConfig
from typing import Any

logger = logging.getLogger(__name__)


MAINTAINER_NAME = "Martin Poinsinet de Sivry-Houle"
MAINTAINER_EMAIL = "martin.poinsinet.de.sivry@gmail.com"


THEME_LIGHT = dbc.themes.FLATLY
THEME_DARK = dbc.themes.SLATE


def build_main_content() -> html.Div:
    """
    Build the main page container.
    """
    logger.debug("Building main content container")

    return html.Div(
        [
            html.Div(
                dash.page_container,
                style={
                    "flex": "1 0 auto",
                    "display": "flex",
                    "flexDirection": "column",
                    "gap": styling.get_spacing_token("xl"),
                },
            ),
            build_application_footer(),
        ],
        id="page-content",
        style={
            **styling.CONTENT,
            "display": "flex",
            "flexDirection": "column",
            "gap": styling.get_spacing_token("xl"),
        },
    )


def build_application_footer() -> html.Footer:
    """
    Build the global footer shown below every page.
    """
    return html.Footer(
        [
            "RosettaX is developed and maintained by ",
            html.A(
                MAINTAINER_NAME,
                href=f"mailto:{MAINTAINER_EMAIL}",
                style={
                    "textDecoration": "none",
                    "fontWeight": "600",
                },
            ),
            ", at the ",
            html.A(
                "Amsterdam Vesicle Center",
                href="https://www.vesiclecenter.com/",
                target="_blank",
                rel="noopener noreferrer",
                style={"color": "var(--bs-orange, #fd7e14)", "fontWeight": "bold"},
            ),
            ".",
        ],
        style={
            "fontSize": "0.88rem",
            "opacity": 0.72,
            "textAlign": "center",
            "paddingTop": styling.get_spacing_token("sm"),
            "paddingBottom": styling.get_spacing_token("xs"),
        },
    )


def build_sidebar_content() -> html.Div:
    """
    Build the sidebar container.

    The actual sidebar children are populated by the application level sidebar
    callback so the sidebar can be refreshed when route or calibration state changes.
    """
    logger.debug("Building sidebar content container")

    return html.Div(
        id="sidebar-content",
        style=styling.SIDEBAR,
    )


def build_stores() -> list[Any]:
    """
    Build global application stores.

    Only truly global stores should exist here.
    """
    logger.debug("Building application stores")

    runtime_config = RuntimeConfig.from_default_profile()
    runtime_config_payload = runtime_config.to_dict()
    initial_theme_mode = runtime_config.get_theme_mode(default="dark")

    logger.debug(
        "Runtime config payload prepared for storage with type=%r initial_theme_mode=%r",
        type(runtime_config_payload).__name__,
        initial_theme_mode,
    )

    return [
        dcc.Store(
            id="theme-store",
            data={"theme": initial_theme_mode},
            storage_type="local",
        ),
        dcc.Store(
            id=BROWSER_PROFILES_STORE_ID,
            data=BrowserProfileLibrary.from_seed_data().to_dict(),
            storage_type="local",
        ),
        dcc.Store(
            id="apply-calibration-store",
            data=0,
            storage_type="session",
        ),
        dcc.Store(
            id="runtime-config-store",
            storage_type="session",
            data=runtime_config_payload,
        ),
        dcc.Store(
            id="visit-tracking-store",
            storage_type="memory",
        ),
    ]


def build_theme_link() -> html.Link:
    """
    Build the Bootstrap theme stylesheet link.
    """
    runtime_config = RuntimeConfig.from_default_profile()
    initial_theme_mode = runtime_config.get_theme_mode(default="dark")

    if initial_theme_mode == "light":
        initial_theme_href = THEME_LIGHT
    else:
        initial_theme_href = THEME_DARK

    logger.debug(
        "Building theme link with initial_theme_mode=%r initial_theme_href=%r",
        initial_theme_mode,
        initial_theme_href,
    )

    return html.Link(
        id="theme-link",
        rel="stylesheet",
        href=initial_theme_href,
    )


def build_application_layout() -> html.Div:
    """
    Build the root Dash layout.
    """
    logger.debug("Building application layout")

    main_content = build_main_content()
    sidebar_content = build_sidebar_content()
    theme_link = build_theme_link()
    stores = build_stores()
    layout = html.Div(
        [
            dcc.Location(id="url"),
            *stores,
            theme_link,
            html.Details([
                html.Summary([
                    "Diagnostics",
                    html.Span(id="app-diagnostics-badge", role="status", hidden=True),
                ]),
                html.Div([
                    html.P("No warnings or errors.", id="app-diagnostics-empty", className="mb-0"),
                    html.Div(id="app-diagnostics-messages"),
                ], className="app-diagnostics-panel"),
            ], id="app-diagnostics", className="app-diagnostics", hidden=True),
            html.Div(
                [
                    html.Details(
                        [
                            html.Summary("Menu", className="rosettax-navigation-toggle"),
                            sidebar_content,
                        ],
                        id=SIDEBAR_NAVIGATION_ID,
                        className="rosettax-navigation",
                        open=True,
                    ),
                    main_content,
                ],
                style={
                    "display": "flex",
                    "alignItems": "flex-start",
                    "minHeight": "100vh",
                },
                className="rosettax-application-shell",
            ),
        ],
        className="app-typography-hierarchy",
    )

    logger.debug("Application layout built successfully")

    return layout
