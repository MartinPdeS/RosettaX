"""Scattering target controls and Mie preview for the input-file section."""

import dash
import dash_bootstrap_components as dbc
from RosettaX.pages.p04_calibrate.sections.s02_calibration_picker import services
from RosettaX.utils import RuntimeConfig, ui_forms
from RosettaX.workflow import apply_calibration, plotting, scattering
from typing import Any


class TargetModelLayout:
    """Build the controls for converting scattering measurements to diameter.

    Parameters
    ----------
    ids : object
        Component IDs shared with the target-model and histogram callbacks.
    """

    def __init__(self, *, ids: Any) -> None:
        self.ids = ids
        self.target_graph_tooltip_target_id = (
            f"{self.ids.target_mie_relation_graph}-info-target"
        )
        self.target_graph_tooltip_id = (
            f"{self.ids.target_mie_relation_graph}-info-tooltip"
        )

    def build_layout(self) -> dash.html.Div:
        """
        Build target particle model controls shown for scattering calibration.
        """
        return dash.html.Div(
            [
                dash.html.Div(
                    [
                        self._build_target_model_controls_panel(),
                        self._build_target_mie_relation_preview_panel(),
                    ],
                    style={
                        "display": "flex",
                        "gap": "18px",
                        "alignItems": "stretch",
                        "width": "100%",
                        "flexWrap": "wrap",
                        "overflow": "visible",
                    },
                ),
            ],
            id=self.ids.scattering_target_model_container,
            className="mt-3",
            style=services.build_scattering_target_model_container_style(
                is_visible=False,
            ),
        )

    def _build_target_model_controls_panel(self) -> dash.html.Section:
        """
        Build the target model form controls panel.
        """
        panel_tooltip_target_id = (
            f"{self.ids.target_model_preset}-model-parameters-info-target"
        )
        panel_tooltip_id = (
            f"{self.ids.target_model_preset}-model-parameters-info-tooltip"
        )

        return dash.html.Section(
            [
                dash.html.Div(
                    [
                        dash.html.Label("Model preset", htmlFor=self.ids.target_model_preset, className="mb-0"),
                        ui_forms.build_info_badge(tooltip_target_id=panel_tooltip_target_id),
                        dbc.Tooltip("Choose Custom to edit the particle model.", target=panel_tooltip_target_id, id=panel_tooltip_id),
                        ui_forms.persistent_dropdown(
                            id=self.ids.target_model_preset,
                            options=apply_calibration.scattering.build_scattering_target_model_preset_options(
                                include_empty_option=True,
                                empty_label="Select",
                            ),
                            value="",
                            clearable=False,
                            searchable=False,
                            style={
                                "width": "220px",
                            },
                        ),
                    ],
                    className="d-flex align-items-center flex-wrap gap-2",
                ),
                dash.html.Div(
                    [
                        ui_forms.build_inline_row(
                            label="Particle type:",
                            control=ui_forms.persistent_dropdown(
                                id=self.ids.target_mie_model,
                                options=scattering.ModelConfiguration.mie_model_options,
                                value="Solid Sphere",
                                clearable=False,
                                searchable=False,
                                style={
                                    "width": "220px",
                                },
                            ),
                            label_width_px=230,
                            margin_top=True,
                        ),
                        self._build_numeric_input_row(
                            label="Medium refractive index:",
                            component_id=self.ids.target_medium_refractive_index,
                            value=1.333,
                            min_value=1.0,
                            max_value=2.5,
                            step=0.001,
                        ),
                        self._build_solid_sphere_parameters(),
                        self._build_core_shell_parameters(),
                        self._build_monotonic_advanced_controls(),
                    ],
                    id=self.ids.target_model_details_container,
                    style=services.build_scattering_target_model_container_style(
                        is_visible=False,
                    ),
                ),
            ],
            style={"flex": "1 1 460px", "minWidth": 0},
        )

    def _build_solid_sphere_parameters(self) -> dash.html.Div:
        """
        Build solid sphere target parameter controls.
        """
        return dash.html.Div(
            [
                self._build_numeric_input_row(
                    label="Particle refractive index:",
                    component_id=self.ids.target_particle_refractive_index,
                    value=1.39,
                    min_value=1.0,
                    max_value=2.5,
                    step=0.001,
                ),
                self._build_numeric_input_row(
                    label="Particle diameter min [nm]:",
                    component_id=self.ids.target_solid_sphere_diameter_min_nm,
                    value=30,
                    min_value=1,
                    step=1,
                ),
                self._build_numeric_input_row(
                    label="Particle diameter max [nm]:",
                    component_id=self.ids.target_solid_sphere_diameter_max_nm,
                    value=1000,
                    min_value=1,
                    step=1,
                ),
                self._build_numeric_input_row(
                    label="Particle diameter points:",
                    component_id=self.ids.target_solid_sphere_diameter_count,
                    value=500,
                    min_value=2,
                    step=1,
                ),
            ],
            id=self.ids.target_solid_sphere_parameter_container,
            style=services.build_target_parameter_container_style(
                is_visible=True,
            ),
        )

    def _build_core_shell_parameters(self) -> dash.html.Div:
        """
        Build core shell target parameter controls.
        """
        return dash.html.Div(
            [
                self._build_numeric_input_row(
                    label="Core refractive index:",
                    component_id=self.ids.target_core_refractive_index,
                    value=1.37,
                    min_value=1.0,
                    max_value=2.5,
                    step=0.001,
                ),
                self._build_numeric_input_row(
                    label="Shell refractive index:",
                    component_id=self.ids.target_shell_refractive_index,
                    value=1.46,
                    min_value=1.0,
                    max_value=2.5,
                    step=0.001,
                ),
                self._build_numeric_input_row(
                    label="Shell thickness [nm]:",
                    component_id=self.ids.target_shell_thickness_nm,
                    value=5,
                    min_value=0,
                    step=1,
                ),
                self._build_numeric_input_row(
                    label="Core diameter min [nm]:",
                    component_id=self.ids.target_core_shell_core_diameter_min_nm,
                    value=30,
                    min_value=1,
                    step=1,
                ),
                self._build_numeric_input_row(
                    label="Core diameter max [nm]:",
                    component_id=self.ids.target_core_shell_core_diameter_max_nm,
                    value=1000,
                    min_value=1,
                    step=1,
                ),
                self._build_numeric_input_row(
                    label="Core diameter points:",
                    component_id=self.ids.target_core_shell_core_diameter_count,
                    value=500,
                    min_value=2,
                    step=1,
                ),
            ],
            id=self.ids.target_core_shell_parameter_container,
            style=services.build_target_parameter_container_style(
                is_visible=False,
            ),
        )

    def _build_monotonic_advanced_controls(self) -> dash.html.Div:
        """
        Build advanced controls for non-monotonic target Mie relations.
        """
        return dash.html.Div(
            [
                ui_forms.build_inline_row(
                    label="Advanced mode:",
                    control=dbc.Checklist(
                        id=self.ids.target_monotonic_advanced_toggle,
                        options=[
                            {
                                "label": "Show smoothing options",
                                "value": "enabled",
                            },
                        ],
                        value=["enabled"],
                        switch=True,
                        style={
                            "paddingTop": "2px",
                        },
                    ),
                    label_width_px=230,
                    margin_top=True,
                ),
                dash.html.Div(
                    [
                        ui_forms.build_inline_row(
                            label="Smoothing kernel:",
                            control=dbc.Checklist(
                                id=self.ids.target_monotonic_smoothing_toggle,
                                options=[
                                    {
                                        "label": "Use Gaussian smoothing",
                                        "value": "enabled",
                                    },
                                ],
                                value=["enabled"],
                                switch=True,
                                style={
                                    "paddingTop": "2px",
                                },
                            ),
                            label_width_px=230,
                            margin_top=True,
                        ),
                        self._build_numeric_input_row(
                            label="Kernel sigma [points]:",
                            component_id=self.ids.target_monotonic_smoothing_sigma_points,
                            value=20.0,
                            input_type="text",
                        ),
                    ],
                    id=self.ids.target_monotonic_advanced_container,
                    style=services.build_target_parameter_container_style(
                        is_visible=True,
                    ),
                ),
            ]
        )

    def _build_target_mie_relation_preview_panel(self) -> dash.html.Section:
        """
        Build the target Mie relation preview panel.
        """
        return dash.html.Section(
            [
                ui_forms.build_title_with_info(
                    title="Target Mie relation preview",
                    tooltip_target_id=self.target_graph_tooltip_target_id,
                    tooltip_id=self.target_graph_tooltip_id,
                    tooltip_text=(
                        "This preview shows the target Mie relation used for "
                        "diameter inversion. If the full relation is not monotonic, "
                        "RosettaX automatically selects the left-most monotonic branch."
                    ),
                    subtitle="Full relation and selected monotonic branch when needed.",
                    title_style_overrides={
                        "fontSize": "0.98rem",
                    },
                ),
                dbc.Alert(
                    "Target Mie relation status will appear here.",
                    id=self.ids.target_mie_relation_status,
                    color="secondary",
                    style={
                        "marginBottom": "10px",
                        "width": "100%",
                        "whiteSpace": "normal",
                        "overflowWrap": "anywhere",
                        "wordBreak": "break-word",
                    },
                ),
                plotting.scatter2d.Scatter2DGraph.build_component(
                    component_ids=plotting.scatter2d.Scatter2DGraphIds(
                        graph=self.ids.target_mie_relation_graph,
                        axis_scale_toggle=self.ids.target_mie_relation_axis_scale_toggle,
                    ),
                    figure=services.build_empty_target_mie_relation_figure(),
                    x_log_enabled=self._get_default_target_mie_relation_xscale() == "log",
                    y_log_enabled=self._get_default_target_mie_relation_yscale() == "log",
                    graph_style={
                        "height": "320px",
                        "width": "100%",
                    },
                ),
            ],
            className="flex-grow-1",
            id=self.ids.target_mie_relation_preview_container,
            style=services.build_scattering_target_model_container_style(
                is_visible=False,
            ),
        )

    def _build_numeric_input_row(
        self,
        *,
        label: str,
        component_id: str,
        value: Any,
        input_type: str = "text",
        min_value: float | None = None,
        max_value: float | None = None,
        step: float | None = None,
    ) -> dash.html.Div:
        """
        Build one labeled numeric input row.
        """
        return ui_forms.build_inline_row(
            label=label,
            control=ui_forms.persistent_input(
                id=component_id,
                type=input_type,
                value=value,
                min=(min_value if input_type == "number" else None),
                max=(max_value if input_type == "number" else None),
                step=(step if input_type == "number" else None),
                debounce=True,
                style={
                    "width": "180px",
                },
            ),
            label_width_px=230,
            margin_top=True,
        )

    @staticmethod
    def _get_default_target_mie_relation_xscale() -> str:
        """
        Return the default x axis scale for the target Mie relation preview.
        """
        runtime_config = RuntimeConfig.from_default_profile()

        return services.normalize_axis_scale(
            runtime_config.get_str(
                "calibration.target_mie_relation_xscale",
                default="linear",
            ),
            default="linear",
        )

    @staticmethod
    def _get_default_target_mie_relation_yscale() -> str:
        """
        Return the default y axis scale for the target Mie relation preview.
        """
        runtime_config = RuntimeConfig.from_default_profile()

        return services.normalize_axis_scale(
            runtime_config.get_str(
                "calibration.target_mie_relation_yscale",
                default="log",
            ),
            default="log",
        )
