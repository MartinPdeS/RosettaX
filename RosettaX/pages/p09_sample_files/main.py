import dash
import dash_bootstrap_components as dbc
from dash import html
from hashlib import sha256
from pathlib import PurePosixPath
from RosettaX.utils import styling, ui_forms
from RosettaX.utils.upload_limits import format_upload_size
from RosettaX.workflow.validation_recordings import (
    load_sample_metadata,
    SAMPLE_CATEGORIES,
    SAMPLE_DIRECTORY,
    SAMPLE_FILES_BASE_URL,
    sample_groups,
)
from urllib.parse import quote

SAMPLE_FILES_DIRECTORY = SAMPLE_DIRECTORY
SAMPLE_FILE_METADATA = load_sample_metadata()
BRAND_COLORS = {"Apogee": "green", "Beckman Coulter": "purple", "Cytek": "cyan", "Miltenyi Biotec": "pink"}


class SampleFilesPage:
    """
    Download page for RosettaX sample files.
    """

    def __init__(self) -> None:
        self.style = styling.PAGE

    def layout(self) -> dbc.Container:
        return dbc.Container(
            [
                html.H1("Sample files", className="rosettax-page-banner"),
                html.P("Download fluorescence and scattering calibration recordings or summer school exercises. Each download lists its file size."),
                self._build_tabs(),
            ],
            fluid=True,
            style={
                **self.style,
                "paddingLeft": "0px",
                "paddingRight": "0px",
            },
        )

    def _build_tabs(self) -> dbc.Tabs:
        """Build the compact view with one scatter recording per model."""
        tabs = []
        for category, groups in sample_groups(metadata=SAMPLE_FILE_METADATA, representative_only=True).items():
            sections = []
            if category == "scatter_calibration":
                sections.append(html.P("One recording per model. Acquisition settings vary by instrument and run.", className="mt-3 text-body-secondary"))
            for heading, paths in groups.items():
                cards = []
                for path in paths:
                    sample = SAMPLE_FILE_METADATA[path]
                    cards.append(self._build_download_card(
                        title=sample.get("validation", sample)["title"],
                        download=path,
                        color_name=BRAND_COLORS.get(heading, BRAND_COLORS.get(heading.split()[0], "blue")),
                    ))
                sections.append(self._build_download_grid(cards=cards, heading=heading))
            tabs.append(dbc.Tab(html.Div(sections), label=SAMPLE_CATEGORIES[category], tab_id=category.replace("_", "-")))
        return dbc.Tabs(tabs, active_tab="fluorescence-calibration", className="mb-3")

    def _build_download_grid(self, *, cards: list, heading: str | None = None) -> html.Div:
        """Arrange recording cards in a responsive grid under an optional instrument heading."""
        return html.Div([
            html.H3(heading, className="sample-download-heading") if heading else None,
            html.Div(cards, className="sample-download-grid"),
        ], className="sample-download-section")

    def _build_download_card(
        self, *, title: str, download: str, color_name: str,
    ) -> dbc.Card:
        """Render one recording with its size, detector tooltip, and download link."""
        metadata = SAMPLE_FILE_METADATA[download]
        detector_button_id = "sample-detectors-" + sha256(download.encode()).hexdigest()
        asset_path = f"sample-files/{download}"
        href = (
            dash.get_asset_url(asset_path)
            if (SAMPLE_FILES_DIRECTORY / download).is_file()
            else f"{SAMPLE_FILES_BASE_URL}/{quote(download)}"
        )
        return dbc.Card(
            dbc.CardBody([
                html.Div([
                    html.Div(title, className="sample-download-title"),
                    html.Div([
                        html.Span(format_upload_size(metadata["size_bytes"])),
                        html.Button("Detectors", id=detector_button_id, type="button", className="sample-detector-trigger"),
                        dbc.Tooltip(
                            html.Ul([html.Li(name) for name in metadata["detectors"]], className="sample-detector-list"),
                            target=detector_button_id, placement="auto", trigger="hover focus",
                            autohide=False, class_name="sample-detector-tooltip",
                        ),
                    ], className="sample-download-meta small text-body-secondary"),
                ], className="sample-download-details"),
                html.A(
                    "Download", href=href, download=PurePosixPath(download).name,
                    className="btn btn-outline-primary btn-sm", **{"aria-label": f"Download {PurePosixPath(download).name}"},
                ),
            ], className="sample-download-body"),
            style=ui_forms.build_workflow_subpanel_card_style(
                color_name=color_name, style_overrides={"background": styling.build_rgba(color_name, 0.12)},
            ),
        )


_page = SampleFilesPage()
layout = _page.layout


dash.register_page(
    __name__,
    path="/sample-files",
    name="Sample files",
    order=8,
    layout=layout,
)
