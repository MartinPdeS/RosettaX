"""Regression tests for application admin page."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import dash
import importlib
import pytest
from datetime import UTC, datetime, timedelta
from flask import Flask
from RosettaX.application import access
from RosettaX.pages.p22_admin import services
from RosettaX.utils import usage_metrics
from RosettaX.workflow.sidebar.services import (
    build_profile_picker_options,
    get_available_profiles,
)


def _collect_components_by_id(*, component) -> dict[str, object]:
    """Index components in the test layout by their identifiers."""
    component_id = getattr(component, "id", None)
    components = {component_id: component} if isinstance(component_id, str) else {}
    children = getattr(component, "children", None)

    if children is None:
        return components

    if isinstance(children, list | tuple):
        for child in children:
            components.update(_collect_components_by_id(component=child))
        return components

    components.update(_collect_components_by_id(component=children))
    return components


def _import_admin_main(monkeypatch: pytest.MonkeyPatch):
    """Import the admin page with dependencies prepared for testing."""
    monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

    admin_main = importlib.import_module("RosettaX.pages.p22_admin.main")
    return importlib.reload(admin_main)


class Test_AdminPage:
    """Regression checks for admin page."""

    def test_admin_page_registers_admin_path(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Check admin page registers admin path."""
        registered_pages: list[dict] = []
        monkeypatch.setattr(
            dash,
            "register_page",
            lambda *args, **kwargs: registered_pages.append(kwargs),
        )

        admin_main = importlib.import_module("RosettaX.pages.p22_admin.main")
        importlib.reload(admin_main)

        assert any(
            registration.get("path") == "/admin" for registration in registered_pages
        )

    def test_layout_denies_access_when_token_is_not_configured(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path,
    ) -> None:
        """Check layout denies access when token is not configured."""
        monkeypatch.delenv(services.ROSETTAX_ADMIN_TOKEN_ENV_VAR, raising=False)
        monkeypatch.setenv(
            usage_metrics.ROSETTAX_VISIT_LOG_PATH_ENV_VAR,
            str(tmp_path / "visit_log.jsonl"),
        )

        admin_main = _import_admin_main(monkeypatch)

        layout = admin_main.layout(token="anything")

        assert "admin-visits-over-time-graph" not in _collect_components_by_id(component=layout)

    def test_layout_denies_access_with_wrong_or_missing_token(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path,
    ) -> None:
        """Check layout denies access with wrong or missing token."""
        monkeypatch.setenv(services.ROSETTAX_ADMIN_TOKEN_ENV_VAR, "secret-token")
        monkeypatch.setenv(
            usage_metrics.ROSETTAX_VISIT_LOG_PATH_ENV_VAR,
            str(tmp_path / "visit_log.jsonl"),
        )

        admin_main = _import_admin_main(monkeypatch)

        missing_token_layout = admin_main.layout()
        wrong_token_layout = admin_main.layout(token="not-the-token")

        assert "admin-visits-over-time-graph" not in _collect_components_by_id(component=missing_token_layout)
        assert "admin-visits-over-time-graph" not in _collect_components_by_id(component=wrong_token_layout)

    def test_layout_grants_access_with_signed_session(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path,
    ) -> None:
        """Check layout grants access with a cookie issued by sign-in."""
        monkeypatch.setenv(services.ROSETTAX_ADMIN_TOKEN_ENV_VAR, "secret-token")
        monkeypatch.setenv(
            usage_metrics.ROSETTAX_VISIT_LOG_PATH_ENV_VAR,
            str(tmp_path / "visit_log.jsonl"),
        )
        monkeypatch.setenv(
            usage_metrics.ROSETTAX_USAGE_METRICS_PATH_ENV_VAR,
            str(tmp_path / "usage_metrics.json"),
        )

        usage_metrics.record_page_visit(
            ip_address="8.8.8.8",
            path="/",
            user_agent="Mozilla/5.0",
            visited_at="2026-09-08T10:00:00+00:00",
        )
        usage_metrics.record_page_visit(
            ip_address="8.8.8.8",
            path="/calibrate",
            user_agent="Mozilla/5.0",
            visited_at="2026-09-08T10:01:00+00:00",
            uploaded_filename="beads.fcs",
        )

        admin_main = _import_admin_main(monkeypatch)
        callbacks = {}

        def capture_callback(*_args, **_kwargs):
            """Record the registered callback so its modal content can be inspected."""
            def register(callback):
                """Register the callback by name and return it unchanged."""
                callbacks[callback.__name__] = callback
                return callback

            return register

        monkeypatch.setattr(dash, "callback", capture_callback)
        admin_page = admin_main.AdminPage().register_callbacks()
        flask_app = Flask(__name__)
        flask_app.config[access.HOSTED_CONFIG_KEY] = True
        flask_app.add_url_rule("/admin/login", view_func=access.admin_login, methods=["GET", "POST"])
        client = flask_app.test_client()
        response = client.post(
            "/admin/login?next=/settings", data={"token": "secret-token"}, base_url="https://localhost",
        )
        assert response.status_code == 303
        assert response.location == "/settings"
        cookie = response.headers["Set-Cookie"]
        assert all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=Strict"))
        with flask_app.test_request_context("/admin", headers={"Cookie": cookie.split(";", 1)[0]}):
            components_by_id = _collect_components_by_id(component=admin_page.layout())
            recent_visits_table = components_by_id["admin-recent-visits-table"]
            details, is_open, _ = callbacks["show_visit_details"](
                {"column_id": "details", "row_id": recent_visits_table.data[0]["id"]},
                recent_visits_table.data,
            )

        assert callbacks["toggle_updates"](1) == (True, "Resume updates")
        assert callbacks["toggle_updates"](2) == (False, "Pause updates")
        assert recent_visits_table.hidden_columns == ["ip_address"]
        assert recent_visits_table.page_size == 10
        assert components_by_id["admin-period"].kwargs["value"] == "all"
        assert is_open
        assert any(field.children == "beads.fcs" for field in details[1].children.children)
        assert "admin-visits-over-time-graph" in components_by_id
        assert "admin-page-breakdown-graph" in components_by_id
        assert {"name": "IP address", "id": "ip_address"} in recent_visits_table.columns
        assert recent_visits_table.data[0]["ip_address"] == "8.8.8.8"
        assert recent_visits_table.data[0]["activity"] == "File upload"
        assert recent_visits_table.data[0]["uploaded_filename"] == "beads.fcs"
        assert recent_visits_table.data[1]["activity"] == "Page visit"
        assert "admin-stat-total-visits" in components_by_id
        assert components_by_id["admin-stat-total-visits"].children == "1"
        assert "admin-stat-unique-visitors" in components_by_id
        assert "admin-stat-visits-today" in components_by_id
        assert "admin-stat-unique-visitors-today" in components_by_id
        assert "admin-stat-apply-clicks" in components_by_id
        assert "admin-stat-calibrated-files" in components_by_id

    def test_layout_denies_token_in_request_query_string(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path,
    ) -> None:
        """Require a session even when a URL contains the configured token."""
        monkeypatch.setenv(services.ROSETTAX_ADMIN_TOKEN_ENV_VAR, "secret-token")
        monkeypatch.setenv(
            usage_metrics.ROSETTAX_VISIT_LOG_PATH_ENV_VAR,
            str(tmp_path / "visit_log.jsonl"),
        )
        monkeypatch.setenv(
            usage_metrics.ROSETTAX_USAGE_METRICS_PATH_ENV_VAR,
            str(tmp_path / "usage_metrics.json"),
        )

        admin_main = _import_admin_main(monkeypatch)
        flask_app = Flask(__name__)

        with flask_app.test_request_context("/admin?token=secret-token"):
            layout = admin_main.layout()

        assert "admin-visits-over-time-graph" not in _collect_components_by_id(component=layout)


