
import dash
import dash_bootstrap_components as dbc
import logging
from dataclasses import dataclass
from RosettaX.utils import styling
from RosettaX.workflow.table.validation import build_reference_table_feedback
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReferenceTableConfig:
    """
    Static configuration for one reusable reference table section.
    """

    card_title: Any
    description: Any | None
    table_title: str | None = None
    add_row_button_label: str = "Add row"
    add_row_button_color: str = "secondary"
    add_row_button_outline: bool = True
    body_style_key: str = "body_scroll"
    show_table_title: bool = False
    show_add_row_button: bool = True
    show_all_rows: bool = False
    allow_row_deletion: bool = True


@dataclass(frozen=True)
class ReferenceTableActionConfig:
    """
    Optional action block displayed below the reference table.
    """

    button_id: Any
    button_label: str
    description: Any | None
    button_color: str = "primary"
    button_style: dict[str, Any] | None = None
    position: str = "after"
    status_id: str | None = None


class ReferenceTableLayout:
    """
    Reusable layout builder for calibration reference table sections.

    Responsibilities
    ----------------
    - Render the section card.
    - Render the card header.
    - Render the table description.
    - Render the Dash DataTable.
    - Render the add row button.
    - Optionally render an action block below the table.
    """

    def __init__(
        self,
        *,
        ids: Any,
        config: ReferenceTableConfig,
        table_columns: list[dict[str, Any]],
        table_data: list[dict[str, Any]],
        action_config: ReferenceTableActionConfig | None = None,
    ) -> None:
        self.ids = ids
        self.config = config
        self.table_columns = table_columns
        self.table_data = table_data
        self.action_config = action_config

    def get_layout(self) -> dbc.Card:
        """
        Build the complete reference table section layout.
        """
        logger.debug(
            "Building ReferenceTableLayout with card_title=%r row_count=%r column_count=%r",
            self.config.card_title,
            len(self.table_data),
            len(self.table_columns),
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
            self.config.card_title,
        )

    def _build_body(self) -> dbc.CardBody:
        """
        Build the section body.
        """
        action_children: list[Any] = []
        if self.action_config is not None:
            action_children = [self._build_action_block()]
        if self.action_config is not None and self.action_config.position == "before":
            children = [*action_children, self._build_reference_table_block()]
        else:
            children = [self._build_reference_table_block(), *action_children]

        return dbc.CardBody(
            children,
            style=self._get_body_style(),
        )

    def _build_reference_table_block(self) -> dash.html.Div:
        """
        Build the table block.
        """
        children: list[Any] = []
        cell_styles, cell_tooltips, validation_messages = build_reference_table_feedback(
            self.table_data, self.table_columns,
        )

        if self.config.show_table_title and self.config.table_title:
            children.append(
                dash.html.H5(
                    self.config.table_title,
                )
            )

        if self.config.description is not None:
            children.append(
                dash.html.Div(
                    self.config.description,
                    style={
                        "marginBottom": "10px",
                        "opacity": 0.8,
                    },
                )
            )

        children.extend(
            [
                dash.dash_table.DataTable(
                    id=self.ids.bead_table,
                    columns=self.table_columns,
                    tooltip_header={
                        "measured_peak_position": "Measured peak position in arbitrary units",
                        "particle_refractive_index": "Particle refractive index",
                        "medium_refractive_index": "Medium refractive index",
                        "core_refractive_index": "Core refractive index",
                        "shell_refractive_index": "Shell refractive index",
                        "core_diameter_nm": "Core diameter in nanometres",
                        "outer_diameter_nm": "Outer diameter in nanometres",
                    },
                    data=self.table_data,
                    **{
                        **self._build_table_options(),
                        "style_data_conditional": cell_styles,
                        "tooltip_data": cell_tooltips,
                        "tooltip_delay": 0,
                        "tooltip_duration": None,
                    },
                ),
                dash.html.Div(
                    validation_messages,
                    id=self.ids.bead_table_validation,
                    className="rosettax-table-validation",
                    **{"aria-live": "polite"},
                ),
            ]
        )

        if self.config.show_add_row_button and (not self.action_config or self.action_config.position == "before"):
            children.append(dash.html.Div(self._build_add_row_button(), className="mt-2"))

        return dash.html.Div(children, className="rosettax-reference-table")

    def _build_add_row_button(self) -> dbc.Button:
        """Build the same secondary action for standalone and paired table controls."""
        return dbc.Button(
            self.config.add_row_button_label,
            id=self.ids.add_row_btn,
            n_clicks=0,
            color=self.config.add_row_button_color,
            outline=self.config.add_row_button_outline,
            size="sm",
        )

    def _build_action_block(self) -> dash.html.Div:
        """
        Build the optional action block.
        """
        if self.action_config is None:
            raise RuntimeError("Cannot build action block without action_config.")

        children: list[Any] = []
        if self.config.show_add_row_button and self.action_config.position == "after":
            children.append(self._build_add_row_button())
        if self.action_config.status_id:
            children.append(dash.html.Span(
                id=self.action_config.status_id,
                role="status",
                className="small text-warning-emphasis",
            ))

        children.append(dbc.Button(
            self.action_config.button_label,
            id=self.action_config.button_id,
            n_clicks=0,
            color=self.action_config.button_color,
            style=self.action_config.button_style or {},
            class_name="ms-auto",
        ))

        if self.action_config.description is not None:
            info_target_id = f"{self.action_config.button_id}-info-target"
            info_tooltip_id = f"{self.action_config.button_id}-info-tooltip"

            children.extend(
                [
                    self._build_info_badge(
                        info_target_id,
                    ),
                    dbc.Tooltip(
                        self.action_config.description,
                        id=info_tooltip_id,
                        target=info_target_id,
                        placement="right",
                    ),
                ]
            )

        return dash.html.Div(children, className="rosettax-reference-table-action")

    def _build_info_badge(
        self,
        tooltip_target_id: str,
    ) -> dash.html.Span:
        """
        Build a compact reusable info badge.
        """
        return dash.html.Span(
            "i",
            id=tooltip_target_id,
            style={
                "width": "19px",
                "height": "19px",
                "borderRadius": "50%",
                "display": "inline-flex",
                "alignItems": "center",
                "justifyContent": "center",
                "fontSize": "0.72rem",
                "fontWeight": "800",
                "marginLeft": "8px",
                "cursor": "help",
                "opacity": 0.72,
                "border": "1px solid currentColor",
                "lineHeight": "1",
                "flex": "0 0 auto",
            },
        )

    def _build_table_options(self) -> dict[str, Any]:
        """
        Build DataTable options.
        """
        options = {**styling.DATATABLE}
        options["row_deletable"] = self.config.allow_row_deletion
        if self.config.show_all_rows:
            options.update(
                page_action="none",
                fixed_rows={"headers": False},
                style_table={"width": "100%", "overflowX": "auto"},
                style_cell={**styling.DATATABLE["style_cell"], "minWidth": "0", "width": "auto", "maxWidth": "none", "overflowWrap": "anywhere"},
            )
        return options

    def _get_body_style(self) -> dict[str, Any]:
        """
        Return the configured body style.
        """
        page_styles = getattr(
            styling,
            "PAGE",
            {},
        )

        if isinstance(page_styles, dict):
            style = page_styles.get(
                self.config.body_style_key,
            )

            if isinstance(style, dict):
                return style

        return {}
