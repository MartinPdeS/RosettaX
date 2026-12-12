import dash
import dash_bootstrap_components as dbc
import logging
import PyMieSim
from ..rosetta_validation import build_validation_results
from ..s03_model.main import Model as ScatteringModelSection
from ..s05_calibration import services as calibration_services
from .services import ScatteringCalibrationStandardTable, review_rosetta_assignments
from functools import partial
from RosettaX.pages.p00_sidebar.ids import SidebarIds
from RosettaX.pages.p03_scattering.sections.s03_model import layout as model_layout
from RosettaX.pages.p03_scattering.state import ScatteringPageState
from RosettaX.ui import WorkflowStep
from RosettaX.utils import RuntimeConfig, casting, styling, ui_forms
from RosettaX.workflow import parameters
from RosettaX.workflow.plotting import PlotOptions
from RosettaX.workflow.scattering.rosetta_assignment import (
    VALIDATION_MODEL_FIELDS,
    update_rosetta_assignment_overlays,
)
from RosettaX.workflow.table.layout import (
    ReferenceTableActionConfig,
    ReferenceTableConfig,
    ReferenceTableLayout,
)
from RosettaX.workflow.table.validation import register_reference_table_validation
from typing import Any

logger = logging.getLogger(__name__)


class ReferenceTable:
    """
    Scattering calibration standard table section.

    Responsibilities
    ----------------
    - Render particle configuration controls used to define the calibration standard.
    - Configure the scattering calibration standard table layout.
    - Populate the table from the default runtime profile at layout creation.
    - Rebuild the table from runtime profile values when a profile is loaded.
    - Synchronize table schema with the selected Mie model.
    - Compute couplinged coupling values from the current calibration standard
      optical and particle parameters.
    - Store the calibration standard parameter payload in the scattering page state.

    Ownership rule
    --------------
    This section owns the calibration standard table and the standard coupling
    computation action. Particle configuration inputs are rendered here because
    they define the same calibration standard as the table rows. Generic table rendering is delegated to
    ``ReferenceTableLayout``.
    """

    workflow_step = WorkflowStep(
        title="Compute coupling",
        description=(
            "Enter the particle diameters and compute the expected scattering coupling "
            "from the selected Mie model."
        ),
        hover_description=(
            "This section defines the calibration standard used to infer the instrument "
            "response. Set the particle model and medium refractive index above, then "
            "add standards with the form below the table. You can edit their measured "
            "peak positions in the table. Click Compute coupling to fill the modeled "
            "coupling column, then fit the instrument response."
        ),
    )

    sphere_table_columns = ScatteringCalibrationStandardTable.sphere_table_columns
    core_shell_table_columns = (
        ScatteringCalibrationStandardTable.core_shell_table_columns
    )
    simulated_curve_point_count = 200

    def __init__(
        self,
        page: Any,
        section_number: int,
        card_color: str = "blue",
    ) -> None:
        self.page = page
        self.ids = page.ids.Calibration
        self.section_number = section_number
        self.card_color = card_color

        self.description_tooltip_id = f"{self.ids.bead_table}-description-tooltip"
        self.description_tooltip_target_id = (
            f"{self.ids.bead_table}-description-tooltip-target"
        )

        self.model_section = ScatteringModelSection(
            page=page,
            section_number=section_number,
            card_color=card_color,
        )

        default_columns, default_rows = self._build_default_table_state()

        self.config = ReferenceTableConfig(
            card_title=self._build_card_title(),
            table_title=None,
            description=None,
            show_add_row_button=True,
            show_all_rows=True,
            allow_row_deletion=True,
            body_style_key="",
            show_table_title=True,
        )

        self.action_config = ReferenceTableActionConfig(
            button_id=self.ids.compute_model_btn,
            button_label="Compute coupling",
            description=None,
            button_color="primary",
            button_style={},
            status_id=self.ids.compute_model_status,
        )

        self.layout_builder = ReferenceTableLayout(
            ids=self.ids,
            config=self.config,
            table_columns=default_columns,
            table_data=default_rows,
            action_config=self.action_config,
        )

        logger.debug(
            "Initialized Scattering ReferenceTable section with page=%r",
            page,
        )

    def get_layout(self) -> dbc.Card:
        """
        Build the scattering calibration standard table layout.
        """
        logger.debug("Building Scattering ReferenceTable layout.")

        card = self.layout_builder.get_layout()
        card.class_name = "scattering-coupling-card"
        backend_notice = []
        backend_version = getattr(PyMieSim, "__version__", None)
        if backend_version and backend_version != "6.0.4":
            backend_notice.append(dbc.Alert(
                f"Using PyMieSim {backend_version}. Coupling values can differ from the RosettaX reference "
                "results computed with PyMieSim 6.0.4. Use the same version for calibration and application.",
                color="warning",
            ))
        body = card.children[1]
        body.children = dbc.Tabs(
            [
                dbc.Tab(
                    [
                        model_layout.build_optical_configuration_controls(self.model_section),
                        dash.html.Details(
                            [
                                dash.html.Summary("Detector geometry"),
                                model_layout.build_optical_configuration_visualization(self.model_section),
                            ],
                            className="scattering-coupling-geometry",
                        ),
                        model_layout.build_particle_configuration_section(self.model_section),
                        dash.html.H4("Bead standards", className="scattering-coupling-standards-title"),
                        *body.children,
                    ],
                    label="Setup",
                    tab_id="setup",
                ),
                dbc.Tab(
                    [
                        dash.html.P(
                            "Compute coupling in Setup to see results here.",
                            id=self.ids.coupling_results_empty,
                            className="text-body-secondary mb-0",
                        ),
                        dash.html.Div(
                            [
                                *backend_notice,
                                self._build_mie_relation_graph_panel(),
                            ],
                            id=self.ids.coupling_results_content,
                            hidden=True,
                        ),
                    ],
                    label="Results",
                    tab_id="results",
                ),
            ],
            id=self.ids.coupling_tabs,
            active_tab="setup",
            class_name="scattering-coupling-tabs",
        )

        return card

    def _build_card_title(self):
        """
        Build the card title with compact hover help.
        """
        return ui_forms.build_title_with_info(
            title=f"{self.section_number}. {self.workflow_step.title}",
            tooltip_target_id=self.description_tooltip_target_id,
            tooltip_id=self.description_tooltip_id,
            tooltip_text=self.workflow_step.tooltip_text,
        )

    def _build_default_table_state(
        self,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """
        Build initial table columns and rows from the default runtime profile.
        """
        runtime_config = RuntimeConfig.from_default_profile()

        return ScatteringCalibrationStandardTable.build_state_from_runtime_config(
            runtime_config=runtime_config,
        )

    def _build_mie_relation_graph_panel(self) -> dash.html.Div:
        """
        Build the calibration standard Mie relation graph block shown with the table.
        """
        graph_style = {
            **styling.PLOTLY_GRAPH_STYLE,
            "height": "520px",
            "width": "100%",
        }

        return dash.html.Div(
            [
                dash.html.Div(
                    [
                        dash.html.Div(
                            dash.dcc.Loading(
                                dash.dcc.Graph(
                                    id=graph_id,
                                    responsive=True,
                                    style=graph_style,
                                    config=styling.PLOTLY_GRAPH_CONFIG,
                                ),
                                type="circle",
                                color="#0d6efd",
                                delay_show=150,
                            ),
                            style={"minWidth": 0},
                        )
                        for graph_id in (self.ids.graph_model, self.ids.graph_diameter_peak_position)
                    ],
                    style={
                        "display": "grid",
                        "gridTemplateColumns": "repeat(auto-fit, minmax(min(20rem, 100%), 1fr))",
                        "gap": "16px",
                    },
                ),
                PlotOptions.build_component(
                    component_id=self.ids.mie_relation_plot_options,
                    value=[PlotOptions.y_log_value],
                ),
            ],
            style={"display": "grid", "gap": "16px", "width": "100%"},
        )

    def register_callbacks(self) -> None:
        """
        Register calibration standard table callbacks.
        """
        logger.debug("Registering scattering calibration standard table callbacks.")

        self.model_section.register_callbacks()
        register_reference_table_validation(self.ids)
        self._register_table_default_population_callback()
        self._register_table_callbacks()
        self._register_add_row_callback()
        self._register_compute_model_callback()
        self._register_post_compute_cleanup_callback()
        self._register_coupling_results_visibility_callback()

    @staticmethod
    def _has_coupling_plot(*, page_state: ScatteringPageState) -> bool:
        """Check whether the saved Mie relation contains plotted values."""
        figure = page_state.calibration_model_graph_payload or {}
        return bool(figure.get("data"))

    def _register_coupling_results_visibility_callback(self) -> None:
        """Show the empty state until a completed or restored result is available."""

        @dash.callback(
            dash.Output(self.ids.coupling_results_empty, "hidden"),
            dash.Output(self.ids.coupling_results_content, "hidden"),
            dash.Input(self.page.ids.State.page_state_store, "data"),
        )
        def update_results_visibility(page_state_payload: Any) -> tuple[bool, bool]:
            page_state = ScatteringPageState.from_dict(
                page_state_payload if isinstance(page_state_payload, dict) else None
            )
            has_plot = self._has_coupling_plot(page_state=page_state)
            return has_plot, not has_plot

    def _register_add_row_callback(self) -> None:
        """Append a blank row using the current particle model."""

        @dash.callback(
            dash.Output(self.ids.bead_table, "data", allow_duplicate=True),
            dash.Input(self.ids.add_row_btn, "n_clicks"),
            dash.State(self.page.ids.Parameters.mie_model, "value"),
            dash.State(self.ids.bead_table, "data"),
            prevent_initial_call=True,
        )
        def add_row(
            n_clicks: Any,
            mie_model: Any,
            current_rows: Any,
        ) -> list[dict[str, Any]]:
            if not n_clicks:
                raise dash.exceptions.PreventUpdate
            return ScatteringCalibrationStandardTable.add_empty_row(
                mie_model=mie_model,
                rows=current_rows,
            )

    def _register_table_default_population_callback(self) -> None:
        """
        Populate the table from runtime defaults.

        If a sidebar profile has been loaded, the table is always rebuilt from
        the new runtime profile. Existing user edited rows are intentionally
        discarded in that case.

        If no profile load is involved, the table is only populated when it is
        effectively empty.
        """

        @dash.callback(
            dash.Output(
                self.ids.bead_table,
                "columns",
                allow_duplicate=True,
            ),
            dash.Output(
                self.ids.bead_table,
                "data",
                allow_duplicate=True,
            ),
            dash.Input("runtime-config-store", "data"),
            dash.Input(SidebarIds.profile_load_event_store, "data"),
            dash.State(self.page.ids.Parameters.mie_model, "value"),
            dash.State(self.ids.bead_table, "data"),
            prevent_initial_call=True,
        )
        def populate_table_from_runtime_defaults_callback(
            runtime_config_data: Any,
            profile_load_event_data: Any,
            mie_model: Any,
            current_rows: list[dict[str, Any]] | None,
        ) -> tuple[Any, Any]:
            runtime_config = RuntimeConfig.from_dict(
                runtime_config_data if isinstance(runtime_config_data, dict) else None
            )

            resolved_mie_model = parameters.table.resolve_mie_model(
                runtime_config.get_str(
                    "particle_model.mie_model",
                    default=mie_model or parameters.table.MIE_MODEL_SOLID_SPHERE,
                )
            )

            should_rebuild_table = (
                ScatteringCalibrationStandardTable.should_rebuild_from_runtime_config(
                    mie_model=resolved_mie_model,
                    profile_load_event_data=profile_load_event_data,
                    current_rows=current_rows,
                )
            )

            normalized_current_rows = ScatteringCalibrationStandardTable.normalize_rows(
                mie_model=resolved_mie_model,
                rows=current_rows,
            )

            user_data_column_ids = (
                ScatteringCalibrationStandardTable.get_user_data_column_ids_for_model(
                    resolved_mie_model,
                )
            )

            logger.debug(
                "populate_table_from_runtime_defaults_callback called with "
                "triggered_id=%r should_rebuild_table=%r "
                "profile_load_event_data=%r resolved_mie_model=%r "
                "user_data_column_ids=%r current_rows=%r",
                dash.ctx.triggered_id,
                should_rebuild_table,
                profile_load_event_data,
                resolved_mie_model,
                user_data_column_ids,
                normalized_current_rows,
            )

            if not should_rebuild_table:
                logger.debug(
                    "Calibration standard table already contains user data and no "
                    "profile load was requested. Leaving it unchanged."
                )

                return dash.no_update, dash.no_update

            columns, rows = (
                ScatteringCalibrationStandardTable.build_state_from_runtime_config(
                    runtime_config=runtime_config,
                )
            )

            logger.debug(
                "Rebuilt scattering calibration standard table from runtime config. "
                "columns=%r rows=%r",
                columns,
                rows,
            )

            return columns, rows

    def _register_table_callbacks(self) -> None:
        """
        Register schema synchronization and edit normalization callbacks.
        """

        @dash.callback(
            dash.Output(
                self.ids.bead_table,
                "columns",
                allow_duplicate=True,
            ),
            dash.Output(
                self.ids.bead_table,
                "data",
                allow_duplicate=True,
            ),
            dash.Input(self.page.ids.Parameters.mie_model, "value"),
            dash.State(self.ids.bead_table, "data"),
            dash.State(self.page.ids.Parameters.wavelength_nm, "value"),
            prevent_initial_call=True,
        )
        def sync_table_schema_from_model(
            mie_model: Any,
            current_rows: list[dict[str, Any]] | None,
            wavelength_nm: Any,
        ) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
            resolved_mie_model = parameters.table.resolve_mie_model(mie_model)

            next_columns, next_rows = (
                ScatteringCalibrationStandardTable.build_state_for_model_selection(
                    mie_model=resolved_mie_model,
                    current_rows=current_rows,
                    wavelength_nm=wavelength_nm,
                )
            )

            logger.debug(
                "sync_table_schema_from_model returning resolved_mie_model=%r "
                "column_count=%d row_count=%d",
                resolved_mie_model,
                len(next_columns),
                len(next_rows),
            )

            return next_columns, next_rows

        @dash.callback(
            dash.Output(
                self.ids.bead_table,
                "data",
                allow_duplicate=True,
            ),
            dash.Input(self.ids.bead_table, "data_timestamp"),
            dash.State(self.page.ids.Parameters.mie_model, "value"),
            dash.State(self.ids.bead_table, "data"),
            dash.State(self.page.ids.Parameters.wavelength_nm, "value"),
            prevent_initial_call=True,
        )
        def normalize_table_after_user_edit(
            data_timestamp: Any,
            mie_model: Any,
            current_rows: list[dict[str, Any]] | None,
            wavelength_nm: Any,
        ) -> list[dict[str, Any]]:
            logger.debug(
                "normalize_table_after_user_edit called with data_timestamp=%r "
                "mie_model=%r row_count=%r",
                data_timestamp,
                mie_model,
                None if current_rows is None else len(current_rows),
            )

            resolved_mie_model = parameters.table.resolve_mie_model(
                mie_model,
            )

            normalized_rows = ScatteringCalibrationStandardTable.normalize_rows(
                mie_model=resolved_mie_model,
                rows=current_rows,
                wavelength_nm=wavelength_nm,
            )

            logger.debug(
                "normalize_table_after_user_edit returning resolved_mie_model=%r "
                "row_count=%d",
                resolved_mie_model,
                len(normalized_rows),
            )

            return normalized_rows

    def _register_compute_model_callback(self) -> None:
        """
        Register standard coupling computation.
        """

        @dash.callback(
            dash.Output(
                self.ids.bead_table,
                "data",
                allow_duplicate=True,
            ),
            dash.Output(
                self.page.ids.State.page_state_store,
                "data",
                allow_duplicate=True,
            ),
            dash.Output(self.ids.rosetta_model_status, "children"),
            dash.Output(self.ids.rosetta_validation_plot, "children"),
            dash.Output(self.ids.rosetta_validation_review, "data"),
            dash.Output(self.ids.rosetta_apply_btn, "disabled"),
            dash.Output(self.ids.compute_model_status, "children"),
            dash.Output(self.ids.coupling_tabs, "active_tab"),
            dash.Input(self.ids.compute_model_btn, "n_clicks"),
            dash.Input(self.ids.rosetta_validate_btn, "n_clicks"),
            dash.Input(self.ids.rosetta_apply_btn, "n_clicks"),
            dash.State(self.ids.rosetta_validation_review, "data"),
            dash.State(self.page.ids.Parameters.mie_model, "value"),
            dash.State(self.ids.bead_table, "data"),
            dash.State(
                self.page.ids.Parameters.medium_refractive_index_custom, "value"
            ),
            dash.State(
                self.page.ids.Parameters.particle_refractive_index_custom, "value"
            ),
            dash.State(self.page.ids.Parameters.core_refractive_index_custom, "value"),
            dash.State(self.page.ids.Parameters.shell_refractive_index_custom, "value"),
            dash.State(self.page.ids.Parameters.wavelength_nm, "value"),
            dash.State(self.page.ids.Parameters.detector_numerical_aperture, "value"),
            dash.State(
                self.page.ids.Parameters.detector_cache_numerical_aperture, "value"
            ),
            dash.State(
                self.page.ids.Parameters.blocker_bar_numerical_aperture, "value"
            ),
            dash.State(self.page.ids.Parameters.detector_sampling, "value"),
            dash.State(self.page.ids.Parameters.detector_phi_angle_degree, "value"),
            dash.State(self.page.ids.Parameters.detector_gamma_angle_degree, "value"),
            dash.State(self.page.ids.Parameters.detector_configuration_preset, "value"),
            dash.State(
                self.page.ids.Parameters.detector_angular_weighting_json, "value"
            ),
            dash.State(self.page.ids.State.page_state_store, "data"),
            prevent_initial_call=True,
        )
        def compute_model(
            n_clicks: int,
            _validate_clicks: int,
            _apply_clicks: int,
            reviewed_suggestions: Any,
            mie_model: Any,
            current_rows: list[dict[str, Any]] | None,
            medium_refractive_index: Any,
            particle_refractive_index: Any,
            core_refractive_index: Any,
            shell_refractive_index: Any,
            wavelength_nm: Any,
            detector_numerical_aperture: Any,
            detector_cache_numerical_aperture: Any,
            blocker_bar_numerical_aperture: Any,
            detector_sampling: Any,
            detector_phi_angle_degree: Any,
            detector_gamma_angle_degree: Any,
            detector_configuration_preset: Any,
            detector_angular_weighting_json: Any,
            page_state_payload: Any,
        ) -> tuple[Any, ...]:
            logger.debug(
                "compute_model called with n_clicks=%r mie_model=%r row_count=%r",
                n_clicks,
                mie_model,
                None if current_rows is None else len(current_rows),
            )

            try:
                sampling = casting.as_required_int(detector_sampling, "detector_sampling")
                valid_sampling = sampling > 0 and float(detector_sampling) == sampling
            except (TypeError, ValueError, OverflowError):
                valid_sampling = False
            if not valid_sampling:
                return (
                    *(dash.no_update,) * 6,
                    "Enter a positive whole number for Detector sampling, then click Compute coupling again.",
                    dash.no_update,
                )

            resolved_mie_model = parameters.table.resolve_mie_model(
                mie_model,
            )

            resolved_medium_refractive_index = calibration_services.resolve_table_refractive_index(
                current_rows or [],
                column_name=parameters.table.COLUMN_MEDIUM_REFRACTIVE_INDEX,
                fallback_value=medium_refractive_index,
                wavelength_nm=wavelength_nm,
            )
            resolved_particle_refractive_index = calibration_services.resolve_table_refractive_index(
                current_rows or [],
                column_name=parameters.table.COLUMN_PARTICLE_REFRACTIVE_INDEX,
                fallback_value=particle_refractive_index,
                wavelength_nm=wavelength_nm,
            )
            resolved_core_refractive_index = calibration_services.resolve_table_refractive_index(
                current_rows or [],
                column_name=parameters.table.COLUMN_CORE_REFRACTIVE_INDEX,
                fallback_value=core_refractive_index,
                wavelength_nm=wavelength_nm,
            )
            resolved_shell_refractive_index = calibration_services.resolve_table_refractive_index(
                current_rows or [],
                column_name=parameters.table.COLUMN_SHELL_REFRACTIVE_INDEX,
                fallback_value=shell_refractive_index,
                wavelength_nm=wavelength_nm,
            )

            calibration_standard_parameters_payload = (
                ScatteringCalibrationStandardTable.build_parameters_payload(
                    mie_model=resolved_mie_model,
                    medium_refractive_index=resolved_medium_refractive_index,
                    particle_refractive_index=resolved_particle_refractive_index,
                    core_refractive_index=resolved_core_refractive_index,
                    shell_refractive_index=resolved_shell_refractive_index,
                    wavelength_nm=wavelength_nm,
                    detector_numerical_aperture=detector_numerical_aperture,
                    detector_cache_numerical_aperture=detector_cache_numerical_aperture,
                    blocker_bar_numerical_aperture=blocker_bar_numerical_aperture,
                    detector_sampling=detector_sampling,
                    detector_phi_angle_degree=detector_phi_angle_degree,
                    detector_gamma_angle_degree=detector_gamma_angle_degree,
                )
            )

            page_state = ScatteringPageState.from_dict(
                page_state_payload if isinstance(page_state_payload, dict) else None
            )

            triggered_id = dash.ctx.triggered_id
            compute_coupling = partial(
                ScatteringCalibrationStandardTable.compute_model_for_rows,
                mie_model=resolved_mie_model,
                medium_refractive_index=medium_refractive_index,
                particle_refractive_index=particle_refractive_index,
                core_refractive_index=core_refractive_index,
                shell_refractive_index=shell_refractive_index,
                wavelength_nm=wavelength_nm,
                detector_numerical_aperture=detector_numerical_aperture,
                detector_cache_numerical_aperture=detector_cache_numerical_aperture,
                blocker_bar_numerical_aperture=blocker_bar_numerical_aperture,
                detector_sampling=detector_sampling,
                detector_phi_angle_degree=detector_phi_angle_degree,
                detector_gamma_angle_degree=detector_gamma_angle_degree,
                detector_configuration_preset=detector_configuration_preset,
                detector_angular_weighting_json=detector_angular_weighting_json,
                logger=logger,
                raise_on_error=triggered_id == self.ids.compute_model_btn,
            )

            try:
                computed_rows = compute_coupling(current_rows=current_rows)
            except Exception as error:
                logger.exception("Scattering coupling computation failed.")
                detail = str(error).strip().splitlines()
                reason = detail[0][:220] if detail else type(error).__name__
                if isinstance(error, TypeError) and "incompatible function arguments" in reason:
                    reason = "The installed PyMieSim API is incompatible. RosettaX targets PyMieSim 6.0.4."
                return (
                    *(dash.no_update,) * 6,
                    f"Coupling computation failed. {reason} Previous results were not updated.",
                    "setup",
                )
            sizing_status, validation_plot, suggestions = "", build_validation_results(), None
            if triggered_id in (self.ids.rosetta_validate_btn, self.ids.rosetta_apply_btn):
                computed_rows, page_state, sizing_status, figure, suggestions = review_rosetta_assignments(
                    computed_rows=computed_rows,
                    page_state=page_state,
                    mie_model=resolved_mie_model,
                    compute_coupling=compute_coupling,
                    model_inputs=compute_coupling.keywords,
                    apply=triggered_id == self.ids.rosetta_apply_btn,
                    reviewed_suggestions=reviewed_suggestions,
                )
                validation_plot = build_validation_results(figure=figure)
                if suggestions is not None:
                    return dash.no_update, page_state.to_dict(), sizing_status, validation_plot, suggestions, False, "", dash.no_update
            else:
                evidence = page_state.rosetta_assignment_evidence
                model_settings = {field: compute_coupling.keywords[field] for field in VALIDATION_MODEL_FIELDS}
                if evidence and evidence.get("confirmed") and (
                    computed_rows != current_rows or evidence.get("validation_model_settings") != model_settings
                ):
                    evidence = dict(evidence, confirmed=False)
                    page_state = page_state.update(
                        rosetta_assignment_evidence=evidence,
                        scattering_peak_lines_payload=update_rosetta_assignment_overlays(
                            graph_payload=page_state.scattering_peak_lines_payload,
                            evidence=evidence,
                        ),
                        calibration_payload=None,
                        calibration_saved=False,
                    )

            page_state = page_state.update(
                scattering_parameters_payload=calibration_standard_parameters_payload,
                calibration_model_graph_payload=calibration_services.build_calibration_standard_mie_relation_figure_store(
                    mie_model=resolved_mie_model,
                    current_table_rows=computed_rows,
                    medium_refractive_index=resolved_medium_refractive_index,
                    particle_refractive_index=resolved_particle_refractive_index,
                    core_refractive_index=resolved_core_refractive_index,
                    shell_refractive_index=resolved_shell_refractive_index,
                    wavelength_nm=wavelength_nm,
                    detector_numerical_aperture=detector_numerical_aperture,
                    detector_cache_numerical_aperture=detector_cache_numerical_aperture,
                    blocker_bar_numerical_aperture=blocker_bar_numerical_aperture,
                    detector_sampling=detector_sampling,
                    detector_phi_angle_degree=detector_phi_angle_degree,
                    detector_gamma_angle_degree=detector_gamma_angle_degree,
                    detector_configuration_preset=detector_configuration_preset,
                    detector_angular_weighting_json=detector_angular_weighting_json,
                    simulated_curve_point_count=self.simulated_curve_point_count,
                    logger=logger,
                ),
                calibration_diameter_peak_graph_payload=calibration_services.build_calibration_standard_diameter_peak_position_figure(
                    current_table_rows=computed_rows,
                    mie_model=resolved_mie_model,
                ).to_dict(),
            )

            logger.debug(
                "compute_model returning resolved_mie_model=%r row_count=%d",
                resolved_mie_model,
                len(computed_rows),
            )

            status, active_tab = "", dash.no_update
            if triggered_id == self.ids.compute_model_btn:
                if self._has_coupling_plot(page_state=page_state):
                    active_tab = "results"
                else:
                    if any(row.get("expected_coupling") for row in computed_rows):
                        status = "Coupling was computed, but the Results plot could not be built."
                    else:
                        status = "Enter a positive bead diameter for at least one standard and compute again."
            return computed_rows, page_state.to_dict(), sizing_status, validation_plot, None, True, status, active_tab

    def _register_post_compute_cleanup_callback(self) -> None:
        """
        Clear table selection after standard coupling computation.
        """

        @dash.callback(
            dash.Output(self.ids.bead_table, "active_cell"),
            dash.Output(self.ids.bead_table, "selected_cells"),
            dash.Input(self.ids.compute_model_btn, "n_clicks"),
            prevent_initial_call=True,
        )
        def clear_table_selection_after_compute(
            _n_clicks: int,
        ) -> tuple[None, list]:
            logger.debug(
                "Clearing scattering calibration standard table selection after "
                "Compute coupling."
            )

            return None, []
