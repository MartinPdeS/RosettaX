from dataclasses import dataclass
from RosettaX.workflow.peak.ids import PeakIds
from RosettaX.workflow.save.ids import SaveIds as SaveSectionIds
from RosettaX.workflow.upload.ids import UploadIds as UploadSectionIds


@dataclass(frozen=True)
class ParameterSectionIds:
    """
    ID factory for the scattering parameter section.
    """

    prefix: str

    @property
    def collapse_example(self) -> str:
        return f"{self.prefix}-parameters-collapse"

    @property
    def mie_model(self) -> str:
        return f"{self.prefix}-mie-model"

    @property
    def scatterer_preset(self) -> str:
        return f"{self.prefix}-scatterer-preset"

    @property
    def wavelength_nm(self) -> str:
        return f"{self.prefix}-wavelength-nm"

    @property
    def detector_configuration_preset(self) -> str:
        return f"{self.prefix}-detector-configuration-preset"

    @property
    def detector_configuration_heading(self) -> str:
        """Return the accessible heading ID for the detector preset editor."""
        return f"{self.prefix}-detector-configuration-heading"

    @property
    def detector_configuration_preset_detail(self) -> str:
        return f"{self.prefix}-detector-configuration-preset-detail"

    @property
    def detector_configuration_brand(self) -> str:
        return f"{self.prefix}-detector-configuration-brand"

    @property
    def detector_configuration_model(self) -> str:
        return f"{self.prefix}-detector-configuration-model"

    @property
    def detector_configuration_type(self) -> str:
        return f"{self.prefix}-detector-configuration-type"

    @property
    def detector_configuration_auto_detect_button(self) -> str:
        return f"{self.prefix}-detector-configuration-auto-detect-button"

    @property
    def detector_configuration_auto_detect_status(self) -> str:
        return f"{self.prefix}-detector-configuration-auto-detect-status"

    @property
    def detector_configuration_preset_refresh_button(self) -> str:
        return f"{self.prefix}-detector-configuration-preset-refresh-button"

    @property
    def detector_configuration_custom_values_container(self) -> str:
        return f"{self.prefix}-detector-configuration-custom-values-container"

    @property
    def detector_numerical_aperture_warning(self) -> str:
        return f"{self.prefix}-detector-numerical-aperture-warning"

    @property
    def detector_numerical_aperture(self) -> str:
        return f"{self.prefix}-detector-numerical-aperture"

    @property
    def detector_cache_numerical_aperture(self) -> str:
        return f"{self.prefix}-detector-cache-numerical-aperture"

    @property
    def blocker_bar_numerical_aperture(self) -> str:
        return f"{self.prefix}-blocker-bar-numerical-aperture"

    @property
    def detector_sampling(self) -> str:
        return f"{self.prefix}-detector-sampling"

    @property
    def detector_phi_angle_degree(self) -> str:
        return f"{self.prefix}-detector-phi-angle-degree"

    @property
    def detector_gamma_angle_degree(self) -> str:
        return f"{self.prefix}-detector-gamma-angle-degree"

    @property
    def detector_angular_weighting_json(self) -> str:
        return f"{self.prefix}-detector-angular-weighting-json"

    @property
    def detector_angular_weighting_alert(self) -> str:
        return f"{self.prefix}-detector-angular-weighting-alert"

    @property
    def optical_configuration_preview(self) -> str:
        return f"{self.prefix}-optical-configuration-preview"

    @property
    def optical_configuration_preview_signature_store(self) -> str:
        return f"{self.prefix}-optical-configuration-preview-signature-store"

    @property
    def medium_refractive_index_source(self) -> str:
        return f"{self.prefix}-medium-refractive-index-source"

    @property
    def medium_refractive_index_custom(self) -> str:
        return f"{self.prefix}-medium-refractive-index-custom"

    @property
    def particle_refractive_index_source(self) -> str:
        return f"{self.prefix}-particle-refractive-index-source"

    @property
    def particle_refractive_index_custom(self) -> str:
        return f"{self.prefix}-particle-refractive-index-custom"

    @property
    def core_refractive_index_source(self) -> str:
        return f"{self.prefix}-core-refractive-index-source"

    @property
    def core_refractive_index_custom(self) -> str:
        return f"{self.prefix}-core-refractive-index-custom"

    @property
    def shell_refractive_index_source(self) -> str:
        return f"{self.prefix}-shell-refractive-index-source"

    @property
    def shell_refractive_index_custom(self) -> str:
        return f"{self.prefix}-shell-refractive-index-custom"

    @property
    def solid_sphere_container(self) -> str:
        return f"{self.prefix}-solid-sphere-container"

    @property
    def core_shell_container(self) -> str:
        return f"{self.prefix}-core-shell-container"

    @property
    def particle_configuration_custom_values_container(self) -> str:
        return f"{self.prefix}-particle-configuration-custom-values-container"


