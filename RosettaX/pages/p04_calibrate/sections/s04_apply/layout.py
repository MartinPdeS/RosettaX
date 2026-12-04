
import dash
import dash_bootstrap_components as dbc
import logging
from RosettaX.ui import WorkflowStep
from RosettaX.utils import ui_forms
from typing import Any

logger = logging.getLogger(__name__)


WORKFLOW_STEP = WorkflowStep(
    title="Apply and export",
    description="Download calibrated files and a PDF report.",
    hover_description="The source channel is always included. Select any other raw channels to keep.",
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
                dash.html.Label("Additional raw channels (optional)", htmlFor=self.page.ids.Export.export_columns_dropdown, className="mb-1"),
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
                    className="d-flex flex-wrap gap-2 my-3",
                ),
                dash.html.Div(id=self.page.ids.Export.status, role="status"),
                dash.dcc.Download(id=self.page.ids.Export.download),
                dash.dcc.Download(id=self.page.ids.Export.report_download),
            ],
            style=ui_forms.build_workflow_section_body_style(),
        )
