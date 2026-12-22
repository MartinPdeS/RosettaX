
import hashlib
import logging
import plotly.graph_objects as go
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from RosettaX.application.access import (
    ADMIN_TOKEN_ENV_VAR,
    get_admin_token,
    matches_admin_token,
)
from RosettaX.utils import usage_metrics
from typing import Any

logger = logging.getLogger(__name__)


ROSETTAX_ADMIN_TOKEN_ENV_VAR = ADMIN_TOKEN_ENV_VAR
ROSETTAX_IPINFO_TOKEN_ENV_VAR = "ROSETTAX_IPINFO_TOKEN"

_IPINFO_CACHE: dict[str, dict[str, str]] = {}
_IPINFO_CACHE_LOCK = threading.Lock()

_VISITS_BAR_COLOR = "#0d6efd"
_UNIQUE_VISITORS_LINE_COLOR = "#20c997"


@dataclass(frozen=True)
class AdminDashboardData:
    """
    Snapshot of all server-side data shown on the admin dashboard.
    """

    metrics: usage_metrics.UsageMetrics = field(
        default_factory=usage_metrics.UsageMetrics,
    )
    visit_summary: usage_metrics.VisitSummary = field(
        default_factory=usage_metrics.VisitSummary,
    )
    generated_at: str = ""


def get_configured_admin_token() -> str:
    """
    Resolve the admin access token configured on the server.
    """
    return get_admin_token()


def is_admin_access_granted(provided_token: Any) -> bool:
    """
    Grant admin access only when a token is configured and matches exactly.

    When no token is configured the admin page stays disabled entirely.
    """
    return matches_admin_token(candidate=str(provided_token or ""))


def collect_admin_dashboard_data(*, period: str = "all") -> AdminDashboardData:
    """
    Load all-time counters and filter activity by UTC calendar days.

    Parameters
    ----------
    period : str
        One of all, today, week (seven days) or month (thirty days).

    Returns
    -------
    AdminDashboardData
        Server totals and traffic for the selected period.
    """
    try:
        metrics = usage_metrics.load_usage_metrics()
    except Exception:
        logger.exception("Failed to load usage metrics for the admin dashboard.")
        metrics = usage_metrics.UsageMetrics()

    try:
        visit_events = usage_metrics.load_visit_events(include_uploads=True)
    except Exception:
        logger.exception("Failed to load visit events for the admin dashboard.")
        visit_events = []

    today = datetime.now(UTC).date()
    days = {"today": 1, "week": 7, "month": 30}.get(period)
    if days:
        start = (today - timedelta(days=days - 1)).isoformat()
        visit_events = [event for event in visit_events if start <= event.visited_at[:10] <= today.isoformat()]

    visit_summary = usage_metrics.summarize_visit_events(visit_events, recent_limit=200, today=today.isoformat())

    return AdminDashboardData(
        metrics=metrics,
        visit_summary=visit_summary,
        generated_at=_current_utc_display_timestamp(),
    )


def build_visits_over_time_figure(
    *,
    visit_summary: usage_metrics.VisitSummary,
    theme: str = "dark",
) -> go.Figure:
    """
    Build the daily visits and unique visitors graph.
    """
    daily = visit_summary.daily

    figure = go.Figure()
    figure.add_bar(
        x=daily.dates,
        y=daily.visit_counts,
        name="Visits",
        marker_color=_VISITS_BAR_COLOR,
        hovertemplate="%{x}<br>%{y} visit(s)<extra></extra>",
    )
    figure.add_scatter(
        x=daily.dates,
        y=daily.unique_visitor_counts,
        name="Unique visitors",
        mode="lines+markers",
        line={"color": _UNIQUE_VISITORS_LINE_COLOR, "width": 2},
        hovertemplate="%{x}<br>%{y} unique visitor(s)<extra></extra>",
    )

    if not daily.dates:
        figure.add_annotation(
            text="No visits recorded yet.",
            showarrow=False,
            font={"size": 14},
        )

    figure.update_layout(
        xaxis={"type": "category", "nticks": 5},
        yaxis_title="Visits",
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
        },
    )

    return _apply_admin_figure_style(figure, theme=theme)


def build_page_breakdown_figure(
    *,
    visit_summary: usage_metrics.VisitSummary,
    theme: str = "dark",
) -> go.Figure:
    """
    Build the per-page visit count horizontal bar graph.
    """
    page_visit_counts = visit_summary.page_visit_counts
    paths = [path for path, _count in page_visit_counts][::-1]
    counts = [count for _path, count in page_visit_counts][::-1]

    figure = go.Figure(
        go.Bar(
            x=counts,
            y=paths,
            orientation="h",
            marker_color=_VISITS_BAR_COLOR,
            hovertemplate="%{y}<br>%{x} visit(s)<extra></extra>",
        )
    )

    if not page_visit_counts:
        figure.add_annotation(
            text="No visits recorded yet.",
            showarrow=False,
            font={"size": 14},
        )

    figure.update_layout(
        xaxis_title="Visits",
        yaxis={"automargin": True},
    )

    return _apply_admin_figure_style(figure, theme=theme)


def build_recent_visit_rows(
    *,
    visit_summary: usage_metrics.VisitSummary,
) -> list[dict[str, str]]:
    """
    Convert the most recent activity into DataTable rows.
    """
    return [
        {
            "visited_at": format_visit_timestamp_for_display(event.visited_at),
            "ip_address": event.ip_address or "N/A",
            "location": event.location or "N/A",
            "organization": event.organization or "N/A",
            "path": event.path,
            "id": hashlib.sha256(repr((event, index)).encode("utf-8")).hexdigest(),
            "details": "View details",
            "user_agent": event.user_agent or "N/A",
            "activity": "File upload" if event.uploaded_filename else "Page visit",
            "uploaded_filename": event.uploaded_filename,
        }
        for index, event in enumerate(reversed(visit_summary.recent_activity or visit_summary.recent_visits))
    ][::-1]


def format_visit_timestamp_for_display(visited_at: str) -> str:
    """
    Format an ISO visit timestamp for the recent visits table.
    """
    try:
        parsed_timestamp = datetime.fromisoformat(str(visited_at))
    except (TypeError, ValueError):
        return str(visited_at or "")

    return f"{parsed_timestamp.strftime('%Y-%m-%d %H:%M:%S')} UTC"


def _current_utc_display_timestamp() -> str:
    return f"{datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S')} UTC"


def _apply_admin_figure_style(figure: go.Figure, *, theme: str) -> go.Figure:
    is_dark_theme = str(theme).strip().lower() == "dark"

    font_color = (
        "rgba(255, 255, 255, 0.85)" if is_dark_theme else "rgba(0, 0, 0, 0.85)"
    )
    grid_color = (
        "rgba(255, 255, 255, 0.12)" if is_dark_theme else "rgba(0, 0, 0, 0.12)"
    )

    figure.update_layout(
        template="plotly_dark" if is_dark_theme else "plotly_white",
        paper_bgcolor="rgba(0, 0, 0, 0)",
        plot_bgcolor="rgba(0, 0, 0, 0)",
        font={"color": font_color},
        margin={"l": 48, "r": 20, "t": 12, "b": 50},
    )
    figure.update_xaxes(gridcolor=grid_color)
    figure.update_yaxes(gridcolor=grid_color)

    return figure
