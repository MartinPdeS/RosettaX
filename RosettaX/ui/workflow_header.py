"""Shared headers used by multi-step RosettaX workflow pages."""

import dash_bootstrap_components as dbc
import re
from collections.abc import Sequence
from dash import html
from dataclasses import dataclass, field
from RosettaX.utils import styling, ui_forms
from RosettaX.workflow.calibration_cards import WORKFLOW_STEP_CARD_ID_TYPE
from typing import Any


@dataclass(frozen=True)
class WorkflowStep:
    """Content for a workflow step.

    Parameters
    ----------
    number : str, optional
        Assigned step number.
    title : str
        Title used in the overview and the section card.
    description : str
        Accessible progress step description and fallback help for its section.
    color_name : str, optional
        Assigned accent color.
    hover_description : str, optional
        More detailed section hover text.
    """

    number: str | None = None
    title: str = ""
    description: str = ""
    color_name: str | None = None
    hover_description: str | None = None

    @property
    def tooltip_text(self) -> str:
        """Return the section hover description, falling back to its summary."""
        return self.hover_description or self.description


@dataclass
class WorkflowHeader:
    """Shared configuration and renderer for multi-step workflow headers.

    Parameters
    ----------
    title : str
        Workflow title shown in the page header.
    description : str
        Explanatory text shown from the header info hover.
    steps : Sequence[WorkflowStep]
        Ordered steps shown in the header and progress updates.
    card_color : str, optional
        Header card accent color.
    column_kwargs : dict[str, Any], optional
        Legacy column settings accepted for compatibility.
    compact_steps : bool, optional
        Legacy layout flag. All workflows now use responsive progress links.
    show_description_tooltip : bool, optional
        Show an info icon for the description beside the workflow title.
    """

    title: str
    description: str
    steps: list[WorkflowStep] = field(default_factory=list)
    card_color: str | None = None
    column_kwargs: dict[str, Any] | None = None
    compact_steps: bool = False
    show_description_tooltip: bool = field(default=True, kw_only=True)
    _source_steps: list[WorkflowStep] = field(default_factory=list, init=False, repr=False)

    def __post_init__(self) -> None:
        initial_steps = list(self.steps)
        self.steps = []
        for step in initial_steps:
            self.add_workflow_step(step)

    def add_workflow_step(self, workflow_step: WorkflowStep) -> None:
        """Append a step and assign its number and accent color by order."""
        step_number = len(self.steps) + 1
        self._source_steps.append(workflow_step)
        self.steps.append(
            WorkflowStep(
                number=str(step_number),
                title=workflow_step.title,
                description=workflow_step.description,
                color_name=styling.get_workflow_section_color(step_number),
                hover_description=workflow_step.hover_description,
            )
        )

    def get_workflow_step(self, *, workflow_step: WorkflowStep) -> WorkflowStep:
        """Return the numbered step corresponding to a section's metadata.

        Parameters
        ----------
        workflow_step : WorkflowStep
            Original step registered with this header.

        Returns
        -------
        WorkflowStep
            Step with the number and color assigned by the header.

        Raises
        ------
        ValueError
            If the step was not registered with this header.
        """
        for source, numbered in zip(self._source_steps, self.steps, strict=True):
            if source is workflow_step:
                return numbered
        raise ValueError("The workflow step is not registered with this header")

    def build_header(
        self,
        *,
        progress_id: Any | None = None,
        step_target_page_name: str | None = None,
        component_id: Any | None = None,
        card_color: str | None = None,
        style_overrides: dict[str, Any] | None = None,
        description_tooltip_target_id: str | None = None,
        description_tooltip_id: str | None = None,
        alert: Any | None = None,
    ) -> dbc.Card:
        """Render the workflow title, hover help and progress links."""
        return build_workflow_page_header(
            title=self.title,
            description=self.description if self.show_description_tooltip else "",
            steps=self.steps,
            card_color=card_color or self.card_color,
            alert=alert,
            column_kwargs=self.column_kwargs,
            component_id=component_id,
            style_overrides=style_overrides,
            progress_id=progress_id,
            step_target_page_name=step_target_page_name,
            compact_steps=self.compact_steps,
            description_tooltip_target_id=description_tooltip_target_id,
            description_tooltip_id=description_tooltip_id,
        )

    def build_progress(
        self,
        *,
        completed_count: int,
        page_name: str | None = None,
        column_kwargs: dict[str, Any] | None = None,
    ) -> html.Div:
        """Render this workflow's steps with the current completion state."""
        return build_workflow_step_cards(
            steps=self.steps,
            completed_count=completed_count,
            page_name=page_name,
            column_kwargs=(column_kwargs or self.column_kwargs),
            compact=self.compact_steps,
        )


