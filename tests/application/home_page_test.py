"""Regression tests for application home page."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import dash
import importlib
import pytest
from RosettaX.utils.usage_metrics import UsageMetrics


def _collect_text(component) -> list[str]:
    """Collect text recursively from the test component tree."""
    if component is None:
        return []

    if isinstance(component, str):
        return [component]

    children = getattr(component, "children", None)

    if children is None:
        return []

    if isinstance(children, (list, tuple)):
        collected: list[str] = []
        for child in children:
            collected.extend(_collect_text(child))
        return collected

    return _collect_text(children)


def _collect_components(component) -> list[object]:
    """Collect components recursively from the test layout."""
    if component is None or isinstance(component, str):
        return []

    collected = [component]
    children = getattr(component, "children", None)

    if isinstance(children, (list, tuple)):
        for child in children:
            collected.extend(_collect_components(child))
    else:
        collected.extend(_collect_components(children))

    return collected


class Test_HomePage:
    """Regression checks for home page."""

    def test_layout_shows_home_views_inside_banner(
        self,
        monkeypatch,
    ) -> None:
        """Check the banner view count, embedded support strip, and resource icons."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        home_main = importlib.import_module("RosettaX.pages.p01_home.main")
        home_main = importlib.reload(home_main)

        monkeypatch.setattr(
            home_main.usage_metrics,
            "record_home_page_visit",
            lambda: UsageMetrics(
                apply_button_click_count=12,
                total_calibrated_files=34,
                home_page_visit_count=56,
            ),
        )
        layout = home_main.HomePage().layout()
        text_nodes = _collect_text(layout)

        hero = next(section for section in layout.children if section.className == "home-hero")
        hero_text = _collect_text(hero)
        assert "RosettaX" in hero_text
        expected_version = home_main.resolve_software_version_label()
        assert expected_version in hero_text
        assert "Support Developer" in text_nodes
        assert "Project resources" not in text_nodes
        heading = next(item for item in _collect_components(hero) if getattr(item, "id", None) == "home-title")
        assert "".join(_collect_text(heading)) == "Flow cytometry calibration"
        hero_links = {item.href for item in _collect_components(hero) if hasattr(item, "href")}
        assert {"/calibrate", "/documentation"} <= hero_links
        assert "Build a calibration" in text_nodes
        assert "FCS tools" in text_nodes
        assert "Sample files & tutorials" in text_nodes
        assert "RosettaX usage metrics." not in text_nodes
        assert "Total calibrated files" not in text_nodes
        assert "34" not in text_nodes
        assert "12" not in text_nodes
        support = next(section for section in hero.children if section.className == "home-support-strip")
        support_text = _collect_text(support)
        assert "Home page views" in support_text
        assert "56" in support_text
        assert "Star on GitHub" in support_text

        resources = next(section for section in layout.children if section.className == "home-resource-links")
        assert [link.href for link in resources.children] == [
            "/citation",
            "https://www.vesiclecenter.com/",
            "/documentation/install-local",
        ]
        for link in resources.children:
            assert link.children[0].className == "home-small-icon"
            assert getattr(link.children[0], "aria-hidden") == "true"

        link_destinations = {component.href for component in _collect_components(layout) if hasattr(component, "href")}
        assert {
            "/calibrate", "/fluorescence", "/scattering", "/cross-calibration", "/studio/fluorescence",
            "/fcs-inspector", "/visualization", "/fcs-gating", "/fcs-slicer", "/fcs-merge", "/sample-files", "/tutorials",
        } <= link_destinations


@pytest.mark.parametrize(
    "installed_version, generated_version, expected",
    [
        ("1.2.3", "0.0", "v1.2.3"),
        ("1.2.3", "0.9.0", "v1.2.3"),
        ("0.0", "0.9.0", "v0.9.0"),
        (None, "0.9.0", "v0.9.0"),
        ("v0.9.0", "0.0", "v0.9.0"),
        ("0.0.1", "0.0", "v0.0.1"),
        ("0.0.dev2", "0.9.0", "v0.9.0"),
        (None, "0.0.0", "Unavailable"),
    ],
)
def test_home_version_resolves_installed_metadata_and_source_fallback(
    monkeypatch,
    installed_version,
    generated_version,
    expected,
):
    """Check home version resolves installed metadata and source fallback."""
    monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)
    home_main = importlib.import_module("RosettaX.pages.p01_home.main")

    def read_installed_version(_name):
        """Read the version expected by the installed-package check."""
        if installed_version is None:
            raise home_main.importlib.metadata.PackageNotFoundError("RosettaX")
        return installed_version

    monkeypatch.setattr(home_main.importlib.metadata, "version", read_installed_version)
    monkeypatch.setattr(home_main, "__version__", generated_version)
    assert home_main.resolve_software_version_label() == expected
    assert expected in _collect_text(home_main.HomePage()._github_tag_widget())


class Test_GitHubTagResolution:
    """Regression checks for git hub tag resolution."""

    def test_resolve_latest_github_tag_label_uses_ttl_cache(
        self,
        monkeypatch,
    ) -> None:
        """Check resolve latest github tag label uses ttl cache."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        home_main = importlib.import_module("RosettaX.pages.p01_home.main")
        home_main = importlib.reload(home_main)

        current_time = {"value": 100.0}
        fetched_labels = iter(["v1.2.3", "v1.2.4"])

        monkeypatch.setattr(
            home_main.time,
            "monotonic",
            lambda: current_time["value"],
        )
        monkeypatch.setattr(
            home_main,
            "_fetch_latest_github_tag_label",
            lambda: next(fetched_labels),
        )

        assert home_main.resolve_latest_github_tag_label() == "v1.2.3"

        current_time["value"] += home_main.GITHUB_TAG_CACHE_TTL_SECONDS - 1.0
        assert home_main.resolve_latest_github_tag_label() == "v1.2.3"

        current_time["value"] += 2.0
        assert home_main.resolve_latest_github_tag_label() == "v1.2.4"

    def test_resolve_latest_github_tag_label_falls_back_to_last_known_tag(
        self,
        monkeypatch,
    ) -> None:
        """Check resolve latest github tag label falls back to last known tag."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        home_main = importlib.import_module("RosettaX.pages.p01_home.main")
        home_main = importlib.reload(home_main)

        current_time = {"value": 100.0}
        fetched_labels = iter(["v1.2.3", None])

        monkeypatch.setattr(
            home_main.time,
            "monotonic",
            lambda: current_time["value"],
        )
        monkeypatch.setattr(
            home_main,
            "_fetch_latest_github_tag_label",
            lambda: next(fetched_labels),
        )

        assert home_main.resolve_latest_github_tag_label() == "v1.2.3"

        current_time["value"] += home_main.GITHUB_TAG_CACHE_TTL_SECONDS + 1.0
        assert home_main.resolve_latest_github_tag_label() == "v1.2.3"
