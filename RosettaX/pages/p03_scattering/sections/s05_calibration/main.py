import dash
import dash_bootstrap_components as dbc
import logging
import plotly.graph_objs as go
from . import services
from RosettaX.pages.p03_scattering.state import ScatteringPageState
from RosettaX.ui import WorkflowStep
from RosettaX.utils import RuntimeConfig, plottings, styling, ui_forms
from RosettaX.workflow.parameters.table import resolve_mie_model
from RosettaX.workflow.plotting import PlotOptions
from RosettaX.workflow.plotting.uncertainty import adjust_fit_bars_for_axis
from RosettaX.workflow.scattering.rosetta_assignment import (
    VALIDATION_MODEL_FIELDS,
    rosetta_confirmed_rows,
    rosetta_validation_materials,
)
from typing import Any

logger = logging.getLogger(__name__)


def build_scattering_graph_panel_card(
    *,
    color_name: str,
    graph_min_width_px: int,
    title: str,
    subtitle: str,
    tooltip_target_id: str,
    tooltip_id: str,
    tooltip_text: str,
    graph_id: str,
    plot_options_id: str,
    default_plot_options: list[str],
    footer_content: Any,
    graph_style: dict[str, Any],
) -> dash.html.Div:
    """
    Build the graph and its controls within the calibration section.
    """
    card_children = []
    if title:
        card_children.append(
            dash.html.Div(
                ui_forms.build_title_with_info(
                    title=title,
                    tooltip_target_id=tooltip_target_id,
                    tooltip_id=tooltip_id,
                    tooltip_text=tooltip_text,
                    subtitle=subtitle,
                    title_style_overrides={"fontSize": "0.98rem"},
                ),
                style={"marginBottom": "8px"},
            )
        )
    card_children.append(
        dash.html.Div(
            [
                dash.dcc.Loading(
                    dash.dcc.Graph(
                        responsive=True,
                        id=graph_id,
                        style=graph_style,
                        config=styling.PLOTLY_GRAPH_CONFIG,
                    ),
                    type="circle",
                    color="#0d6efd",
                    delay_show=150,
                ),
                PlotOptions.build_component(
                    component_id=plot_options_id,
                    value=default_plot_options,
                ),
            ],
            style={
                "overflow": "visible",
            },
        )
    )

    if footer_content is not None:
        card_children.append(
            dash.html.Div(
                footer_content,
                style={
                    "opacity": 0.95,
                    "paddingTop": "12px",
                },
            )
        )

    return dash.html.Div(card_children, style={"flex": "1 1 0", "minWidth": f"min(100%, {graph_min_width_px}px)"})


