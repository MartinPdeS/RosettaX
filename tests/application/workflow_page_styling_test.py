"""Regression tests for application workflow page styling."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import dash
import importlib
import pytest
from dash import html
from RosettaX.pages.p02_fluorescence.sections.s00_header import (
    layout as fluorescence_header_layout,
)
from RosettaX.pages.p03_scattering.sections.s00_header import Header as ScatteringHeader
from RosettaX.ui import WorkflowHeader, WorkflowStep, build_workflow_progress_content
from RosettaX.utils import styling
from types import SimpleNamespace


class Test_WorkflowPageStyling:
    """Regression checks for workflow page styling."""

    def test_guide_banners_start_outside_cards(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Keep Guides & examples headings aligned with workflow banners."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)
        monkeypatch.setattr(dash, "get_asset_url", lambda path: f"/assets/{path}")
        for module in ("p06_help", "p07_documentation", "p09_sample_files", "p25_tutorials"):
            layout = importlib.import_module(f"RosettaX.pages.{module}.main").layout
            page = layout() if callable(layout) else layout
            assert (page.style or {}).get("paddingTop", "0px") == "0px"
            first = page.children[0]
            assert isinstance(first, html.Header | html.H1)
            if "rosettax-page-banner" not in getattr(first, "className", "").split():
                first = first.children[0]
            assert "rosettax-page-banner" in first.className.split()

    def test_section_step_uses_its_position_for_number_and_color(self) -> None:
        """Look up a section's step after the workflow order changes."""
        first = WorkflowStep(
            title="First",
            description="First description",
        )
        second = WorkflowStep(
            title="Second",
            description="Second description",
        )
        header = WorkflowHeader(title="Example", description="Example", steps=[second, first])

        numbered_first = header.get_workflow_step(workflow_step=first)
        assert numbered_first.number == "2"
        assert numbered_first.color_name == styling.get_workflow_section_color(2)
        assert numbered_first.tooltip_text == first.description

    def test_workflow_page_color_scheme_uses_shared_sequence(self) -> None:
        """Check workflow page color scheme uses shared sequence."""
        assert styling.get_workflow_page_header_color() == "green"
        assert [
            styling.get_workflow_section_color(section_number)
            for section_number in range(1, 7)
        ] == [
            "yellow",
            "blue",
            "orange",
            "cyan",
            "purple",
            "gray",
        ]

    def test_calibration_headers_share_a_compact_progress_row(self) -> None:
        """Keep progress steps accessible without native hover popups."""
        section = SimpleNamespace(card_color=styling.get_workflow_page_header_color())
        for card in (
            fluorescence_header_layout.get_layout(section),
            ScatteringHeader(page=SimpleNamespace()).get_layout(),
        ):
            assert card.children.children[0].children[0].className == "rosettax-page-banner"
            progress = card.children.children[1]
            assert progress.className == "workflow-steps"
            assert "workflow-step--current" in progress.children[0].className
            assert "workflow-step--pending" in progress.children[1].className
            assert not getattr(progress.children[0], "title", None)
            assert getattr(progress.children[0], "aria-description")
            assert len(progress.children[0].children) == 2

    def test_compact_progress_keeps_navigation_and_completion_state(self) -> None:
        """Keep all section buttons reachable as work progresses."""
        header = WorkflowHeader(
            title="Calibration", description="",
            steps=[WorkflowStep(title=name) for name in ("Load", "Fit", "Save")],
        )
        steps = header.build_progress(completed_count=1, page_name="scattering").children
        assert [step.id["section"] for step in steps] == ["1", "2", "3"]
        assert [step.children[0].children for step in steps] == ["✓", "2", "3"]
        assert "workflow-step--complete" in steps[0].className
        assert "workflow-step--current" in steps[1].className
        assert "workflow-step--pending" in steps[2].className

    def test_workflow_progress_identifies_complete_current_and_blocked_steps(self) -> None:
        """Check workflow progress identifies complete current and blocked steps."""
        progress = build_workflow_progress_content(
            steps=[
                WorkflowStep("1", "Upload", "", "yellow"),
                WorkflowStep("2", "Review", "", "blue"),
                WorkflowStep("3", "Save", "", "gray"),
            ],
            completed_count=1,
        )

        status_badges = progress.children[2].children
        assert status_badges[0].children == "1. Upload: Complete"
        assert status_badges[1].children == "2. Review: Current"
        assert status_badges[2].children == "3. Save: Blocked"
