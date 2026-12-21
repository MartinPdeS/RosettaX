
import dash
import dash_bootstrap_components as dbc
import logging
from RosettaX.utils import styling, ui_forms
from RosettaX.utils.runtime_config import RuntimeConfig
from typing import Any

logger = logging.getLogger(__name__)


def get_layout(section) -> dbc.Card:
    """
    Build the calibration section layout.
    """
    logger.debug("Building calibration section layout.")

    return dbc.Card(
        [
            _build_header(section),
            _build_collapse(section),
        ],
    )


def _build_header(section) -> dbc.CardHeader:
    """
    Build the card header.
    """
    return dbc.CardHeader(
        [
            ui_forms.build_title_with_info(
                title=f"{section.section_number}. {section.workflow_step.title}",
                tooltip_target_id=section.section_tooltip_target_id,
                tooltip_id=section.section_tooltip_id,
                tooltip_text=section.workflow_step.tooltip_text,
            ),
        ],
        style=ui_forms.build_workflow_section_header_style(
            color_name=section.card_color,
        ),
    )


def _build_collapse(section) -> dbc.Collapse:
    """
    Build the collapsible section body.
    """
    return dbc.Collapse(
        _build_body(section),
        id=section.ids.collapse,
        is_open=True,
    )


def _build_body(section) -> dbc.CardBody:
    """
    Build the card body.
    """
    return dbc.CardBody(
        [
            _build_graph_store(section),
            _build_calibration_store(section),
            _build_action_panel(section),
            dash.html.A("Explore fit and residuals →", href="/studio/fluorescence#current", className="studio-fit-link"),
            dash.html.Hr(className="my-3"),
            _build_graph_block(section),
        ],
        style=ui_forms.build_workflow_section_body_style(),
    )


def _build_graph_store(section) -> dash.dcc.Store:
    """
    Build the graph store.
    """
    return dash.dcc.Store(
        id=section.ids.graph_store,
        storage_type="session",
    )


def _build_calibration_store(section) -> dash.dcc.Store:
    """
    Build the calibration store.
    """
    return dash.dcc.Store(
        id=section.ids.calibration_store,
        storage_type="session",
    )


def _build_action_panel(section) -> dash.html.Div:
    """
    Build calibration action controls.
    """
    return dash.html.Div(
        [
            dbc.Button(
                dash.html.Span([
                    dash.html.Span("Create calibration", className="peak-action-idle-label"),
                    dash.html.Span("Creating calibration…", className="peak-action-running-label"),
                ], className="peak-action-labels"),
                id=section.ids.calibrate_btn,
                n_clicks=0,
                color="primary",
                className="peak-action-button--run",
            ),
            ui_forms.build_info_badge(
                tooltip_target_id=section.create_calibration_tooltip_target_id,
            ),
            dbc.Tooltip(
                (
                    "Create the fluorescence calibration by matching the measured "
                    "fluorescence peak positions to the known MESF values from "
                    "the reference table. Use the current bead peaks and MESF "
                    "reference values to compute the fitted response."
                ),
                id=section.create_calibration_tooltip_id,
                target=section.create_calibration_tooltip_target_id,
                placement="right",
            ),
            _build_status_block(section),
        ],
        style={
            "display": "flex",
            "alignItems": "center",
            "justifyContent": "flex-start",
            "gap": "0px",
            "overflow": "visible",
        },
    )


def _build_graph_block(section) -> dash.html.Div:
    """
    Build the calibration graph content inside the main section card.
    """
    return dash.html.Div(
        [
            dash.dcc.Loading(
                dash.dcc.Graph(
                    responsive=True,
                    id=section.ids.graph_calibration,
                    style=_build_graph_style(section),
                    config=styling.PLOTLY_GRAPH_CONFIG,
                ),
                type="default",
            ),
            dash.html.Div(
                style={
                    "height": "12px",
                },
            ),
            _build_calibration_footer(section),
        ],
        style={
            "width": "100%",
            "overflowY": "visible",
        },
    )


def _build_graph_style(section) -> dict[str, Any]:
    """
    Build the Plotly graph CSS style.

    The graph height is controlled by the runtime profile setting
    ``visualization.graph_height``.
    """
    graph_style = dict(styling.PLOTLY_GRAPH_STYLE)
    graph_style["height"] = _get_default_graph_height()
    graph_style["width"] = "100%"
    graph_style["display"] = "block"

    return graph_style


def _get_default_graph_height() -> str:
    """
    Return the default graph height from the runtime profile.
    """
    runtime_config = RuntimeConfig.from_default_profile()

    return runtime_config.get_graph_height()


def _build_calibration_footer(section) -> dash.html.Div:
    """
    Build the calibration graph footer with fit outputs.
    """
    return dash.html.Div(
        [
            _build_fit_metric("Slope", section.ids.slope_out),
            _build_fit_metric("Intercept", section.ids.intercept_out),
            _build_fit_metric("R²", section.ids.r_squared_out),
        ],
        className="calibration-fit-metrics",
    )


def _build_fit_metric(
    label: str,
    output_id: str,
) -> dash.html.Div:
    """
    Build one compact fit metric box.
    """
    return dash.html.Div(
        [
            dash.html.Div(
                label,
                style={
                    "fontWeight": "600",
                    "fontSize": "0.9rem",
                    "opacity": 0.85,
                },
            ),
            dash.html.Div(
                "",
                id=output_id,
                style={
                    "fontFamily": "monospace",
                    "fontSize": "0.95rem",
                    "marginTop": "2px",
                },
            ),
        ],
        style=ui_forms.build_metric_box_style(),
    )


def _build_status_block(section) -> dash.html.Div:
    """
    Build the status output.
    """
    return dash.html.Div(
        id=section.ids.apply_status,
        role="status",
        className="ms-3",
        style={
            "marginTop": "8px",
        },
    )