class Test_AdminServices:
    """Regression checks for admin services."""

    def test_token_gate_requires_configured_token(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Check token gate requires configured token."""
        monkeypatch.delenv(services.ROSETTAX_ADMIN_TOKEN_ENV_VAR, raising=False)

        assert not services.is_admin_access_granted("anything")
        assert not services.is_admin_access_granted(None)

    def test_token_gate_requires_exact_match(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Check token gate requires exact match."""
        monkeypatch.setenv(services.ROSETTAX_ADMIN_TOKEN_ENV_VAR, "secret-token")

        assert services.is_admin_access_granted("secret-token")
        assert not services.is_admin_access_granted("secret-token-extra")
        assert not services.is_admin_access_granted("")
        assert not services.is_admin_access_granted(None)

    def test_collect_admin_dashboard_data_aggregates_metrics_and_visits(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path,
    ) -> None:
        """Check collect admin dashboard data aggregates metrics and visits."""
        monkeypatch.setenv(
            usage_metrics.ROSETTAX_VISIT_LOG_PATH_ENV_VAR,
            str(tmp_path / "visit_log.jsonl"),
        )
        monkeypatch.setenv(
            usage_metrics.ROSETTAX_USAGE_METRICS_PATH_ENV_VAR,
            str(tmp_path / "usage_metrics.json"),
        )

        usage_metrics.record_apply_button_click()
        usage_metrics.record_page_visit(
            ip_address="8.8.8.8",
            path="/",
            user_agent="Mozilla/5.0",
            visited_at="2026-09-08T10:00:00+00:00",
        )

        dashboard_data = services.collect_admin_dashboard_data()

        assert dashboard_data.metrics.apply_button_click_count == 1
        assert dashboard_data.visit_summary.total_visits == 1
        assert dashboard_data.visit_summary.unique_visitor_count == 1
        assert dashboard_data.generated_at.endswith("UTC")

    @pytest.mark.parametrize(("period", "days"), [("today", 1), ("week", 7), ("month", 30)])
    def test_period_limits_traffic_only(self, monkeypatch, period, days):
        """Include the first UTC day and exclude older visits without changing totals."""
        today = datetime.now(UTC).date()
        events = [
            usage_metrics.VisitEvent(visited_at=(today - timedelta(days=age)).isoformat(), ip_address="8.8.8.8")
            for age in (days, days - 1)
        ]
        monkeypatch.setattr(usage_metrics, "load_visit_events", lambda **kwargs: events)
        monkeypatch.setattr(usage_metrics, "load_usage_metrics", lambda: usage_metrics.UsageMetrics(home_page_visit_count=50))
        data = services.collect_admin_dashboard_data(period=period)
        assert data.metrics.home_page_visit_count == 50
        assert data.visit_summary.total_visits == 1
        assert data.visit_summary.recent_activity == events[1:]

    def test_build_visits_over_time_figure_has_visit_and_unique_traces(self) -> None:
        """Check build visits over time figure has visit and unique traces."""
        visit_summary = usage_metrics.summarize_visit_events(
            [
                usage_metrics.VisitEvent(
                    visited_at="2026-09-07T10:00:00+00:00",
                    ip_address="8.8.8.8",
                    path="/",
                    user_agent="agent",
                ),
                usage_metrics.VisitEvent(
                    visited_at="2026-09-08T10:00:00+00:00",
                    ip_address="1.1.1.1",
                    path="/",
                    user_agent="agent",
                ),
            ]
        )

        figure = services.build_visits_over_time_figure(
            visit_summary=visit_summary,
            theme="dark",
        )

        assert len(figure.data) == 2
        assert list(figure.data[0].x) == ["2026-09-07", "2026-09-08"]
        assert list(figure.data[0].y) == [1, 1]
        assert list(figure.data[1].y) == [1, 1]

    def test_build_visits_over_time_figure_handles_empty_summary(self) -> None:
        """Check build visits over time figure handles empty summary."""
        figure = services.build_visits_over_time_figure(
            visit_summary=usage_metrics.VisitSummary(),
            theme="light",
        )

        assert len(figure.data) == 2
        assert list(figure.data[0].x) == []

    def test_build_page_breakdown_figure_orders_pages_by_visit_count(self) -> None:
        """Check build page breakdown figure orders pages by visit count."""
        visit_summary = usage_metrics.summarize_visit_events(
            [
                usage_metrics.VisitEvent(
                    visited_at="2026-09-08T10:00:00+00:00",
                    ip_address="8.8.8.8",
                    path="/",
                    user_agent="agent",
                ),
                usage_metrics.VisitEvent(
                    visited_at="2026-09-08T11:00:00+00:00",
                    ip_address="8.8.8.8",
                    path="/settings",
                    user_agent="agent",
                ),
                usage_metrics.VisitEvent(
                    visited_at="2026-09-08T12:00:00+00:00",
                    ip_address="1.1.1.1",
                    path="/settings",
                    user_agent="agent",
                ),
            ]
        )

        figure = services.build_page_breakdown_figure(
            visit_summary=visit_summary,
            theme="dark",
        )

        assert len(figure.data) == 1
        assert list(figure.data[0].y) == ["/", "/settings"]
        assert list(figure.data[0].x) == [1, 2]

    def test_build_recent_visit_rows_formats_table_rows(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Check build recent visit rows formats table rows."""
        visit_summary = usage_metrics.summarize_visit_events(
            [
                usage_metrics.VisitEvent(
                    visited_at="2026-09-08T10:00:00+00:00",
                    ip_address="8.8.8.8",
                    path="/",
                    user_agent="Mozilla/5.0",
                    location="Mountain View, California, United States",
                    organization="AS15169 Google LLC",
                ),
                usage_metrics.VisitEvent(
                    visited_at="2026-09-08T11:00:00+00:00",
                    ip_address="",
                    path="/help",
                    user_agent="",
                ),
            ],
            include_local=True,
        )

        rows = services.build_recent_visit_rows(visit_summary=visit_summary)

        assert len({row["id"] for row in rows}) == len(rows)
        assert [{key: value for key, value in row.items() if key != "id"} for row in rows] == [
            {
                "visited_at": "2026-09-08 11:00:00 UTC",
                "ip_address": "N/A",
                "location": "N/A",
                "organization": "N/A",
                "path": "/help",
                "user_agent": "N/A",
                "details": "View details",
                "activity": "Page visit",
                "uploaded_filename": "",
            },
            {
                "visited_at": "2026-09-08 10:00:00 UTC",
                "ip_address": "8.8.8.8",
                "location": "Mountain View, California, United States",
                "organization": "AS15169 Google LLC",
                "path": "/",
                "user_agent": "Mozilla/5.0",
                "details": "View details",
                "activity": "Page visit",
                "uploaded_filename": "",
            },
        ]


def test_hosted_settings_and_profiles_use_server_policy(monkeypatch):
    """Separate hosted administration, curated public profiles, and local editing."""
    monkeypatch.setenv(access.ADMIN_TOKEN_ENV_VAR, "server-qa-token")
    monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)
    settings = importlib.import_module("RosettaX.pages.p05_settings.main").SettingsPage()

    flask_app = Flask(__name__)
    flask_app.config[access.HOSTED_CONFIG_KEY] = True
    flask_app.add_url_rule("/admin/login", view_func=access.admin_login, methods=["GET", "POST"])
    browser_payload = {"profiles": {"Custom.json": {}, "default_profile.json": {"ui": {"show_graphs": False}}}}
    editor_id = "settings-values-profile-dropdown"

    with flask_app.test_request_context("/settings"):
        assert editor_id not in _collect_components_by_id(component=settings.layout())
        library = get_available_profiles(browser_payload=browser_payload)
        assert "Custom.json" not in library.profiles
        assert "Minimal.json" in library.profiles
        assert library.get_profile_payload()["ui"]["show_graphs"] is True
        assert [option["label"] for option in build_profile_picker_options(library=library)] == [
            "Default", "Diagnostic", "Minimal",
        ]

    client = flask_app.test_client()
    assert client.post("/admin/login", data={"token": "wrong"}).status_code == 403
    login = client.post("/admin/login", data={"token": "server-qa-token"})
    headers = {"Cookie": login.headers["Set-Cookie"].split(";", 1)[0]}
    with flask_app.test_request_context("/settings", headers=headers):
        assert editor_id in _collect_components_by_id(component=settings.layout())
        assert "Custom.json" in get_available_profiles(browser_payload=browser_payload).profiles

    with monkeypatch.context() as expired_session:
        expired_session.setattr(access, "ADMIN_SESSION_SECONDS", -1)
        with flask_app.test_request_context("/settings", headers=headers):
            assert editor_id not in _collect_components_by_id(component=settings.layout())

    monkeypatch.setenv(access.ADMIN_TOKEN_ENV_VAR, "replacement-qa-token")
    with flask_app.test_request_context("/settings", headers=headers):
        assert editor_id not in _collect_components_by_id(component=settings.layout())

    flask_app.config[access.HOSTED_CONFIG_KEY] = False
    with flask_app.test_request_context("/settings"):
        assert editor_id in _collect_components_by_id(component=settings.layout())
        assert "Custom.json" in get_available_profiles(browser_payload=browser_payload).profiles
