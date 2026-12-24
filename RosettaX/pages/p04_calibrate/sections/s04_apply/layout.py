
import dash
import dash_bootstrap_components as dbc
import logging
from .models import CalibrationExportResult
from RosettaX.ui import WorkflowStep
from RosettaX.utils import ui_forms
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


WORKFLOW_STEP = WorkflowStep(
    title="Apply and export",
    description="Download one ZIP with calibrated FCS files, calibration JSON, a PDF report and an editable MIFlowCyt-EV draft.",
    hover_description="The source channel is always included. Select any other raw channels to keep.",
)


def build_export_feedback(*, result: CalibrationExportResult) -> tuple[str, dict[str, Any]]:
    """Render a concise export status and expandable calibration details.

    Parameters
    ----------
    result : CalibrationExportResult
        Prepared export or failure returned by the apply service.

    Returns
    -------
    tuple[str, dict[str, Any]]
        Status line and details for the reserved feedback area.
    """
    calibration = result.calibration_result
    if calibration is None:
        return "Export failed.", {"summary": "Export details (error)", "body": ui_forms.build_diagnostics_message(message=result.status, source="Apply and export", severity="error"), "open": True}

    warnings = list(calibration.warnings)
    if result.report_note and result.report_warning:
        warnings.append(result.report_note)
    warning_label = f" ({len(warnings)} {'warning' if len(warnings) == 1 else 'warnings'})" if warnings else ""
    rows = [
        dash.html.Tr([
            dash.html.Td(applied.filename),
            dash.html.Td(applied.source_channel),
            dash.html.Td(", ".join(applied.output_channels)),
        ])
        for applied in calibration.applied_calibrations
    ]
    if rows:
        details = [dash.html.Table([
            dash.html.Thead(dash.html.Tr([
                dash.html.Th("Calibration", scope="col"),
                dash.html.Th("Source", scope="col"),
                dash.html.Th("Exported column", scope="col"),
            ])),
            dash.html.Tbody(rows),
        ], className="table table-sm mb-2")]
    else:
        details = [dash.html.Div([
            dash.html.Strong("Exported columns "),
            ", ".join(calibration.output_channels),
        ])]
    if warnings:
        details.extend([
            dash.html.Strong("Warnings", className="d-block mt-2"),
            dash.html.Ul([dash.html.Li(warning) for warning in warnings], className="mb-0"),
        ])
    if result.report_note and not result.report_warning:
        details.append(dash.html.Div(result.report_note, className="mt-2"))

    file_label = "file" if calibration.file_count == 1 else "files"
    return (
        f"Prepared {calibration.file_count} calibrated {file_label}.",
        {"summary": f"Export details{warning_label}", "body": details, "open": False},
    )


class ApplyLayout:
    """
    Layout builder for the apply and export section.
    """

    def __init__(
        self,
        *,
        page: Any,
        section_number: int,
        card_color: str = "green",
    ) -> None:
        self.page = page
        self.section_number = section_number
        self.card_color = card_color

        self.header_tooltip_target_id = (
            f"{self.page.ids.Export.apply_and_export_button}-section-info-target"
        )

        self.header_tooltip_id = (
            f"{self.page.ids.Export.apply_and_export_button}-section-info-tooltip"
        )

    def build_layout(self) -> dbc.Card:
        """
        Build the apply and export layout.
        """
        logger.debug(
            "Building Apply layout for page=%s section_number=%r",
            self.page.__class__.__name__,
            self.section_number,
        )

        return dbc.Card(
            [
                self._build_header(),
                self._build_body(),
            ],
        )

    def _build_header(self) -> dbc.CardHeader:
        """
        Build the section header.
        """
        return ui_forms.build_card_header_with_info(
            title=f"{self.section_number}. {WORKFLOW_STEP.title}",
            tooltip_target_id=self.header_tooltip_target_id,
            tooltip_id=self.header_tooltip_id,
            tooltip_text=(
                WORKFLOW_STEP.tooltip_text
            ),
            color_name=self.card_color,
        )

    def _build_body(self) -> dbc.CardBody:
        """
        Build the section body.
        """
        return dbc.CardBody(
            [
                dash.html.Label("Additional raw channels (TIME selected when available)", htmlFor=self.page.ids.Export.export_columns_dropdown, className="mb-1"),
                dash.dcc.Dropdown(
                    id=self.page.ids.Export.export_columns_dropdown,
                    options=[],
                    value=[],
                    multi=True,
                    placeholder="Select channels",
                    clearable=True,
                    persistence=True,
                    persistence_type="session",
                ),
                dash.html.Div(
                    [
                        dbc.Button("Apply & export", id=self.page.ids.Export.apply_and_export_button, n_clicks=0, color="primary"),
                        dbc.Button(
                            "Download report (PDF)",
                            id=self.page.ids.Export.generate_report_button,
                            n_clicks=0,
                            color="secondary",
                            outline=True,
                            disabled=True,
                            title="Available after a successful export.",
                        ),
                        dbc.Button(
                            "Download MIFlowCyt-EV draft",
                            id=self.page.ids.Export.download_miflowcyt_ev_button,
                            n_clicks=0,
                            color="secondary",
                            outline=True,
                            disabled=True,
                            title="Download an editable Word draft after a successful export.",
                        ),
                    ],
                    className="d-flex flex-wrap gap-2 mt-3 mb-2",
                ),
                dash.dcc.Store(id=self.page.ids.Export.export_session, data=uuid4().hex),
                dash.dcc.Interval(id=self.page.ids.Export.export_poll, interval=500, disabled=True),
                dash.html.Div([
                    dash.html.Div("Checking export inputs…", id=self.page.ids.Export.export_pending, hidden=True, className="rosettax-export-pending"),
                    dash.html.Div("Preparing report download…", id=self.page.ids.Export.report_pending, hidden=True, className="rosettax-export-pending"),
                    dash.html.Div(id=self.page.ids.Export.status, className="rosettax-export-status"),
                ], className="rosettax-export-status-slot", role="status"),
                dash.dcc.Store(id=self.page.ids.Export.export_request_store),
                dash.html.Div(dash.html.Details([
                    dash.html.Summary("Export details", id=self.page.ids.Export.export_details_summary),
                    dash.html.Div(id=self.page.ids.Export.export_details_body, className="rosettax-export-detail-content", tabIndex=0, role="region", **{"aria-label": "Export details"}),
                ], id=self.page.ids.Export.export_details, open=False), className="rosettax-export-details-slot"),
                dash.html.Iframe(id=self.page.ids.Export.download, hidden=True, title="Calibrated file download"),
                dash.dcc.Download(id=self.page.ids.Export.report_download),
            ],
            style=ui_forms.build_workflow_section_body_style(),
        )
