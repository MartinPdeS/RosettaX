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
def test_card_tooltip_targets_the_title(section_intro):
    """Expose the help tooltip through the title text and keyboard focus."""
    title = "Upload bead FCS"
    if section_intro:
        header = ui_forms.build_section_intro(
            title=title,
            title_tooltip_target_id="card-title",
            title_tooltip_id="card-help",
            title_tooltip_text="Select an FCS file.",
        ).children[0]
    else:
        header = ui_forms.build_title_with_info(
            title=title,
            tooltip_target_id="card-title",
            tooltip_id="card-help",
            tooltip_text="Select an FCS file.",
        )
    heading, tooltip = header.children
    assert heading.children == title
    assert heading.tabIndex == 0
    assert getattr(heading, "aria-describedby") == tooltip.id
    assert tooltip.target == heading.id
    assert tooltip.children == "Select an FCS file."