@dataclass(frozen=True)
class CalibrationSectionIds:
    """
    ID factory for the scattering calibration section.

    This keeps all calibration related component IDs centralized.

    Some IDs are used outside the instrument response fit section:
    - bead_table is rendered in the calibration standard table section.
    - compute_model_btn is rendered in the calibration standard table section.

    They remain here because they are calibration standard table actions and are
    already referenced through page.ids.Calibration.
    """

    prefix: str

    @property
    def graph_store(self) -> str:
        return f"{self.prefix}-calibration-graph-store"

    @property
    def model_graph_store(self) -> str:
        return f"{self.prefix}-calibration-model-graph-store"

    @property
    def calibration_store(self) -> str:
        return f"{self.prefix}-calibration-store"

    @property
    def calibrate_btn(self) -> str:
        return f"{self.prefix}-fit-instrument-response-button"

    @property
    def force_zero_intercept_toggle(self) -> str:
        return f"{self.prefix}-force-zero-intercept-toggle"

    @property
    def graph_calibration(self) -> str:
        return f"{self.prefix}-instrument-response-graph"

    @property
    def graph_model(self) -> str:
        return f"{self.prefix}-calibration-standard-mie-relation-graph"

    @property
    def graph_diameter_peak_position(self) -> str:
        return f"{self.prefix}-calibration-standard-diameter-peak-position-graph"

    @property
    def coupling_tabs(self) -> str:
        return f"{self.prefix}-coupling-tabs"

    @property
    def coupling_results_empty(self) -> str:
        return f"{self.prefix}-coupling-results-empty"

    @property
    def coupling_results_content(self) -> str:
        return f"{self.prefix}-coupling-results-content"

    @property
    def instrument_response_plot_options(self) -> str:
        return f"{self.prefix}-instrument-response-plot-options"

    @property
    def mie_relation_plot_options(self) -> str:
        return f"{self.prefix}-mie-relation-plot-options"

    @property
    def slope_out(self) -> str:
        return f"{self.prefix}-instrument-response-gain-output"

    @property
    def intercept_out(self) -> str:
        return f"{self.prefix}-instrument-response-offset-output"

    @property
    def r_squared_out(self) -> str:
        return f"{self.prefix}-instrument-response-r-squared-output"

    @property
    def apply_status(self) -> str:
        return f"{self.prefix}-instrument-response-apply-status"

    @property
    def bead_table(self) -> str:
        return f"{self.prefix}-calibration-standard-table"

    @property
    def bead_table_validation(self) -> str:
        return f"{self.prefix}-calibration-standard-table-validation"

    @property
    def add_row_btn(self) -> str:
        return f"{self.prefix}-calibration-standard-table-add-row-button"

    @property
    def rosetta_model_status(self) -> str:
        return f"{self.prefix}-calibration-standard-rosetta-status"

    @property
    def rosetta_validate_btn(self) -> str:
        return f"{self.prefix}-rosetta-validate"

    @property
    def rosetta_apply_btn(self) -> str:
        return f"{self.prefix}-rosetta-apply"

    @property
    def rosetta_validation_review(self) -> str:
        return f"{self.prefix}-rosetta-validation-review"

    @property
    def rosetta_validation_plot(self) -> str:
        return f"{self.prefix}-rosetta-validation-plot"

    @property
    def compute_model_status(self) -> str:
        return f"{self.prefix}-compute-model-status"

    @property
    def compute_model_btn(self) -> str:
        return f"{self.prefix}-calibration-standard-table-compute-model-button"


PAGE_NAME = "scattering_calibration"
SYSTEM_MODEL_ID = f"{PAGE_NAME}-system-model"


class PeakSectionIds(PeakIds):
    """
    Scattering peak section IDs.
    """

    system_model = SYSTEM_MODEL_ID

    def __init__(
        self,
        *,
        prefix: str,
    ) -> None:
        super().__init__(
            prefix=prefix,
            namespace="scattering",
        )


class Ids:
    page_name = PAGE_NAME

    class State:
        system_model = SYSTEM_MODEL_ID
        system_detection = f"{PAGE_NAME}-system-detection"
        system_status = f"{PAGE_NAME}-system-status"
        page_state_store = f"{PAGE_NAME}-page-state-store"
        workflow_progress = f"{PAGE_NAME}-workflow-progress"
        description_tooltip_target = f"{PAGE_NAME}-description-tooltip-target"
        description_tooltip = f"{PAGE_NAME}-description-tooltip"

    class Quality:
        run = f"{PAGE_NAME}-quality-run"
        snapshot = f"{PAGE_NAME}-quality-snapshot"
        result = f"{PAGE_NAME}-quality-result"
        description_target = f"{PAGE_NAME}-quality-description-target"
        description_tooltip = f"{PAGE_NAME}-quality-description-tooltip"

    Upload = UploadSectionIds(
        prefix=PAGE_NAME,
    )

    Scattering = PeakSectionIds(
        prefix=PAGE_NAME,
    )

    Parameters = ParameterSectionIds(
        prefix=PAGE_NAME,
    )

    Calibration = CalibrationSectionIds(
        prefix=PAGE_NAME,
    )

    Save = SaveSectionIds(
        prefix=PAGE_NAME,
    )
