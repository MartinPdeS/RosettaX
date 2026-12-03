"""Regression tests for application FCS tool cards."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import dash
import dash_bootstrap_components as dbc
import importlib
import json
import pytest
from RosettaX.application.callbacks import register_application_callbacks
from RosettaX.workflow import calibration_cards
from typing import Any


def _find_component_by_id(component: Any, component_id: Any) -> Any | None:
    """Find a component by its identifier in the test layout."""
    if getattr(component, "id", None) == component_id:
        return component

    children = getattr(component, "children", None)
    if isinstance(children, (list, tuple)):
        for child in children:
            found = _find_component_by_id(child, component_id)
            if found is not None:
                return found
    elif children is not None:
        return _find_component_by_id(children, component_id)

    return None


def _find_component_by_type(component: Any, component_type: type) -> Any | None:
    """Find the first component of a given type in the layout tree."""
    if isinstance(component, component_type):
        return component

    children = getattr(component, "children", None)
    if isinstance(children, (list, tuple)):
        for child in children:
            found = _find_component_by_type(child, component_type)
            if found is not None:
                return found
    elif children is not None:
        return _find_component_by_type(children, component_type)
    return None


def _collect_text(component: Any) -> list[str]:
    """Collect text recursively from the test component tree."""
    if isinstance(component, str):
        return [component]

    children = getattr(component, "children", None)
    if isinstance(children, (list, tuple)):
        return [text for child in children for text in _collect_text(child)]
    return _collect_text(children) if children is not None else []


def _callback_input_id_types(callback: dict[str, Any]) -> set[str]:
    """Collect pattern identifier types used by callback inputs."""
    component_id_types = set()
    for callback_input in callback["inputs"]:
        component_id = callback_input["id"]
        if isinstance(component_id, str) and component_id.startswith("{"):
            component_id = json.loads(component_id)
        if isinstance(component_id, dict):
            component_id_types.add(component_id["type"])
    return component_id_types


@pytest.mark.parametrize(
    ("module_name", "page_class_name", "title", "action_id_name"),
    [
        ("RosettaX.pages.p10_visualization.main", "VisualizationPage", "Visualization", "graph"),
        ("RosettaX.pages.p21_fcs_slicer.main", "FCSSlicerPage", "Slicing", "export_button"),
        ("RosettaX.pages.p24_fcs_merge.main", "FCSMergePage", "FCS Merge", "export_button"),
    ],
)
def test_fcs_tool_layouts_group_controls_in_one_card(
    monkeypatch,
    module_name: str,
    page_class_name: str,
    title: str,
    action_id_name: str,
) -> None:
    """Check that the page heading, upload, and action are in one open card."""
    monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)
    page_module = importlib.import_module(module_name)
    page = getattr(page_module, page_class_name)()
    layout = page.layout()

    card, = [child for child in layout.children if isinstance(child, dbc.Card)]
    header, body = card.children
    assert isinstance(header, dbc.CardHeader)
    assert _collect_text(header) == [title]
    assert _find_component_by_type(header, dbc.Tooltip) is None
    assert isinstance(body, dbc.CardBody)
    assert _find_component_by_type(body, dbc.Collapse) is None
    assert _find_component_by_id(body, page.ids.upload) is not None
    assert _find_component_by_id(body, getattr(page.ids, action_id_name)) is not None


def test_card_toggle_callback_uses_one_writer_for_workflow_step_actions() -> None:
    """Check card toggle callback uses one writer for workflow step actions."""
    app = dash.Dash(__name__, suppress_callback_exceptions=True)
    register_application_callbacks(app)

    card_callbacks = [
        callback
        for callback in app._callback_list
        if calibration_cards.COLLAPSE_ID_TYPE in str(callback["output"])
    ]
    callback_input_types = _callback_input_id_types(card_callbacks[0])

    assert len(card_callbacks) == 1
    assert callback_input_types == {
        calibration_cards.TOGGLE_ID_TYPE,
        calibration_cards.WORKFLOW_STEP_CARD_ID_TYPE,
    }


def test_card_toggle_callback_reads_active_runtime_preference() -> None:
    """Check card defaults use the resolved active runtime profile."""
    app = dash.Dash(__name__, suppress_callback_exceptions=True)
    register_application_callbacks(app)

    card_callback = next(
        callback
        for callback in app._callback_list
        if any(
            calibration_cards.TOGGLE_ID_TYPE in str(callback_input["id"])
            for callback_input in callback["inputs"]
        )
    )

    input_ids = {str(callback_input["id"]) for callback_input in card_callback["inputs"]}
    assert "browser-profiles-store" not in input_ids
    assert "runtime-config-store" in input_ids
