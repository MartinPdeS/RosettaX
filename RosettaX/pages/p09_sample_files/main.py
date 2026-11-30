import dash
import dash_bootstrap_components as dbc
from dash import html
from hashlib import sha256
from pathlib import PurePosixPath
from RosettaX.utils import directories, styling, ui_forms
from RosettaX.utils.upload_limits import format_upload_size
from RosettaX.workflow.validation_recordings import (
    load_sample_metadata,
    representative_recordings,
)
from urllib.parse import quote

SAMPLE_FILES_BASE_URL = (
    "https://raw.githubusercontent.com/MartinPdeS/RosettaX/master/"
    "RosettaX/assets/sample-files"
)
SAMPLE_FILES_DIRECTORY = directories.asset_directory / "sample-files"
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
                self._build_header_card(),
                self._build_tabs(),
            ],
            fluid=True,
            style={
                **self.style,
                "paddingLeft": "0px",
                "paddingRight": "0px",
            },
        )

    def _build_header_card(self) -> dbc.Card:
        return dbc.Card(
            dbc.CardBody(
                [
                    ui_forms.build_section_intro(
                        title="Sample files",
                        title_component="H2",
                        description=(
                            "Download fluorescence and scattering calibration recordings or summer school exercises. "
                            "Each download lists its file size."
                        ),
                    ),
                ],
                style=ui_forms.build_workflow_section_body_style(),
            ),
            style={
                **ui_forms.build_workflow_section_card_style(
                    color_name=styling.get_workflow_page_header_color(),
                ),
                "marginBottom": "16px",
            },
        )

    def _build_tabs(self) -> dbc.Tabs:
        return dbc.Tabs(
            [
                dbc.Tab(
                    self._build_fluorescence_downloads(),
                    label="Fluorescence - calibration",
                    tab_id="fluorescence-calibration",
                ),
                dbc.Tab(
                    self._build_validation_downloads(),
                    label="Scattering - calibration",
                    tab_id="cross-instrument-validation",
                ),
                dbc.Tab(
                    self._build_download_sections(),
                    label="Summer - school",
                    tab_id="summer-school",
                ),
            ],
            active_tab="fluorescence-calibration",
            className="mb-3",
        )

    def _build_fluorescence_downloads(self) -> html.Div:
        """Group fluorescence calibration recordings by acquisition instrument."""
        by_instrument = {}
        for filename, metadata in SAMPLE_FILE_METADATA.items():
            if filename.startswith("fluorescence/"):
                instrument = metadata["instrument"]
                by_instrument.setdefault(instrument, []).append(self._build_download_card(
                    title=metadata["title"], download=filename,
                    color_name=BRAND_COLORS.get(instrument.split()[0], "blue"),
                ))
        return html.Div([
            self._build_download_grid(cards=cards, heading=instrument)
            for instrument, cards in sorted(by_instrument.items())
        ])

    def _build_validation_downloads(self) -> html.Div:
        """Group representative scattering recordings by cytometer manufacturer."""
        cards_by_manufacturer = {}
        for filename in representative_recordings(metadata=SAMPLE_FILE_METADATA):
            recording = SAMPLE_FILE_METADATA[filename]["validation"]
            manufacturer = recording["manufacturer"]
            cards_by_manufacturer.setdefault(manufacturer, []).append(self._build_download_card(
                title=recording["title"], download=filename,
                color_name=BRAND_COLORS.get(manufacturer, "blue"),
            ))
        return html.Div([
            dbc.Alert(
                "Each cytometer model has one representative recording from the cross-device validation suite. "
                "Downloads retain the channels used for scatter and green fluorescence analysis. "
                "Acquisition settings can vary by instrument and run.",
                color="light", className="mt-3",
            ),
            *(self._build_download_grid(cards=cards, heading=manufacturer)
              for manufacturer, cards in sorted(cards_by_manufacturer.items())),
        ])

    def _build_download_sections(self) -> html.Div:
        """List the summer school recordings by instrument and bead standard."""
        sections = [dbc.Alert(
            "The Flow Cytometry Summer School is held each summer at Amsterdam UMC. "
            "These recordings support hands-on practice with bead standards and calibration.",
            color="light", className="mt-3",
        )]
        for instrument, prefix, duration, color in (
            ("Apogee", "apogee", "1_min", "green"),
            ("Northern Lights", "northern_lights", "2_min", "cyan"),
        ):
            cards = [
                self._build_download_card(
                    title=title, download=f"summer_school/{prefix}_{suffix}.fcs", color_name=color,
                )
                for title, suffix in (
                    ("Rainbow beads", "rainbow_beads"),
                    ("Mixed reference beads", "mixed_reference_beads"),
                    ("Mystery beads", "mystery_beads"),
                    ("Rosetta beads", f"rosetta_beads_{duration}"),
                )
            ]
            sections.append(self._build_download_grid(cards=cards, heading=instrument))
        return html.Div(sections)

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