class Calibration:
    """
    Scattering instrument response fit section.

    Responsibilities
    ----------------
    - Render the instrument response fit action area.
    - Display the instrument response graph.
    - Display the calibration standard Mie relation graph.
    - Provide independent x and y log scale controls for both graphs.
    - Delegate the scattering calibration workflow to the service layer.
    - Resolve the measured detector channel from the selected peak process.
    - Store graph payloads and calibration payload in page state.

    Table ownership
    ---------------
    This section does not render the calibration standard table and does not
    compute modeled standard coupling. The dedicated table section owns those
    actions. This section reads the table during fitting and converts the
    standard data into a saved scattering calibration object.
    """

    workflow_step = WorkflowStep(
        title="Create calibration",
        description=(
            "Match detected peak positions to the computed coupling values and fit the "
            "scattering calibration relation."
        ),
        hover_description=(
            "This section fits the relation between the measured standard peak "
            "positions and the modeled coupling values in watts from the calibration "
            "standard table."
        ),
    )

    simulated_curve_point_count = 200
    graph_min_width_px = 760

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

        self.header_tooltip_target_id = f"{self.ids.calibrate_btn}-section-info-target"
        self.header_tooltip_id = f"{self.ids.calibrate_btn}-section-info-tooltip"

        self.compute_model_tooltip_target_id = (
            f"{self.ids.calibrate_btn}-compute-model-info-target"
        )
        self.compute_model_tooltip_id = (
            f"{self.ids.calibrate_btn}-compute-model-info-tooltip"
        )

        self.instrument_response_tooltip_target_id = (
            f"{self.ids.graph_calibration}-info-target"
        )
        self.instrument_response_tooltip_id = (
            f"{self.ids.graph_calibration}-info-tooltip"
        )

        self.mie_relation_tooltip_target_id = f"{self.ids.graph_model}-info-target"
        self.mie_relation_tooltip_id = f"{self.ids.graph_model}-info-tooltip"

        logger.debug(
            "Initialized Scattering Calibration section with page=%r",
            page,
        )

    def get_layout(self) -> dbc.Card:
        """
        Build the scattering instrument response calibration layout.
        """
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
        return dbc.CardHeader(
            [
                ui_forms.build_title_with_info(
                    title=f"{self.section_number}. {self.workflow_step.title}",
                    tooltip_target_id=self.header_tooltip_target_id,
                    tooltip_id=self.header_tooltip_id,
                    tooltip_text=self.workflow_step.tooltip_text,
                ),
            ],
            style=ui_forms.build_workflow_section_header_style(
                color_name=self.card_color,
            ),
        )

    @staticmethod
    def _resolve_bead_table_output(
        next_bead_table_data: Any,
    ) -> Any:
        """
        Preserve the current table when calibration does not return replacement rows.
        """
        if next_bead_table_data is None:
            return dash.no_update

        return next_bead_table_data

    def _build_body(self) -> dbc.CardBody:
        """
        Build the section body.
        """
        return dbc.CardBody(
            [
                dash.html.Details(
                    [
                        dash.html.Summary("Bead uncertainty (optional)", className="fw-semibold"),
                        dash.html.P(
                            "Use the standard uncertainty (1σ) of each certified mean, not the spread of individual beads. "
                            "Leave unknown values blank. Only entered contributions appear in the teal band.",
                            className="small text-body-secondary mt-2 mb-2",
                        ),
                        dbc.Row([
                            dbc.Col(
                                [
                                    dbc.Label(label, html_for=self.ids.bead_uncertainty(field=field)),
                                    dbc.Input(
                                        id=self.ids.bead_uncertainty(field=field), type="text",
                                        placeholder=example, debounce=True,
                                    ),
                                ],
                                id=self.ids.bead_uncertainty(field=field + "-group"),
                                xs=12, md=True, style={"display": "none"} if field == "shell_index_sd" else {},
                            )
                            for field, label, example in (
                                ("diameter_percent", "Diameter (%)", "e.g. 1.5"),
                                ("index_sd", "Particle or core RI (absolute)", "e.g. 0.003"),
                                ("shell_index_sd", "Shell RI (absolute)", "e.g. 0.002"),
                            )
                        ], className="g-2"),
                        dash.html.Div(
                            "Diameter errors are independent between sizes. Each material’s refractive index (RI) "
                            "is shared across sizes. Core and shell dimensions scale together. Recreate the calibration after edits.",
                            className="small text-body-secondary mt-2",
                        ),
                    ],
                    className="border rounded-3 bg-body-tertiary p-3 mb-3",
                ),
                self._build_action_panel(),
                dash.html.Div(
                    style={
                        "height": "18px",
                    },
                ),
                self._build_graph_block(),
                dash.html.Div(
                    style={
                        "height": "12px",
                    },
                ),
                dash.html.Div(
                    id=self.ids.apply_status,
                    style={
                        "marginTop": "8px",
                    },
                ),
            ],
            style=ui_forms.build_workflow_section_body_style(),
        )

    def _build_action_panel(self) -> dash.html.Div:
        """
        Build the instrument response computation action panel.
        """
        return dash.html.Div(
            [
                dbc.Button(
                    "Create calibration",
                    id=self.ids.calibrate_btn,
                    n_clicks=0,
                    color="primary",
                ),
                ui_forms.build_info_badge(
                    tooltip_target_id=self.compute_model_tooltip_target_id,
                ),
                dbc.Tooltip(
                    (
                        "Fit measured peak positions against modeled coupling with the intercept fixed at zero."
                    ),
                    id=self.compute_model_tooltip_id,
                    target=self.compute_model_tooltip_target_id,
                    placement="right",
                ),
            ],
            style={
                "display": "flex",
                "alignItems": "center",
                "justifyContent": "flex-start",
                "gap": "0px",
                "overflow": "visible",
            },
        )

    def _build_graph_block(self) -> dash.html.Div:
        """
        Build the instrument response graph panel.
        """
        return self._build_graph_panel_card(
            title="",
            subtitle="Measured standard signal mapped to coupling [W].",
            tooltip_target_id=self.instrument_response_tooltip_target_id,
            tooltip_id=self.instrument_response_tooltip_id,
            tooltip_text=(
                "This graph shows the fitted relation between measured "
                "standard peak intensity and modeled coupling in watts. "
                "Horizontal bars and amber shading show 95% confidence limits for mean signal at fixed coupling. Optional teal shading shows approximate 95% coupling limits from bead properties alone at fixed signal."
            ),
            graph_id=self.ids.graph_calibration,
            plot_options_id=self.ids.instrument_response_plot_options,
            default_plot_options=[],
            footer_content=self._build_instrument_response_footer(),
        )

    def _build_graph_panel_card(
        self,
        *,
        title: str,
        subtitle: str,
        tooltip_target_id: str,
        tooltip_id: str,
        tooltip_text: str,
        graph_id: str,
        plot_options_id: str,
        default_plot_options: list[str],
        footer_content: Any,
    ) -> dash.html.Div:
        """
        Build the graph panel contents.
        """
        return build_scattering_graph_panel_card(
            color_name=self.card_color,
            graph_min_width_px=self.graph_min_width_px,
            title=title,
            subtitle=subtitle,
            tooltip_target_id=tooltip_target_id,
            tooltip_id=tooltip_id,
            tooltip_text=tooltip_text,
            graph_id=graph_id,
            plot_options_id=plot_options_id,
            default_plot_options=default_plot_options,
            footer_content=footer_content,
            graph_style=self._build_graph_style(),
        )

    @staticmethod
    def _resolve_graph_height(
        runtime_config_data: Any = None,
    ) -> str:
        runtime_config = RuntimeConfig.from_dict(
            runtime_config_data if isinstance(runtime_config_data, dict) else None
        )

        return runtime_config.get_graph_height()

    def _build_graph_style(
        self,
        runtime_config_data: Any = None,
    ) -> dict[str, Any]:
        return {
            **styling.PLOTLY_GRAPH_STYLE,
            "height": self._resolve_graph_height(runtime_config_data),
            "width": "100%",
        }

    def _build_instrument_response_footer(self) -> dash.html.Div:
        """
        Build the instrument response card footer with fit outputs.
        """
        return dash.html.Div(
            [
                self._build_fit_metric(
                    "Gain [a.u./W]",
                    self.ids.slope_out,
                ),
                self._build_fit_metric(
                    "Offset [a.u.]",
                    self.ids.intercept_out,
                ),
                self._build_fit_metric(
                    "Signal R²",
                    self.ids.r_squared_out,
                ),
            ],
            className="calibration-fit-metrics",
        )

    def _build_fit_metric(
        self,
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
                        "overflowWrap": "anywhere",
                    },
                ),
            ],
            style=ui_forms.build_metric_box_style(),
        )

    @staticmethod
    def style_calibration_figure(
        *,
        figure: go.Figure,
        runtime_config_data: Any = None,
    ) -> go.Figure:
        """
        Apply shared graph layout settings.
        """
        runtime_config = RuntimeConfig.from_dict(
            runtime_config_data if isinstance(runtime_config_data, dict) else None
        )

        visualization_settings = plottings.resolve_runtime_visualization_settings(
            runtime_config,
        )

        label_position = str(visualization_settings["annotation_text_position"])
        return plottings.apply_calibration_chart_style(
            figure,
            marker_size=float(visualization_settings["default_marker_size"]),
            marker_opacity=float(visualization_settings["default_marker_opacity"]),
            line_width=float(visualization_settings["default_line_width"]),
            font_size=float(visualization_settings["default_font_size"]),
            tick_size=float(visualization_settings["default_tick_size"]),
            show_grid=bool(visualization_settings["show_grid"]),
            legend_vertical_anchor=str(
                visualization_settings["legend_vertical_anchor"]
            ),
            annotation_text_position=label_position,
            margin={
                "l": 70,
                "r": 24,
                "t": 70,
                "b": 70,
            },
            clear_title_text=False,
        )

    def _axis_type_from_toggle(
        self,
        value: Any,
    ) -> str:
        """
        Resolve Plotly axis type from a Dash checklist value.
        """
        if isinstance(value, list) and any(
            value_name in value
            for value_name in (
                "log",
                PlotOptions.x_log_value,
                PlotOptions.y_log_value,
            )
        ):
            return "log"

        return "linear"

    def _apply_axis_scales(
        self,
        *,
        figure: go.Figure,
        x_log_value: Any,
        y_log_value: Any,
    ) -> go.Figure:
        """
        Apply x and y axis scale controls to a figure.
        """
        figure.update_xaxes(
            type=self._axis_type_from_toggle(
                x_log_value,
            )
        )

        figure.update_yaxes(
            type=self._axis_type_from_toggle(
                y_log_value,
            )
        )

        adjust_fit_bars_for_axis(figure=figure)
        return figure

    def _apply_plot_options_axis_scales(
        self,
        *,
        figure: go.Figure,
        plot_options: Any,
    ) -> go.Figure:
        """Apply shared PlotOptions axis values to a figure."""
        selected_options = plot_options if isinstance(plot_options, list) else []
        figure.update_xaxes(
            type=("log" if PlotOptions.x_log_value in selected_options else "linear")
        )
        figure.update_yaxes(
            type=("log" if PlotOptions.y_log_value in selected_options else "linear")
        )
        adjust_fit_bars_for_axis(figure=figure)
        return figure

    def _resolve_calibration_detector_column(
        self,
        *,
        selected_peak_process_name: Any,
        detector_dropdown_ids: list[dict[str, Any]],
        detector_dropdown_values: list[Any],
    ) -> Any:
        """
        Resolve the measured detector column used for the instrument response.

        Resolution order
        ----------------
        - primary: used by 1D peak scripts.
        - scattering: used by 2D scripts with a named scattering channel (e.g. Rosetta Script).
        - scattering_axis: used by newer 2D scripts with semantic channel names.
        - x_axis: used by newer generic 2D scripts.
        - x: used by older 2D scripts.
        """
        selected_peak_process_name_string = (
            ""
            if selected_peak_process_name is None
            else str(selected_peak_process_name)
        )

        channel_values: dict[str, Any] = {}

        for detector_dropdown_id, detector_dropdown_value in zip(
            detector_dropdown_ids or [],
            detector_dropdown_values or [],
            strict=False,
        ):
            if not isinstance(detector_dropdown_id, dict):
                continue

            if detector_dropdown_id.get("process") != selected_peak_process_name_string:
                continue

            channel_name = detector_dropdown_id.get("channel")

            if not channel_name:
                continue

            channel_values[str(channel_name)] = detector_dropdown_value

        logger.debug(
            "Resolved scattering instrument response channel_values=%r "
            "for selected_peak_process_name=%r",
            channel_values,
            selected_peak_process_name_string,
        )

        if "primary" in channel_values:
            return channel_values["primary"]

        if "scattering" in channel_values:
            return channel_values["scattering"]

        if "scattering_axis" in channel_values:
            return channel_values["scattering_axis"]

        if "x_axis" in channel_values:
            return channel_values["x_axis"]

        if "x" in channel_values:
            return channel_values["x"]

        return None

    def register_callbacks(self) -> None:
        """
        Register calibration callbacks.
        """
        logger.debug("Registering Scattering Calibration callbacks.")

        self._register_graph_style_callback()
        self._register_fit_calibration_callback()

        @dash.callback(
            dash.Output(self.ids.bead_uncertainty(field="shell_index_sd-group"), "style"),
            dash.Input(self.page.ids.Parameters.mie_model, "value"),
        )
        def hide_shell_uncertainty(mie_model):
            """Show shell uncertainty only for layered standards."""
            return {} if resolve_mie_model(mie_model) == "Core/Shell Sphere" else {"display": "none"}

        self._register_left_graph_callback()
        self._register_right_graph_callback()

    def _register_graph_style_callback(self) -> None:
        """
        Register the graph style callback.
        """

        @dash.callback(
            dash.Output(self.ids.graph_calibration, "style"),
            dash.Output(self.ids.graph_model, "style"),
            dash.Input("runtime-config-store", "data"),
            prevent_initial_call=False,
        )
        def update_graph_styles(
            runtime_config_data: Any,
        ) -> tuple[dict[str, Any], dict[str, Any]]:
            graph_style = self._build_graph_style(
                runtime_config_data,
            )

            return graph_style, dict(graph_style)

    def _register_fit_calibration_callback(self) -> None:
        """
        Register the scattering instrument response fit callback.
        """

        @dash.callback(
            dash.Output(
                self.page.ids.State.page_state_store,
                "data",
                allow_duplicate=True,
            ),
            dash.Output(
                self.ids.bead_table,
                "data",
                allow_duplicate=True,
            ),
            dash.Output(self.ids.slope_out, "children"),
            dash.Output(self.ids.intercept_out, "children"),
            dash.Output(self.ids.r_squared_out, "children"),
            dash.Output(self.ids.apply_status, "children"),
            dash.Input(self.ids.calibrate_btn, "n_clicks"),
            dash.State(self.ids.bead_uncertainty(field="diameter_percent"), "value"),
            dash.State(self.ids.bead_uncertainty(field="index_sd"), "value"),
            dash.State(self.ids.bead_uncertainty(field="shell_index_sd"), "value"),
            dash.State(self.page.ids.State.page_state_store, "data"),
            dash.State(self.page.ids.Scattering.process_dropdown, "value"),
            dash.State(
                self.page.ids.Scattering.process_detector_dropdown_pattern(),
                "id",
            ),
            dash.State(
                self.page.ids.Scattering.process_detector_dropdown_pattern(),
                "value",
            ),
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
            prevent_initial_call=True,
        )
        def fit_scattering_instrument_response(
            n_clicks: int,
            diameter_percent: str | None,
            index_sd: str | None,
            shell_index_sd: str | None,
            page_state_payload: Any,
            selected_peak_process_name: Any,
            detector_dropdown_ids: list[dict[str, Any]],
            detector_dropdown_values: list[Any],
            mie_model: Any,
            bead_table_data: Any,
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
        ) -> tuple[Any, Any, Any, Any, Any, Any]:
            del n_clicks

            page_state = ScatteringPageState.from_dict(
                page_state_payload if isinstance(page_state_payload, dict) else None
            )

            detector_column = self._resolve_calibration_detector_column(
                selected_peak_process_name=selected_peak_process_name,
                detector_dropdown_ids=detector_dropdown_ids,
                detector_dropdown_values=detector_dropdown_values,
            )

            logger.debug(
                "fit_scattering_instrument_response called with uploaded_fcs_path=%r "
                "selected_peak_process_name=%r resolved_detector_column=%r "
                "mie_model=%r table_row_count=%r",
                page_state.uploaded_fcs_path,
                selected_peak_process_name,
                detector_column,
                mie_model,
                None if bead_table_data is None else len(bead_table_data),
            )

            confirmed_rows = rosetta_confirmed_rows(
                current_rows=bead_table_data, evidence=page_state.rosetta_assignment_evidence,
            )
            model_inputs = locals()
            model_settings = {field: model_inputs[field] for field in VALIDATION_MODEL_FIELDS}
            model_settings["mie_model"] = resolve_mie_model(mie_model)
            evidence = page_state.rosetta_assignment_evidence or {}
            if (
                evidence.get("validation_model_settings") != model_settings
                or evidence.get("validation_materials") != rosetta_validation_materials(rows=bead_table_data)
            ):
                confirmed_rows = None

            result = services.run_scattering_calibration(
                bead_uncertainties={
                    "diameter_percent": diameter_percent, "index_sd": index_sd, "shell_index_sd": shell_index_sd,
                },
                uploaded_fcs_path=page_state.uploaded_fcs_path,
                detector_column=detector_column,
                mie_model=mie_model,
                bead_table_data=bead_table_data,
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
                force_zero_intercept=True,
                simulated_curve_point_count=self.simulated_curve_point_count,
                logger=logger,
            )

            (
                instrument_response_graph_payload,
                calibration_standard_mie_graph_payload,
                calibration_payload,
                next_bead_table_data,
                slope_text,
                intercept_text,
                r_squared_text,
                apply_status,
            ) = result.to_tuple()

            if calibration_payload is not None:
                apply_status = dash.html.Div([
                    dash.html.Strong(result.fit_summary),
                    dash.html.Div(apply_status, className="text-body-secondary small mt-1"),
                ], role="status")

            if calibration_payload is not None and confirmed_rows is not None:
                metadata = calibration_payload.setdefault("metadata", {})
                metadata["rosetta_size_assignment"] = {
                    "method": "Configured detector coupling with bootstrap and holdout checks",
                    "supported_peak_count": confirmed_rows,
                    "unresolved_peak_count": len(page_state.rosetta_assignment_evidence["rows"]) - confirmed_rows,
                }

            page_state = page_state.update(
                calibration_graph_payload=instrument_response_graph_payload,
                calibration_model_graph_payload=calibration_standard_mie_graph_payload,
                calibration_payload=calibration_payload,
            )

            logger.debug(
                "fit_scattering_instrument_response stored calibration payload keys=%r",
                (
                    list(calibration_payload.keys())
                    if isinstance(calibration_payload, dict)
                    else type(calibration_payload).__name__
                ),
            )

            return (
                page_state.to_dict(),
                self._resolve_bead_table_output(next_bead_table_data),
                slope_text,
                intercept_text,
                r_squared_text,
                ui_forms.build_diagnostics_message(
                    message=apply_status, source="Create scattering calibration", severity="error",
                ) if apply_status and calibration_payload is None else apply_status,
            )

    def _register_left_graph_callback(self) -> None:
        """
        Register instrument response graph reconstruction callback.
        """

        @dash.callback(
            dash.Output(self.ids.graph_calibration, "figure"),
            dash.Input(self.page.ids.State.page_state_store, "data"),
            dash.Input(self.ids.instrument_response_plot_options, "value"),
            dash.State("runtime-config-store", "data"),
            prevent_initial_call=False,
        )
        def update_left_graph(
            page_state_payload: Any,
            plot_options: Any,
            runtime_config_data: Any,
        ) -> go.Figure:
            page_state = ScatteringPageState.from_dict(
                page_state_payload if isinstance(page_state_payload, dict) else None
            )

            stored_figure = page_state.calibration_graph_payload

            logger.debug(
                "update_left_graph called with stored_figure_type=%s plot_options=%r",
                type(stored_figure).__name__,
                plot_options,
            )

            if not stored_figure:
                figure = plottings._make_info_figure(
                    "Click Compute coupling to generate the instrument response graph."
                )

            else:
                try:
                    figure = go.Figure(
                        stored_figure,
                    )

                except Exception:
                    logger.exception(
                        "Failed to reconstruct instrument response graph from stored_figure=%r",
                        stored_figure,
                    )

                    figure = plottings._make_info_figure(
                        "Failed to render instrument response graph."
                    )

            figure = self._apply_plot_options_axis_scales(
                figure=figure,
                plot_options=plot_options,
            )

            return self.style_calibration_figure(
                figure=figure,
                runtime_config_data=runtime_config_data,
            )

    def _register_right_graph_callback(self) -> None:
        """
        Register calibration standard Mie relation graph reconstruction callback.
        """

        @dash.callback(
            dash.Output(self.ids.graph_model, "figure"),
            dash.Input(self.page.ids.State.page_state_store, "data"),
            dash.Input(self.ids.mie_relation_plot_options, "value"),
            dash.State("runtime-config-store", "data"),
            prevent_initial_call=False,
        )
        def update_right_graph(
            page_state_payload: Any,
            plot_options: Any,
            runtime_config_data: Any,
        ) -> go.Figure:
            page_state = ScatteringPageState.from_dict(
                page_state_payload if isinstance(page_state_payload, dict) else None
            )

            stored_figure = page_state.calibration_model_graph_payload

            logger.debug(
                "update_right_graph called with stored_figure_type=%s plot_options=%r",
                type(stored_figure).__name__,
                plot_options,
            )

            if not stored_figure:
                figure = plottings._make_info_figure(
                    "No data yet."
                )

            else:
                try:
                    figure = go.Figure(
                        stored_figure,
                    )

                except Exception:
                    logger.exception(
                        "Failed to reconstruct calibration standard Mie relation graph "
                        "from stored_figure=%r",
                        stored_figure,
                    )

                    figure = plottings._make_info_figure(
                        "Could not render graph."
                    )

            figure = self._apply_plot_options_axis_scales(
                figure=figure,
                plot_options=plot_options,
            )

            figure = self.style_calibration_figure(
                figure=figure,
                runtime_config_data=runtime_config_data,
            )
            return services.overlay_measured_peaks(
                figure=figure,
                peak_payload=page_state.calibration_diameter_peak_graph_payload,
            )
