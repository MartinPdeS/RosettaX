import dash
import dash_bootstrap_components as dbc
from . import services
from .ids import Ids
from dash import Input, Output, State, dash_table, dcc, html
from dash.exceptions import PreventUpdate
from RosettaX.application.access import has_admin_session
from typing import Any

REFRESH_INTERVAL_MILLISECONDS = 30_000


class AdminPage:
    """
    Hidden administration dashboard with usage analytics graphs.

    The page is not linked from the sidebar. It is served at /admin and is
    only rendered for a signed administrator session.
    """

    def __init__(self) -> None:
        self.ids = Ids()

    def layout(self, **_kwargs) -> dbc.Container:
        """Render the dashboard for an authenticated administrator."""
        if not has_admin_session():
            return self._access_denied_layout()

        return self._dashboard_layout()

    def register_callbacks(self) -> "AdminPage":
        @dash.callback(
            Output(self.ids.stat_home_visits, "children"),
            Output(self.ids.stat_total_visits, "children"),
            Output(self.ids.stat_unique_visitors, "children"),
            Output(self.ids.stat_visits_today, "children"),
            Output(self.ids.stat_unique_visitors_today, "children"),
            Output(self.ids.stat_apply_clicks, "children"),
            Output(self.ids.stat_calibrated_files, "children"),
            Output(self.ids.visits_over_time_graph, "figure"),
            Output(self.ids.page_breakdown_graph, "figure"),
            Output(self.ids.events, "data"),
            Output(self.ids.last_updated, "children"),
            Input(self.ids.refresh_interval, "n_intervals"),
            Input(self.ids.refresh_button, "n_clicks"),
            Input("visit-tracking-store", "data"),
            Input("theme-store", "data"),
            Input(self.ids.period, "value"),
            prevent_initial_call=False,
        )
        def refresh_admin_dashboard(
            _n_intervals: Any,
            _n_clicks: Any,
            _visit_tracking_signal: Any,
            theme_store_data: Any,
            period: str,
        ):
            if not has_admin_session():
                raise PreventUpdate
            theme = "dark"

            if isinstance(theme_store_data, dict):
                theme = str(theme_store_data.get("theme", "dark"))

            dashboard_state = self._resolve_dashboard_state(theme=theme, period=period)

            return (
                dashboard_state["home_visits"],
                dashboard_state["total_visits"],
                dashboard_state["unique_visitors"],
                dashboard_state["visits_today"],
                dashboard_state["unique_visitors_today"],
                dashboard_state["apply_clicks"],
                dashboard_state["calibrated_files"],
                dashboard_state["visits_over_time_figure"],
                dashboard_state["page_breakdown_figure"],
                dashboard_state["recent_visit_rows"],
                dashboard_state["last_updated"],
            )

        @dash.callback(
            Output(self.ids.refresh_interval, "disabled"),
            Output(self.ids.pause, "children"),
            Input(self.ids.pause, "n_clicks"),
        )
        def toggle_updates(clicks):
            """Pause automatic refresh while keeping manual refresh available."""
            paused = bool((clicks or 0) % 2)
            return paused, "Resume updates" if paused else "Pause updates"

        @dash.callback(
            Output(self.ids.recent_visits_table, "data"),
            Output(self.ids.recent_visits_table, "hidden_columns"),
            Output(self.ids.event_count, "children"),
            Output(self.ids.recent_visits_table, "page_current"),
            Input(self.ids.events, "data"),
            Input(self.ids.search, "value"),
            Input(self.ids.addresses, "value"),
            State(self.ids.recent_visits_table, "page_current"),
        )
        def filter_activity(rows, query, show_addresses, current_page):
            """Filter the latest activity and retain pagination on refresh."""
            if not has_admin_session():
                raise PreventUpdate
            fields = ["location", "path", "organization", "uploaded_filename", "activity"]
            if show_addresses:
                fields.append("ip_address")
            term = (query or "").strip().casefold()
            matches = [row for row in rows if any(term in row[key].casefold() for key in fields)]
            page = current_page or 0
            if dash.ctx.triggered_id != self.ids.events or page * 10 >= len(matches):
                page = 0
            return matches, [] if show_addresses else ["ip_address"], f"{len(matches)} of {len(rows)} events", page

        @dash.callback(
            Output(self.ids.recent_visit_details, "children"),
            Output(self.ids.recent_visit_details, "is_open"),
            Output(self.ids.recent_visits_table, "active_cell"),
            Input(self.ids.recent_visits_table, "active_cell"),
            State(self.ids.recent_visits_table, "data"),
            prevent_initial_call=True,
        )
        def show_visit_details(active_cell, rows):
            """Open the selected visit by row ID, including after sorting or filtering."""
            if not has_admin_session():
                raise PreventUpdate
            if not active_cell or active_cell.get("column_id") != "details":
                raise PreventUpdate
            row_id = active_cell.get("row_id")
            row = next((candidate for candidate in rows or [] if candidate.get("id") == row_id), None)
            if row is None:
                raise PreventUpdate
            uploaded_filename = row.get("uploaded_filename")
            fields = [
                html.Dt("Location"),
                html.Dd(row["location"]),
                html.Dt("IP address"),
                html.Dd(row["ip_address"]),
                html.Dt("Organization"),
                html.Dd(row["organization"]),
                html.Dt("User agent"),
                html.Dd(row["user_agent"], className="text-break"),
            ]
            if uploaded_filename:
                fields[0:0] = [html.Dt("Uploaded file"), html.Dd(uploaded_filename, className="text-break")]
            title = "Upload details" if uploaded_filename else "Visit details"
            details = [
                dbc.ModalHeader(dbc.ModalTitle(f"{title} · {row['visited_at']}")),
                dbc.ModalBody(html.Dl(fields, className="mb-0")),
            ]
            return details, True, None

        return self

    def _resolve_dashboard_state(self, *, theme: str, period: str = "all") -> dict[str, Any]:
        dashboard_data = services.collect_admin_dashboard_data(period=period)
        visit_summary = dashboard_data.visit_summary
        metrics = dashboard_data.metrics

        return {
            "home_visits": str(metrics.home_page_visit_count),
            "total_visits": str(visit_summary.total_visits),
            "unique_visitors": str(visit_summary.unique_visitor_count),
            "visits_today": str(visit_summary.visits_today),
            "unique_visitors_today": str(visit_summary.unique_visitors_today),
            "apply_clicks": str(metrics.apply_button_click_count),
            "calibrated_files": str(metrics.total_calibrated_files),
            "visits_over_time_figure": services.build_visits_over_time_figure(
                visit_summary=visit_summary,
                theme=theme,
            ),
            "page_breakdown_figure": services.build_page_breakdown_figure(
                visit_summary=visit_summary,
                theme=theme,
            ),
            "recent_visit_rows": services.build_recent_visit_rows(
                visit_summary=visit_summary,
            ),
            "last_updated": f"Last updated: {dashboard_data.generated_at}",
        }

    def _dashboard_layout(self) -> dbc.Container:
        """Render server totals, traffic charts and a searchable activity log."""
        state = self._resolve_dashboard_state(theme="light")
        ids = self.ids
        totals = [
            ("Home visits", ids.stat_home_visits, "home_visits"),
            ("Apply clicks", ids.stat_apply_clicks, "apply_clicks"),
            ("Calibrated files", ids.stat_calibrated_files, "calibrated_files"),
        ]
        traffic = [
            ("Views", ids.stat_total_visits, "total_visits"),
            ("Distinct IPs", ids.stat_unique_visitors, "unique_visitors"),
            ("Views today", ids.stat_visits_today, "visits_today"),
            ("Distinct IPs today", ids.stat_unique_visitors_today, "unique_visitors_today"),
        ]
        charts = [
            ("Page views over time", ids.visits_over_time_graph, "visits_over_time_figure"),
            ("Most visited pages", ids.page_breakdown_graph, "page_breakdown_figure"),
        ]
        return dbc.Container(
            [
                dcc.Interval(id=ids.refresh_interval, interval=REFRESH_INTERVAL_MILLISECONDS),
                dcc.Store(id=ids.events, data=state["recent_visit_rows"]),
                html.Header(
                    [
                        html.H1("Administration"),
                        html.Small(state["last_updated"], id=ids.last_updated, role="status"),
                        dbc.Button("Pause updates", id=ids.pause, color="secondary", outline=True, size="sm"),
                        dbc.Button("Refresh", id=ids.refresh_button, color="primary", size="sm"),
                        html.Form(
                            dbc.Button("Sign out", type="submit", color="secondary", outline=True, size="sm"),
                            action="/admin/logout",
                            method="post",
                        ),
                    ],
                    className="admin-bar",
                ),
                html.H2("Server totals"),
                self._stat_cards(metrics=totals, state=state),
                html.Div(
                    [
                        html.H2("Traffic overview"),
                        html.Label("Traffic period", htmlFor=ids.period, className="visually-hidden"),
                        dbc.Select(
                            id=ids.period,
                            value="all",
                            size="sm",
                            options=[
                                {"label": "All retained visits", "value": "all"},
                                {"label": "Today", "value": "today"},
                                {"label": "Last 7 days", "value": "week"},
                                {"label": "Last 30 days", "value": "month"},
                            ],
                        ),
                    ],
                    className="admin-bar",
                ),
                self._stat_cards(metrics=traffic, state=state),
                html.Div(
                    [
                        html.Article(
                            [
                                html.H3(title),
                                dcc.Graph(
                                    id=graph_id,
                                    figure=state[key],
                                    config={"displayModeBar": False},
                                    style={"height": "300px"},
                                    responsive=True,
                                ),
                            ]
                        )
                        for title, graph_id, key in charts
                    ],
                    className="admin-charts",
                ),
                html.Small(
                    "Periods use UTC calendar days. Views exclude uploads. Several people may share an IP address."
                ),
                html.Article(
                    [
                        html.Div(
                            [
                                html.H2("Activity log"),
                                html.Label("Search activity", htmlFor=ids.search, className="visually-hidden"),
                                dbc.Input(
                                    id=ids.search,
                                    type="search",
                                    placeholder="Location, page, network or file",
                                    size="sm",
                                ),
                                dbc.Checkbox(id=ids.addresses, label="Show IPs", value=False),
                            ],
                            className="admin-bar",
                        ),
                        html.Div(
                            [
                                html.Small("Latest 200 visits and uploads in this period"),
                                html.Small(id=ids.event_count, role="status"),
                            ],
                            className="admin-bar",
                        ),
                        dash_table.DataTable(
                            id=self.ids.recent_visits_table,
                            columns=[
                                {"name": "Time (UTC)", "id": "visited_at"},
                                {"name": "Activity", "id": "activity"},
                                {"name": "Location", "id": "location"},
                                {"name": "IP address", "id": "ip_address"},
                                {"name": "Page", "id": "path"},
                                {"name": "Details", "id": "details"},
                            ],
                            data=state["recent_visit_rows"],
                            hidden_columns=["ip_address"],
                            page_size=10,
                            sort_action="native",
                            style_table={"overflowX": "auto"},
                            style_header={
                                "fontWeight": "700",
                                "backgroundColor": "transparent",
                                "border": "1px solid rgba(128, 128, 128, 0.25)",
                            },
                            style_cell={
                                "textAlign": "left",
                                "fontFamily": "inherit",
                                "fontSize": "0.9rem",
                                "padding": "8px 12px",
                                "backgroundColor": "transparent",
                                "color": "inherit",
                                "border": "1px solid rgba(128, 128, 128, 0.18)",
                                "overflow": "hidden",
                                "textOverflow": "ellipsis",
                                "maxWidth": "320px",
                            },
                            style_cell_conditional=[
                                {"if": {"column_id": "details"}, "cursor": "pointer", "textDecoration": "underline"},
                            ],
                        ),
                        dbc.Modal(id=self.ids.recent_visit_details, is_open=False, centered=True),
                    ]
                ),
            ],
            fluid=True,
            className="admin-dashboard",
        )

    @staticmethod
    def _stat_cards(*, metrics: list[tuple[str, str, str]], state: dict[str, Any]) -> html.Div:
        """Render the supplied metric labels and values in a responsive row."""
        return html.Div(
            [html.Div([label, html.Strong(state[key], id=component_id)]) for label, component_id, key in metrics],
            className="admin-stats",
        )

    def _access_denied_layout(self) -> dbc.Container:
        return dbc.Container(
            dbc.Card(
                dbc.CardBody(
                    [
                        html.H4(
                            "Administrator access",
                            style={"fontWeight": "700"},
                        ),
                        html.A("Administrator sign-in", href="/admin/login"),
                    ]
                ),
                style={"maxWidth": "540px", "margin": "48px auto"},
            ),
            fluid=True,
        )


_page = AdminPage().register_callbacks()
layout = _page.layout


dash.register_page(
    __name__,
    path="/admin",
    name="Admin",
    layout=layout,
)
