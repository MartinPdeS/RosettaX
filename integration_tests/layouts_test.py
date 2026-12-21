"""Construct every page with real Dash and Bootstrap property validation."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import dash
import dash_bootstrap_components as dbc
import json
import pytest
from dash.development.base_component import Component
from plotly.utils import PlotlyJSONEncoder
from RosettaX.application.pages import PAGE_MODULES
from RosettaX.utils import ui_forms


@pytest.mark.parametrize("module", PAGE_MODULES)
def test_registered_page_layout_uses_real_components(application, module):
    """Check registered page layout uses real components."""
    assert issubclass(dbc.Button, Component)
    page = dash.page_registry[module]
    with application.server.test_request_context(page["path"]):
        layout = page["layout"]
        component = layout() if callable(layout) else layout
        assert isinstance(component, Component)
        serialized = json.loads(json.dumps(component, cls=PlotlyJSONEncoder))
        assert "props" in serialized


@pytest.mark.parametrize("path", ["/", "/_dash-layout", "/_dash-dependencies"])
def test_real_dash_application_endpoints(application, path):
    """Check real Dash application endpoints."""
    response = application.server.test_client().get(path)
    assert response.status_code == 200
    if path != "/":
        assert response.is_json



@pytest.mark.parametrize("section_intro", [False, True])
def test_contextual_help_has_an_accessible_target(section_intro):
    """Keep intro headings focusable and use a separate help button for contextual titles."""
    title = "Upload bead FCS"
    if section_intro:
        header = ui_forms.build_section_intro(
            title=title,
            title_tooltip_target_id="card-title",
            title_tooltip_id="card-help",
            title_tooltip_text="Select an FCS file.",
        ).children[0]
        heading, tooltip = header.children
        assert heading.tabIndex == 0
        target = heading
    else:
        header = ui_forms.build_title_with_info(
            title=title,
            tooltip_target_id="card-title",
            tooltip_id="card-help",
            tooltip_text="Select an FCS file.",
        )
        heading, help_control = header.children
        target, tooltip = help_control.children
        assert isinstance(target, dash.html.Button)
        assert getattr(target, "aria-label") == f"Help for {title}"
        assert not hasattr(heading, "aria-describedby")
    assert heading.children == title
    assert getattr(target, "aria-describedby") == tooltip.id
    assert tooltip.target == target.id
    assert tooltip.children == "Select an FCS file."