def build_workflow_page_header(
    *,
    title: str,
    description: str,
    steps: Sequence[WorkflowStep],
    card_color: str | None = None,
    alert: Any | None = None,
    column_kwargs: dict[str, Any] | None = None,
    component_id: Any | None = None,
    style_overrides: dict[str, Any] | None = None,
    progress_id: Any | None = None,
    step_target_page_name: str | None = None,
    compact_steps: bool = False,
    description_tooltip_target_id: str | None = None,
    description_tooltip_id: str | None = None,
) -> dbc.Card:
    """Build the standard explanatory header for a workflow page."""
    tooltip_prefix = str(
        step_target_page_name
        or (component_id if isinstance(component_id, str) else "")
        or re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    )
    resolved_tooltip_target_id = (
        description_tooltip_target_id or f"{tooltip_prefix}-description-tooltip-target"
    )
    resolved_tooltip_id = (
        description_tooltip_id or f"{tooltip_prefix}-description-tooltip"
    )
    children: list[Any] = [
        ui_forms.build_section_intro(
            title=title,
            title_component="H2",
            description=None,
            title_tooltip_target_id=resolved_tooltip_target_id,
            title_tooltip_id=resolved_tooltip_id,
            title_tooltip_text=description,
        ),
    ]
    if alert is not None:
        children.append(alert)

    progress = build_workflow_step_cards(
        steps=steps, completed_count=0, page_name=step_target_page_name,
        column_kwargs=column_kwargs or {}, compact=compact_steps,
    )
    children.append(html.Div(progress, id=progress_id) if progress_id is not None else progress)

    card_kwargs: dict[str, Any] = {
        "style": styling.merge_style(
            ui_forms.build_workflow_section_card_style(
                color_name=card_color or styling.get_workflow_page_header_color(),
            ),
            {"marginBottom": "0", "border": "0", "borderLeft": "0", "boxShadow": "none", "background": "transparent"},
            style_overrides,
        ),
    }
    if component_id is not None:
        card_kwargs["id"] = component_id

    return dbc.Card(
        dbc.CardBody(
            children,
            style={"padding": "0"},
        ),
        **card_kwargs,
    )


def build_workflow_progress_content(
    *,
    steps: Sequence[WorkflowStep],
    completed_count: int,
) -> html.Div:
    """Build the compact, state-aware workflow progress indicator."""
    step_list = _resolve_workflow_steps(steps)
    step_count = len(step_list)
    bounded_completed_count = max(0, min(int(completed_count), step_count))
    active_index = min(bounded_completed_count, max(step_count - 1, 0))
    active_step = step_list[active_index] if step_list else None
    progress_value = (100 * bounded_completed_count / step_count) if step_count else 0

    if active_step is None:
        status_text = "Workflow ready"
    elif bounded_completed_count >= step_count:
        status_text = "Workflow complete"
    else:
        status_text = f"Step {active_index + 1} of {step_count}: {active_step.title}"

    return html.Div(
        [
            html.Div(
                [
                    html.Strong("Workflow progress"),
                    html.Span(
                        f" · {bounded_completed_count}/{step_count} completed",
                        style={"opacity": 0.72},
                    ),
                    html.Span(
                        f" · {status_text}",
                        style={"marginLeft": "8px", "opacity": 0.86},
                    ),
                ],
                style={"fontSize": "0.88rem", "marginBottom": "6px"},
            ),
            dbc.Progress(
                value=progress_value,
                color="success" if bounded_completed_count >= step_count else "primary",
                striped=bounded_completed_count < step_count,
                animated=bounded_completed_count < step_count,
                style={"height": "12px", "borderRadius": "8px"},
            ),
            html.Div(
                [
                    dbc.Badge(
                        (
                            f"{step.number}. {step.title}: "
                            f"{'Complete' if index < bounded_completed_count else 'Current' if index == active_index else 'Blocked'}"
                        ),
                        color=(
                            "success"
                            if index < bounded_completed_count
                            else "primary"
                            if index == active_index
                            else "secondary"
                        ),
                        pill=True,
                        class_name="me-1 mb-1",
                    )
                    for index, step in enumerate(step_list)
                ],
                style={"marginTop": "8px"},
            ),
        ],
        style={
            "marginBottom": "14px",
            "position": "sticky",
            "top": "8px",
            "zIndex": 10,
            "padding": "10px 12px",
            "borderRadius": "8px",
            "background": "rgba(255, 255, 255, 0.96)",
            "boxShadow": "0 2px 8px rgba(0, 0, 0, 0.08)",
        },
    )


def build_workflow_step_cards(
    *,
    steps: Sequence[WorkflowStep],
    completed_count: int,
    page_name: str | None,
    column_kwargs: dict[str, Any],
    compact: bool = False,
) -> html.Div:
    """Render compact progress links with the original workflow callback IDs.

    The responsive layout adapts to the available width. The column and
    compact arguments remain accepted for existing callers.
    """
    items = []
    for index, step in enumerate(_resolve_workflow_steps(steps)):
        state = "complete" if index < completed_count else "current" if index == completed_count else "pending"
        content = [
            html.Span("✓" if state == "complete" else step.number, className="workflow-step-number"),
            html.Span(step.title),
        ]
        props = {
            "className": f"workflow-step workflow-step--{state}",
            "aria-label": f"Step {step.number}. {step.title}. {state.capitalize()}",
            "aria-description": step.description,
        }
        if state == "current":
            props["aria-current"] = "step"
        if page_name is None:
            items.append(html.Div(content, **props))
        else:
            items.append(html.Button(
                content, type="button", n_clicks=0,
                id={"type": WORKFLOW_STEP_CARD_ID_TYPE, "page": page_name, "section": str(step.number)},
                **props,
            ))
    return html.Div(items, className="workflow-steps", role="group", **{"aria-label": "Workflow progress"})


def _resolve_workflow_steps(
    steps: Sequence[WorkflowStep],
) -> list[WorkflowStep]:
    """Fill omitted step numbers and colors using their list positions."""
    resolved_steps: list[WorkflowStep] = []
    for index, step in enumerate(steps, start=1):
        resolved_steps.append(
            WorkflowStep(
                number=str(step.number or index),
                title=step.title,
                description=step.description,
                hover_description=step.hover_description,
                color_name=(
                    step.color_name or styling.get_workflow_section_color(index)
                ),
            )
        )
    return resolved_steps
