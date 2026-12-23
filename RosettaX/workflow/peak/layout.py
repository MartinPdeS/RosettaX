
import dash_bootstrap_components as dbc
import json
import logging
from . import registry
from .callbacks.debug_panel import build_rosetta_result_panel
from .callbacks.shared import get_peak_processes
from .models import PeakConfig
from dash import dcc, html
from RosettaX.utils import ui_forms
from RosettaX.utils.runtime_config import RuntimeConfig
from RosettaX.workflow.plotting import layout as plotting_layout
from RosettaX.workflow.plotting.scatter2d import Scatter2DGraph, Scatter2DGraphIds
from typing import Any

logger = logging.getLogger(__name__)

class PeakLayout:
    """
    Reusable layout builder for fluorescence and scattering peak sections.

    Responsibilities
    ----------------
    - Build the peak workflow section card.
    - Build the process selector.
    - Build process specific controls.
    - Build detector dropdowns with optional process supplied labels.
    - Build process settings.
    - Build setting tooltips.
    - Build graph visibility controls.
    - Build shared 2D graph axis scale controls.
    - Build histogram controls in the graph control row.
    - Build graph container.
    - Build workflow stores.
    """

    def __init__(
        self,
        *,
        ids: Any,
        config: PeakConfig,
    ) -> None:
        self.ids = ids
        self.config = config

    def get_layout(self) -> dbc.Card:
        """
        Build the complete peak section layout.
        """
        logger.debug(
            "Building peak layout with header_title=%r",
            self.config.header_title,
        )

        return dbc.Card(
            [
                self._build_header(),
                self._build_body(),
            ]
        )

    def _build_header(self) -> dbc.CardHeader:
        """
        Build the section header.
        """
        return dbc.CardHeader(
            self.config.header_title,
        )

    def _build_body(self) -> dbc.CardBody:
        """
        Build the section body.
        """
        return dbc.CardBody(
            [
                *self._build_state_stores(),
                *self._build_peak_workflow_layout(),
            ],
            className="peak-workflow",
        )

    def _build_state_stores(self) -> list[dcc.Store]:
        """
        Build the stores required by the peak workflow callbacks.
        """
        return [
            dcc.Store(
                id=self.ids.peak_lines_store,
                storage_type="session",
            ),
            dcc.Store(
                id=self.ids.hist_store,
                storage_type="session",
            ),
            dcc.Store(
                id=self.ids.source_channel_store,
                storage_type="session",
            ),
        ]

    def _build_peak_workflow_layout(self) -> list[Any]:
        """
        Build the complete reusable peak workflow layout.
        """
        processes = registry.filter_peak_processes(
            scripts=get_peak_processes(),
            allowed_process_names=self.config.allowed_process_names,
        )

        return [
            html.Div(
                [
                    self._build_peak_process_selector(
                        dropdown_id=self.ids.process_dropdown,
                        processes=processes,
                        label=self.config.process_dropdown_label,
                    ),
                    dbc.Checklist(id=self.ids.graph_toggle_switch, value=["enabled"], style={"display": "none"}),
                    self._build_graph_toggle_control(
                        switch_id=self.ids.advanced_mode_switch,
                        label="Advanced mode",
                        value=[],
                    ),
                    self._build_graph_toggle_control(
                        switch_id=self.ids.data_filter_switch,
                        label="Filter zeros/saturation",
                    ),
                ],
                style={
                    "display": "flex",
                    "alignItems": "end",
                    "gap": "16px",
                    "flexWrap": "wrap",
                },
            ),
            html.Div(
                self._build_peak_process_cards(
                    processes=processes,
                )
            ),
            self._build_process_status_area(processes=processes),
            self._build_graph_container(
                container_id=self.ids.graph_toggle_container,
                graph_id=self.ids.graph_hist,
                axis_scale_toggle_id=self._get_axis_scale_toggle_id(),
            ),
        ]

    def _build_peak_process_selector(
        self,
        *,
        dropdown_id: str,
        processes: list[Any],
        value: Any = None,
        label: str = "Peak process",
    ) -> html.Div:
        """
        Build the peak process selector dropdown.
        """
        options = [
            process.get_process_option()
            for process in (processes or [])
        ]

        options = [
            {
                "label": "Select",
                "value": "",
            },
            *options,
        ]

        selected_value = self._resolve_default_process_value(
            explicit_value=value,
            options=options,
        )

        return html.Div(
            [
                dbc.Label(
                    label,
                    html_for=dropdown_id,
                    style={
                        "marginBottom": "4px",
                        "fontSize": "0.85rem",
                    },
                ),
                dcc.Dropdown(
                    id=dropdown_id,
                    options=options,
                    value=selected_value,
                    clearable=False,
                    persistence=True,
                    persistence_type="session",
                ),
            ],
            style={
                "minWidth": "260px",
            },
        )

    def _resolve_default_process_value(
        self,
        *,
        explicit_value: Any,
        options: list[dict[str, Any]],
    ) -> Any:
        """
        Resolve the default peak process dropdown value.

        Resolution order
        ----------------
        - Explicit layout value.
        - Runtime profile value from config.default_process_runtime_config_path.
        - First available dropdown option.
        """
        option_values = {
            option.get("value")
            for option in options
            if isinstance(option, dict)
        }

        if explicit_value in option_values:
            return explicit_value

        runtime_config_path = getattr(
            self.config,
            "default_process_runtime_config_path",
            None,
        )

        if isinstance(runtime_config_path, str) and runtime_config_path:
            runtime_config = self._get_default_runtime_config()

            configured_value = runtime_config.get_str(
                runtime_config_path,
                default="",
            )

            if configured_value in option_values:
                logger.debug(
                    "Using configured default peak process %r from path %r.",
                    configured_value,
                    runtime_config_path,
                )

                return configured_value

            logger.debug(
                "Configured default peak process %r from path %r is not available. "
                "Available values are %r.",
                configured_value,
                runtime_config_path,
                sorted(str(value) for value in option_values),
            )

        if options:
            return options[0].get("value")

        return None

    def _build_peak_process_cards(
        self,
        *,
        processes: list[Any],
    ) -> list[dbc.Card]:
        """
        Build one process card per registered peak process.
        """
        return [
            self._build_peak_process_card(
                process=process,
            )
            for process in processes
        ]

    def _build_peak_process_card(
        self,
        *,
        process: Any,
    ) -> dbc.Card:
        """
        Build a single peak process card.
        """
        process_name = self._get_process_name(
            process=process,
        )

        process_label = self._get_process_label(
            process=process,
        )

        process_description = self._get_process_description(
            process=process,
        )

        setting_controls = self._build_setting_controls(
            process=process,
        )

        children: list[Any] = [
            None if process_label == "Rosetta" else ui_forms.build_title_with_info(
                title=process_label,
                tooltip_target_id=self.ids.process_description_target(process_name=process_name),
                tooltip_id=self.ids.process_description_tooltip(process_name=process_name),
                tooltip_text=process_description,
                title_style_overrides={"marginBottom": "12px"},
            ) if process_description else html.H6(
                process_label,
                style={"marginBottom": "12px", "fontWeight": "700"},
            ),
            html.Div(
                dbc.Button(
                    "Auto-select detectors",
                    id=self.ids.rosetta_auto_select_detectors(process_name=process_name),
                    n_clicks=0,
                    size="sm",
                    color="light",
                    className="peak-action-button peak-action-button--auto",
                ),
                style={"marginBottom": "8px"},
            ) if process_name.startswith("Rosetta Script") else None,
            html.Div(
                self._build_detector_controls(
                    process=process,
                ),
                style={
                    "display": "flex",
                    "alignItems": "end",
                    "gap": "12px",
                    "flexWrap": "wrap",
                },
            ),
            html.Div(
                setting_controls,
                id=self.ids.process_settings_container(process_name=process_name),
                style={
                    "display": "none",
                    "alignItems": "end",
                    "gap": "12px",
                    "flexWrap": "wrap",
                    "marginTop": "10px",
                },
            ) if setting_controls else None,
            html.P("After detection, click the histogram to add a missed peak. Edit a signal or delete its row in the table. Check the reference values before fitting.", className="small text-body-secondary mt-2 mb-0") if process_name == "Automatic 1D" else None,
            html.Div(
                self._build_process_action_buttons(
                    process_name=process_name,
                    supports_automatic_action=bool(
                        getattr(
                            process,
                            "supports_automatic_action",
                            False,
                        )
                    ),
                    supports_clear=bool(
                        getattr(
                            process,
                            "supports_clear",
                            False,
                        )
                    ),
                    run_label="Detect peaks" if process_name.startswith("Rosetta Script") else "Run",
                ),
                style={
                    "display": "flex",
                    "gap": "8px",
                    "flexWrap": "wrap",
                    "alignItems": "center",
                    "marginTop": "12px",
                },
            ),
        ]

        return dbc.Card(
            id=self.ids.process_controls_container(
                process_name=process_name,
            ),
            className=(
                "peak-process-card--rosetta"
                if process_name.startswith("Rosetta Script")
                else ""
            ),
            children=dbc.CardBody(
                [
                    child
                    for child in children
                    if child is not None
                ],
            ),
            style={
                "marginTop": "12px",
            },
        )

    def _build_process_status_area(
        self,
        *,
        processes: list[Any],
    ) -> html.Div:
        """
        Build the shared process status area next to the detection controls.
        """
        default_process = self._resolve_default_process_value(
            explicit_value=None,
            options=[{"value": ""}, *(process.get_process_option() for process in processes)],
        )
        return dcc.Loading(
            html.Div([
                html.Div(
                    [
                        html.Div(id=self.ids.process_status(process_name=self._get_process_name(process=process)))
                        for process in processes
                    ],
                    className="peak-status-output",
                ),
                html.Div(
                    build_rosetta_result_panel(),
                    id=self.ids.rosetta_ready_status,
                    className="rosetta-ready-status",
                    hidden=not str(default_process or "").startswith("Rosetta Script"),
                ),
            ]),
            id=self.ids.script_status,
            type="default",
            color="#0d6efd",
            overlay_style={"visibility": "visible"},
        )

    def _build_detector_controls(
        self,
        *,
        process: Any,
    ) -> list[Any]:
        """
        Build detector dropdowns for a peak process.
        """
        process_name = self._get_process_name(
            process=process,
        )

        channel_labels = self._get_detector_channel_labels(
            process=process,
        )

        detector_controls: list[Any] = []

        for channel_name in self._get_required_detector_channels(
            process=process,
        ):
            label = channel_labels.get(
                channel_name,
                f"{channel_name.replace('_', ' ').title()} channel",
            )

            detector_controls.append(
                self._build_detector_dropdown_control(
                    dropdown_id=self.ids.process_detector_dropdown(
                        process_name=process_name,
                        channel_name=channel_name,
                    ),
                    label=label,
                    placeholder=f"Select {label.lower()}",
                    persistence=not process_name.startswith("Rosetta Script"),
                    visually_hidden_label=process_name.startswith("Rosetta Script"),
                )
            )

        return detector_controls

    def _build_setting_controls(
        self,
        *,
        process: Any,
    ) -> list[Any]:
        """
        Build process setting controls.
        """
        process_name = self._get_process_name(
            process=process,
        )

        setting_controls: list[Any] = []

        for setting in self._get_process_settings(
            process=process,
        ):
            setting_name = self._get_setting_value(
                setting=setting,
                name="name",
                default=None,
            )

            if not isinstance(setting_name, str) or not setting_name:
                continue

            setting_kind = str(
                self._get_setting_value(
                    setting=setting,
                    name="kind",
                    default="integer",
                )
            )

            setting_label = str(
                self._get_setting_value(
                    setting=setting,
                    name="label",
                    default=setting_name.replace("_", " ").title(),
                )
            )

            setting_help = str(
                self._get_setting_value(
                    setting=setting,
                    name="help",
                    default=self._get_setting_value(
                        setting=setting,
                        name="description",
                        default="",
                    ),
                )
                or ""
            )

            setting_default_value = self._get_setting_value(
                setting=setting,
                name="default_value",
                default=self._get_setting_value(
                    setting=setting,
                    name="default",
                    default=None,
                ),
            )

            setting_minimum = self._get_setting_value(
                setting=setting,
                name="min_value",
                default=self._get_setting_value(
                    setting=setting,
                    name="minimum",
                    default=None,
                ),
            )

            setting_maximum = self._get_setting_value(
                setting=setting,
                name="max_value",
                default=self._get_setting_value(
                    setting=setting,
                    name="maximum",
                    default=None,
                ),
            )

            setting_step = self._get_setting_value(
                setting=setting,
                name="step",
                default=None,
            )
            setting_id = self.ids.process_setting(
                process_name=process_name,
                setting_name=setting_name,
            )

            if setting_kind in ("integer", "int"):
                setting_controls.append(
                    self._build_integer_setting_control(
                        input_id=setting_id,
                        label=setting_label,
                        tooltip_text=setting_help,
                        value=int(
                            setting_default_value
                            if setting_default_value is not None
                            else 1
                        ),
                        minimum=int(
                            setting_minimum
                            if setting_minimum is not None
                            else 1
                        ),
                        maximum=int(
                            setting_maximum
                            if setting_maximum is not None
                            else 50
                        ),
                        step=int(
                            setting_step
                            if setting_step is not None
                            else 1
                        ),
                    )
                )
                continue

            if setting_kind == "slider":
                setting_controls.append(
                    html.Div(
                        [
                            self._build_setting_label(
                                label=setting_label,
                                tooltip_text=setting_help,
                                target_id=self._stringify_component_id(component_id=setting_id),
                            ),
                            dcc.Slider(
                                id=setting_id,
                                min=setting_minimum,
                                max=setting_maximum,
                                step=setting_step,
                                value=setting_default_value,
                                marks=self._get_setting_value(setting=setting, name="marks", default=None),
                                tooltip={"placement": "top"},
                                allow_direct_input=False,
                                persistence=True,
                                persistence_type="session",
                            ),
                        ],
                        className="peak-strictness-control" if setting_name == "marker_fit_strictness" else None,
                        style={
                            "width": "min(100%, 28rem)" if setting_name == "marker_fit_strictness" else "360px",
                            "maxWidth": "100%",
                            "minWidth": 0,
                            "marginInline": "auto",
                        },
                    )
                )
                continue

            if setting_kind in ("float", "number"):
                setting_controls.append(
                    self._build_float_setting_control(
                        input_id=setting_id,
                        label=setting_label,
                        tooltip_text=setting_help,
                        value=float(
                            setting_default_value
                            if setting_default_value is not None
                            else 0.0
                        ),
                        minimum=float(setting_minimum)
                        if setting_minimum is not None
                        else None,
                        maximum=float(setting_maximum)
                        if setting_maximum is not None
                        else None,
                        step=float(
                            setting_step
                            if setting_step is not None
                            else 0.01
                        ),
                    )
                )
                continue

            if setting_kind in ("text", "string", "str"):
                setting_controls.append(
                    self._build_text_setting_control(
                        input_id=setting_id,
                        label=setting_label,
                        tooltip_text=setting_help,
                        value=str(setting_default_value or ""),
                        placeholder=str(
                            self._get_setting_value(
                                setting=setting,
                                name="placeholder",
                                default="",
                            )
                        ),
                    )
                )
                continue

            if setting_kind in ("select", "dropdown"):
                setting_options = self._get_setting_value(
                    setting=setting,
                    name="options",
                    default=[],
                )

                setting_controls.append(
                    self._build_select_setting_control(
                        dropdown_id=setting_id,
                        label=setting_label,
                        tooltip_text=setting_help,
                        options=self._normalize_dropdown_options(
                            options=setting_options,
                        ),
                        value=setting_default_value,
                        placeholder=str(
                            self._get_setting_value(
                                setting=setting,
                                name="placeholder",
                                default="Select value",
                            )
                        ),
                    )
                )
                continue

            if setting_kind in ("boolean", "bool", "switch", "checkbox"):
                setting_controls.append(
                    self._build_boolean_setting_control(
                        input_id=setting_id,
                        label=setting_label,
                        tooltip_text=setting_help,
                        enabled=bool(setting_default_value),
                    )
                )
                continue

        return setting_controls

    def _build_setting_label(
        self,
        *,
        label: str,
        tooltip_text: str,
        target_id: str,
    ) -> html.Div:
        """
        Build a setting label with an optional hover tooltip.
        """
        tooltip_text = str(
            tooltip_text or "",
        ).strip()

        label_children: list[Any] = [
            dbc.Label(
                label,
                style={
                    "marginBottom": "0px",
                    "fontSize": "0.85rem",
                },
            )
        ]

        if tooltip_text:
            tooltip_target_id = f"{target_id}-help"

            label_children.extend(
                [
                    html.Span(
                        "ⓘ",
                        id=tooltip_target_id,
                        style={
                            "marginLeft": "6px",
                            "cursor": "help",
                            "fontSize": "0.82rem",
                            "opacity": 0.75,
                            "userSelect": "none",
                        },
                    ),
                    dbc.Tooltip(
                        tooltip_text,
                        target=tooltip_target_id,
                        placement="top",
                    ),
                ]
            )

        return html.Div(
            label_children,
            style={
                "display": "flex",
                "alignItems": "center",
                "marginBottom": "4px",
            },
        )

    def _build_graph_toggle_control(
        self,
        *,
        switch_id: str,
        label: str,
        value: list[str] | None = None,
    ) -> dbc.Checklist:
        """
        Build a workflow option switch.
        """
        return dbc.Checklist(
            id=switch_id,
            options=[
                {
                    "label": label,
                    "value": "enabled",
                }
            ],
            value=value if value is not None else ["enabled"],
            switch=True,
            inline=True,
            persistence=True,
            persistence_type="session",
        )

    def _build_number_of_bins_control(
        self,
        *,
        container_id: str,
        input_id: str,
        value: int = 100,
        minimum: int = 1,
        maximum: int = 10_000,
        step: int = 1,
        label: str = "Bins",
    ) -> html.Div:
        """Build the shared histogram bin-count control."""
        return plotting_layout.build_plot_number_control(
            container_id=container_id,
            input_id=input_id,
            label=label,
            value=value,
            input_mode="numeric",
        )

    def _build_graph_controls(
        self,
        *,
        container_id: str,
        nbins_control_container_id: str,
        nbins_input_id: str,
        number_of_bins: int = 100,
    ) -> html.Div:
        """
        Build histogram specific controls.

        This container is rendered in the same bottom control row as the x and y
        log toggles. Visibility is controlled by the peak workflow callbacks so
        it only appears for one dimensional histogram based processes.
        """
        return html.Div(
            id=container_id,
            children=[
                self._build_number_of_bins_control(
                    container_id=nbins_control_container_id,
                    input_id=nbins_input_id,
                    value=number_of_bins,
                ),
            ],
            style={
                "display": "none",
                "alignItems": "center",
                "gap": "16px",
                "flexWrap": "wrap",
            },
        )

    def _build_graph_container(
        self,
        *,
        container_id: str,
        graph_id: str,
        axis_scale_toggle_id: str,
    ) -> html.Div:
        """
        Build the graph container with shared 2D scatter controls.
        """
        bottom_controls = [
            self._build_graph_controls(
                container_id=self.ids.histogram_controls_container,
                nbins_control_container_id=self.ids.nbins_control_container,
                nbins_input_id=self.ids.nbins_input,
                number_of_bins=self._get_default_number_of_bins(),
            ),
        ]
        if self.config.max_events_input_id is not None:
            bottom_controls.append(
                self._build_max_events_control(
                    input_id=self.config.max_events_input_id,
                ),
            )
        bottom_controls.extend(
            [
                self._build_marker_size_control(),
                self._build_marker_opacity_control(),
            ]
        )

        return html.Div(
            id=container_id,
            children=[
                dcc.Store(id=self.ids.event_trace_store),
                dcc.Store(id=self.ids.viewport_store),
                dcc.Loading(
                    Scatter2DGraph.build_component(
                        component_ids=Scatter2DGraphIds(
                            graph=graph_id,
                            axis_scale_toggle=axis_scale_toggle_id,
                        ),
                        figure=Scatter2DGraph.build_empty_figure(
                            message="Upload an FCS file and select a peak process.",
                        ),
                        x_log_enabled=self._get_default_xscale() == "log",
                        y_log_enabled=self._get_default_yscale() == "log",
                        colormap_log_toggle_enabled=True,
                        colormap_log_enabled=self._get_default_colormap_log(),
                        graph_style={
                            "height": self._get_default_graph_height(),
                            "width": "100%",
                        },
                        bottom_controls=bottom_controls,
                    ),
                    type="circle",
                    color="#0d6efd",
                    delay_show=150,
                    overlay_style={"visibility": "visible"},
                )
            ],
            style={
                "display": "block",
                "width": "100%",
                "overflow": "visible",
                "marginBottom": "16px",
            },
        )

    def _build_max_events_control(self, *, input_id: Any) -> html.Div:
        """Build the shared event limit control beside plot options."""
        runtime_config = self._get_default_runtime_config()
        max_events = runtime_config.get_int(
            "calibration.max_events_for_analysis",
            default=50_000,
        )

        return plotting_layout.build_plot_number_control(
            container_id=None,
            input_id=input_id,
            label="Maximum events",
            value=max_events,
            input_mode="numeric",
        )

    def _build_marker_size_control(self) -> html.Div:
        """Build the 2D marker-size control using the active profile default."""
        runtime_config = self._get_default_runtime_config()
        value = runtime_config.get_float(
            "visualization.default_marker_size",
            default=7.0,
        )
        return plotting_layout.build_plot_number_control(
            container_id=self.ids.marker_size_control_container,
            input_id=self.ids.marker_size_input,
            label="Marker size",
            value=value,
            input_mode="decimal",
            visible=False,
        )

    def _build_marker_opacity_control(self) -> html.Div:
        """Build the 2D marker-opacity control using the active profile default."""
        runtime_config = self._get_default_runtime_config()
        value = runtime_config.get_float(
            "visualization.default_marker_opacity",
            default=0.72,
        )
        return plotting_layout.build_plot_number_control(
            container_id=self.ids.marker_opacity_control_container,
            input_id=self.ids.marker_opacity_input,
            label="Marker opacity",
            value=value,
            input_mode="decimal",
            visible=False,
        )

    def _get_default_graph_height(self) -> str:
        """
        Return the default graph height from the runtime profile.
        """
        runtime_config = self._get_default_runtime_config()

        return runtime_config.get_graph_height()

    def _build_detector_dropdown_control(
        self,
        *,
        dropdown_id: Any,
        label: str,
        value: Any = None,
        placeholder: str = "Select detector",
        persistence: bool = True,
        visually_hidden_label: bool = False,
    ) -> html.Div:
        """
        Build a detector dropdown used by a peak process.
        """
        return html.Div(
            [
                dbc.Label(
                    label,
                    html_for=json.dumps(dropdown_id, sort_keys=True, separators=(",", ":")) if isinstance(dropdown_id, dict) else dropdown_id,
                    className="visually-hidden" if visually_hidden_label else None,
                    style={
                        "marginBottom": "4px",
                        "fontSize": "0.85rem",
                    },
                ) if label else None,
                dcc.Dropdown(
                    id=dropdown_id,
                    options=[],
                    value=value,
                    placeholder=placeholder,
                    clearable=True,
                    persistence=persistence,
                    persistence_type="session",
                ),
            ],
            style={
                "minWidth": "220px",
                "flex": "1 1 220px",
            },
        )

    def _build_integer_setting_control(
        self,
        *,
        input_id: Any,
        label: str,
        tooltip_text: str = "",
        value: int,
        minimum: int = 1,
        maximum: int = 50,
        step: int = 1,
    ) -> html.Div:
        """
        Build an integer process setting input.
        """
        target_id = self._stringify_component_id(
            component_id=input_id,
        )

        return html.Div(
            [
                self._build_setting_label(
                    label=label,
                    tooltip_text=tooltip_text,
                    target_id=target_id,
                ),
                dbc.Input(
                    id=input_id,
                    type="text",
                    inputMode="numeric",
                    value=str(value),
                    debounce=True,
                    size="sm",
                    persistence=True,
                    persistence_type="session",
                ),
            ],
            style={
                "width": "130px",
            },
        )

    def _build_float_setting_control(
        self,
        *,
        input_id: Any,
        label: str,
        tooltip_text: str = "",
        value: float,
        minimum: float | None = None,
        maximum: float | None = None,
        step: float = 0.01,
    ) -> html.Div:
        """
        Build a floating point process setting input.
        """
        target_id = self._stringify_component_id(
            component_id=input_id,
        )

        input_kwargs: dict[str, Any] = {
            "id": input_id,
            "type": "text",
            "inputMode": "decimal",
            "value": str(value),
            "debounce": True,
            "size": "sm",
            "persistence": True,
            "persistence_type": "session",
        }

        return html.Div(
            [
                self._build_setting_label(
                    label=label,
                    tooltip_text=tooltip_text,
                    target_id=target_id,
                ),
                dbc.Input(
                    **input_kwargs,
                ),
            ],
            style={
                "width": "150px",
            },
        )

    def _build_text_setting_control(
        self,
        *,
        input_id: Any,
        label: str,
        tooltip_text: str = "",
        value: str = "",
        placeholder: str = "",
    ) -> html.Div:
        """
        Build a text process setting input.
        """
        target_id = self._stringify_component_id(
            component_id=input_id,
        )

        return html.Div(
            [
                self._build_setting_label(
                    label=label,
                    tooltip_text=tooltip_text,
                    target_id=target_id,
                ),
                dbc.Input(
                    id=input_id,
                    type="text",
                    value=value,
                    placeholder=placeholder,
                    size="sm",
                    persistence=True,
                    persistence_type="session",
                ),
            ],
            style={
                "minWidth": "180px",
            },
        )

    def _build_select_setting_control(
        self,
        *,
        dropdown_id: Any,
        label: str,
        tooltip_text: str = "",
        options: list[dict[str, Any]],
        value: Any = None,
        placeholder: str = "Select value",
    ) -> html.Div:
        """
        Build a dropdown process setting input.
        """
        target_id = self._stringify_component_id(
            component_id=dropdown_id,
        )

        return html.Div(
            [
                self._build_setting_label(
                    label=label,
                    tooltip_text=tooltip_text,
                    target_id=target_id,
                ),
                dcc.Dropdown(
                    id=dropdown_id,
                    options=options,
                    value=value,
                    placeholder=placeholder,
                    clearable=True,
                    persistence=True,
                    persistence_type="session",
                ),
            ],
            style={
                "minWidth": "180px",
            },
        )

    def _build_boolean_setting_control(
        self,
        *,
        input_id: Any,
        label: str,
        tooltip_text: str = "",
        enabled: bool = False,
    ) -> html.Div:
        """
        Build a boolean process setting toggle.
        """
        target_id = self._stringify_component_id(
            component_id=input_id,
        )

        return html.Div(
            [
                self._build_setting_label(
                    label=label,
                    tooltip_text=tooltip_text,
                    target_id=target_id,
                ),
                dbc.Checklist(
                    id=input_id,
                    options=[
                        {
                            "label": "Enabled",
                            "value": "enabled",
                        }
                    ],
                    value=["enabled"] if bool(enabled) else [],
                    switch=True,
                    inline=True,
                    persistence=True,
                    persistence_type="session",
                ),
            ],
            style={
                "minWidth": "180px",
            },
        )

    def _build_process_action_buttons(
        self,
        *,
        process_name: str,
        supports_automatic_action: bool,
        supports_clear: bool,
        run_label: str = "Run",
        clear_label: str = "Clear",
    ) -> list[Any]:
        """
        Build action buttons for a peak process.
        """
        buttons: list[Any] = []

        if supports_automatic_action:
            buttons.append(
                dbc.Button(
                    html.Span([
                        html.Span(run_label, className="peak-action-idle-label"),
                        html.Span("Detecting peaks…", className="peak-action-running-label", role="status"),
                    ], className="peak-action-labels"),
                    id=self.ids.process_action_button(
                        process_name=process_name,
                        action_name="run",
                    ),
                    n_clicks=0,
                    size="sm",
                    color="light",
                    className="peak-action-button peak-action-button--run",
                )
            )

        if supports_clear:
            buttons.append(
                dbc.Button(
                    clear_label,
                    id=self.ids.process_action_button(
                        process_name=process_name,
                        action_name="clear",
                    ),
                    n_clicks=0,
                    size="sm",
                    color="light",
                    className="peak-action-button peak-action-button--clear",
                )
            )

        return buttons

    def _get_axis_scale_toggle_id(self) -> str:
        """
        Return the shared axis scale toggle ID.

        Prefer an explicit axis_scale_toggle ID. Fall back to a deterministic ID
        only to avoid breaking older ID classes while migrating.
        """
        axis_scale_toggle_id = getattr(
            self.ids,
            "axis_scale_toggle",
            None,
        )

        if isinstance(axis_scale_toggle_id, str) and axis_scale_toggle_id:
            return axis_scale_toggle_id

        if callable(axis_scale_toggle_id):
            resolved_axis_scale_toggle_id = axis_scale_toggle_id()

            if isinstance(resolved_axis_scale_toggle_id, str) and resolved_axis_scale_toggle_id:
                return resolved_axis_scale_toggle_id

        return f"{self.ids.graph_hist}-axis-scale-toggle"

    def _get_default_runtime_config(self) -> RuntimeConfig:
        """
        Return the default runtime configuration.
        """
        return RuntimeConfig.from_default_profile()

    def _get_default_number_of_bins(self) -> int:
        """
        Return the default number of histogram bins from the runtime profile.
        """
        runtime_config = self._get_default_runtime_config()

        number_of_bins = runtime_config.get_int(
            self.config.number_of_bins_runtime_config_path,
            default=runtime_config.get_int(
                "visualization.n_bins_for_plots",
                default=runtime_config.get_int(
                    "calibration.n_bins_for_plots",
                    default=self.config.default_number_of_bins,
                ),
            ),
        )

        if number_of_bins < 1:
            return self.config.default_number_of_bins

        return number_of_bins

    def _get_default_xscale(self) -> str:
        """
        Return the default x axis scale for the shared peak graph toggle.
        """
        runtime_config = self._get_default_runtime_config()

        return self._normalize_axis_scale(
            runtime_config.get_str(
                self.config.xscale_runtime_config_path,
                default=runtime_config.get_str(
                    self.config.xscale_fallback_runtime_config_path,
                    default=self.config.default_xscale,
                ),
            ),
            default=self.config.default_xscale,
        )

    def _get_default_yscale(self) -> str:
        """
        Return the default y axis scale for the shared peak graph toggle.
        """
        runtime_config = self._get_default_runtime_config()

        return self._normalize_axis_scale(
            runtime_config.get_str(
                self.config.yscale_runtime_config_path,
                default=runtime_config.get_str(
                    self.config.yscale_fallback_runtime_config_path,
                    default=self.config.default_yscale,
                ),
            ),
            default=self.config.default_yscale,
        )

    def _get_default_colormap_log(self) -> bool:
        """
        Return whether the 2D density colormap should be logarithmic by default.
        """
        runtime_config = self._get_default_runtime_config()

        return runtime_config.get_bool(
            self.config.colormap_log_runtime_config_path,
            default=self.config.default_colormap_log,
        )

    def _normalize_axis_scale(
        self,
        value: Any,
        *,
        default: str,
    ) -> str:
        """
        Normalize an axis scale value.
        """
        value_string = str(value or "").strip().lower()

        if value_string in (
            "linear",
            "log",
        ):
            return value_string

        return default

    def _get_process_name(
        self,
        *,
        process: Any,
    ) -> str:
        """
        Return the canonical process name.
        """
        for attribute_name in ("name", "process_name"):
            value = getattr(
                process,
                attribute_name,
                None,
            )

            if isinstance(value, str) and value:
                return value

        raise AttributeError(
            "Peak process must expose a non empty name or process_name attribute."
        )

    def _get_process_label(
        self,
        *,
        process: Any,
    ) -> str:
        """
        Return the user visible process label.
        """
        for attribute_name in (
            "label",
            "process_label",
            "display_name",
            "title",
            "name",
            "process_name",
        ):
            value = getattr(
                process,
                attribute_name,
                None,
            )

            if isinstance(value, str) and value:
                return value

        return self._get_process_name(
            process=process,
        )

    def _get_process_description(
        self,
        *,
        process: Any,
    ) -> str:
        """
        Return the user visible process description.
        """
        value = getattr(
            process,
            "description",
            "",
        )

        if isinstance(value, str):
            return value

        return ""

    def _get_required_detector_channels(
        self,
        *,
        process: Any,
    ) -> list[str]:
        """
        Return required detector channel names for a process.
        """
        if hasattr(process, "get_required_detector_channels"):
            channel_names = process.get_required_detector_channels()

            if channel_names is None:
                return []

            return [
                str(channel_name)
                for channel_name in channel_names
            ]

        channel_names = getattr(
            process,
            "required_detector_channels",
            [],
        )

        if channel_names is None:
            return []

        return [
            str(channel_name)
            for channel_name in channel_names
        ]

    def _get_detector_channel_labels(
        self,
        *,
        process: Any,
    ) -> dict[str, str]:
        """
        Return user visible detector channel labels for a process.
        """
        if hasattr(process, "get_detector_channel_labels"):
            labels = process.get_detector_channel_labels()

            if isinstance(labels, dict):
                return {
                    str(key): str(value)
                    for key, value in labels.items()
                }

        labels = getattr(
            process,
            "detector_channel_labels",
            None,
        )

        if isinstance(labels, dict):
            return {
                str(key): str(value)
                for key, value in labels.items()
            }

        return {}

    def _get_process_settings(
        self,
        *,
        process: Any,
    ) -> list[Any]:
        """
        Return process setting declarations.
        """
        if hasattr(process, "get_settings"):
            settings = process.get_settings()

            if settings is None:
                return []

            return list(settings)

        settings = getattr(
            process,
            "settings",
            [],
        )

        if settings is None:
            return []

        return list(settings)

    def _get_setting_value(
        self,
        *,
        setting: Any,
        name: str,
        default: Any,
    ) -> Any:
        """
        Return a setting value from either a dictionary or an object.
        """
        if isinstance(setting, dict):
            return setting.get(
                name,
                default,
            )

        return getattr(
            setting,
            name,
            default,
        )

    def _normalize_dropdown_options(
        self,
        *,
        options: Any,
    ) -> list[dict[str, Any]]:
        """
        Convert simple option declarations to Dash dropdown options.
        """
        if options is None:
            return []

        normalized_options: list[dict[str, Any]] = []

        for option in options:
            if isinstance(option, dict):
                normalized_options.append(
                    option,
                )
                continue

            normalized_options.append(
                {
                    "label": str(option),
                    "value": option,
                }
            )

        return normalized_options

    def _stringify_component_id(
        self,
        *,
        component_id: Any,
    ) -> str:
        """
        Convert a Dash component id into a string safe for tooltip targets.
        """
        if isinstance(component_id, dict):
            return json.dumps(
                component_id,
                sort_keys=True,
                separators=(",", ":"),
            ).replace("{", "").replace("}", "").replace('"', "").replace(":", "-").replace(",", "-")

        return str(
            component_id,
        )
