
import dash
import dash_bootstrap_components as dbc
import logging
from . import services
from RosettaX.ui import WorkflowStep
from RosettaX.utils import ui_forms
from typing import Any

logger = logging.getLogger(__name__)


WORKFLOW_STEP = WorkflowStep(
    title="Select calibration",
    description="Select a saved calibration and confirm its source channel.",
    hover_description="Each calibration JSON applies to its source channel in the uploaded FCS files.",
)


class CalibrationPickerLayout:
    """
    Layout builder for the calibration picker section.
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
            f"{self.page.ids.CalibrationPicker.upload}-section-info-target"
        )
        self.header_tooltip_id = (
            f"{self.page.ids.CalibrationPicker.upload}-section-info-tooltip"
        )

    def build_layout(self) -> dbc.Card:
        """
        Build the calibration picker layout.
        """
        logger.debug("Building CalibrationPicker layout.")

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
                ui_forms.build_upload_panel(
                    upload_id=self.page.ids.CalibrationPicker.upload,
                    status_id=self.page.ids.CalibrationPicker.upload_status,
                    prompt_text="Select calibration JSON files",
                    accepted_file_extensions=".json",
                    multiple=True,
                    initial_text=services.build_upload_prompt_text(),
                ),
                self._build_calibration_preview(),
            ],
            style=ui_forms.build_workflow_section_body_style(style_overrides={"display": "grid", "gap": "18px"}),
        )

    def _build_calibration_preview(self) -> dash.html.Section:
        """Show the metadata for each loaded calibration."""
        return dash.html.Section(
            dash.html.Div(id=self.page.ids.CalibrationPicker.preview_content, className="d-flex flex-column gap-2"),
            id=self.page.ids.CalibrationPicker.preview_container,
            style={"display": "none"},
        )
