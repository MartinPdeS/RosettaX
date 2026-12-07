
import dash
import dash_bootstrap_components as dbc
import logging
from ...state import ScatteringPageState
from RosettaX.ui import WorkflowStep
from RosettaX.utils import ui_forms
from RosettaX.workflow.table.scattering import ScatteringCalibrationStandardTable
from RosettaX.workflow.upload.adapters import ScatteringUploadAdapter
from RosettaX.workflow.upload.callbacks import register_upload_callbacks
from RosettaX.workflow.upload.layout import UploadLayout
from RosettaX.workflow.upload.models import UploadConfig
from RosettaX.workflow.upload.system import (
    build_detected_system_summary,
    register_detected_system_summary,
)
from typing import Any

logger = logging.getLogger(__name__)


class Upload:
    """
    Scattering FCS upload section.
    """

    initially_open = True

    workflow_step = WorkflowStep(
        title="Upload bead FCS",
        description=(
            "Load the scattering bead file acquired on the instrument. This file "
            "becomes the source for detector selection and peak detection."
        ),
        hover_description=(
            "Upload an FCS file measured from calibration beads. The bead populations "
            "should have known reference values, so RosettaX can link measured peak "
            "positions to physical calibration standards."
        ),
    )

    def __init__(
        self,
        page: Any,
        section_number: int,
        card_color: str = "blue",
    ) -> None:
        self.page = page
        self.ids = page.ids.Upload
        self.section_number = section_number
        self.card_color = card_color

        self.upload_tooltip_target_id = f"{self.ids.upload}-calibration-file-info-target"
        self.upload_tooltip_id = f"{self.ids.upload}-calibration-file-info-tooltip"

        self.config = UploadConfig(
            card_title=self._build_card_title(),
            upload_link_text="Choose file",
            initial_runtime_config_path="files.scattering_fcs_file_path",
            runtime_config_output_path="files.scattering_fcs_file_path",
            accepted_file_extensions=".fcs",
            runtime_config_store_id="runtime-config-store",
            body_style_key="card_body_scroll",
            compact=True,
        )

        self.adapter = ScatteringUploadAdapter(
            state_class=ScatteringPageState,
        )

        self.layout_builder = UploadLayout(
            ids=self.ids,
            config=self.config,
        )

        logger.debug(
            "Initialized Scattering Upload section with page=%r",
            page,
        )

    def get_layout(self) -> dbc.Card:
        """
        Build the scattering upload section layout.
        """
        return self.layout_builder.get_layout(
            extra_body_children=[build_detected_system_summary(ids=self.page.ids.State)],
        )

    def _build_card_title(self) -> dash.html.Div:
        """
        Build the card title with compact hover help.
        """
        return ui_forms.build_title_with_info(
            title=f"{self.section_number}. {self.workflow_step.title}",
            tooltip_target_id=self.upload_tooltip_target_id,
            tooltip_id=self.upload_tooltip_id,
            tooltip_text=self.workflow_step.tooltip_text,
        )

    def register_callbacks(self) -> None:
        """
        Register callbacks for the scattering upload section.
        """
        register_detected_system_summary(ids=self.page.ids.State)
        register_upload_callbacks(
            page=self.page,
            ids=self.ids,
            adapter=self.adapter,
            config=self.config,
            logger=logger,
            table_reset=(self.page.ids.Calibration.bead_table, ScatteringCalibrationStandardTable.clear_measured_peak_positions),
        )
