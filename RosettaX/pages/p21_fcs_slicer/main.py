import dash
import dash_bootstrap_components as dbc
from . import services
from .ids import Ids
from dash import dcc, html
from RosettaX.utils import styling, ui_forms
from RosettaX.workflow.file_selection import UploadedFile, UploadedFileBatch
from typing import Any


class FCSSlicerPage:
    """Slice the same detector-channel subset from multiple compatible FCS files."""

    def __init__(self) -> None:
        self.ids = Ids()

    def layout(self) -> dbc.Container:
        """Build the upload and download controls in one card."""
        return dbc.Container(
            [
                dcc.Store(id=self.ids.file_store, data=None, storage_type="session"),
                dcc.Download(id=self.ids.download),
                ui_forms.build_fcs_tool_card(
                    title="Slicing",
                    children=[
                        html.P(
                            "Upload FCS files with matching channels, FCS versions, and detector voltages. "
                            "Choose the channels to keep. Sliced files preserve event values and detector order. "
                            "Unsupported vendor metadata is omitted.",
                            className="mb-0",
                        ),
                        ui_forms.build_upload_panel(
                            upload_id=self.ids.upload,
                            prompt_text="Select one or more FCS files",
                            accepted_file_extensions=".fcs",
                            multiple=True,
                            status_id=self.ids.upload_feedback,
                            initial_text="No files loaded.",
                        ),
                        dcc.Dropdown(
                            id=self.ids.channels,
                            options=[],
                            value=[],
                            multi=True,
                            placeholder="Upload a compatible FCS batch first",
                        ),
                        dbc.Checkbox(id=self.ids.drop_spillover, label="Omit spillover metadata from all sliced files", value=False),
                        html.Div(
                            "No channels available.",
                            id=self.ids.selection_feedback,
                            style={"opacity": 0.76},
                        ),
                        dbc.Button(
                            "Download sliced FCS files",
                            id=self.ids.export_button,
                            color="primary",
                            disabled=True,
                            className="align-self-start",
                        ),
                        html.Div(
                            id=self.ids.export_feedback,
                            style={"opacity": 0.76},
                        ),
                    ],
                ),
            ],
            fluid=True,
            style={
                **styling.PAGE,
                "paddingLeft": "0px",
                "paddingRight": "0px",
                "paddingBottom": "48px",
            },
        )

    def register_callbacks(self) -> "FCSSlicerPage":
        @dash.callback(
            dash.Output(self.ids.file_store, "data"),
            dash.Output(self.ids.channels, "options"),
            dash.Output(self.ids.channels, "value"),
            dash.Output(self.ids.upload_feedback, "children"),
            dash.Output(self.ids.upload_feedback, "color"),
            dash.Input(self.ids.upload, "contents"),
            dash.State(self.ids.upload, "filename"),
            prevent_initial_call=True,
        )
        def load_fcs_batch(contents: Any, filenames: Any):
            try:
                saved_paths, safe_filenames = services.save_uploaded_batch(
                    contents=contents,
                    filenames=filenames,
                )
                report = services.inspect_compatible_fcs_batch(saved_paths)
                message, color = services.build_upload_feedback(
                    filenames=safe_filenames,
                    consistency_report=report,
                )
                if not report.get("are_all_files_consistent", False):
                    return None, [], [], message, color

                channels = [str(name) for name in report["reference_column_names"]]
                options = [{"label": channel, "value": channel} for channel in channels]
                store_data = UploadedFileBatch(
                    files=tuple(
                        UploadedFile(path=str(path), filename=filename)
                        for path, filename in zip(
                            saved_paths, safe_filenames, strict=True
                        )
                    ),
                    reference_column_names=tuple(channels),
                ).to_dict()
                return store_data, options, channels, message, color
            except Exception as exception:
                return (
                    None,
                    [],
                    [],
                    f"Could not load FCS files: {type(exception).__name__}: {exception}",
                    "danger",
                )

        @dash.callback(
            dash.Output(self.ids.export_button, "disabled"),
            dash.Output(self.ids.selection_feedback, "children"),
            dash.Input(self.ids.file_store, "data"),
            dash.Input(self.ids.channels, "value"),
        )
        def update_export_state(file_store: Any, selected_channels: Any):
            if not isinstance(file_store, dict):
                return True, "No channels available."

            batch = UploadedFileBatch.from_dict(file_store)
            available_channels = list(batch.reference_column_names)
            try:
                selected = services.validate_selected_channels(
                    selected_channels=selected_channels,
                    available_channels=available_channels,
                )
            except ValueError as exception:
                return True, str(exception)

            return (
                False,
                f"{len(selected)} of {len(available_channels)} channels selected.",
            )

        @dash.callback(
            dash.Output(self.ids.download, "data"),
            dash.Output(self.ids.export_feedback, "children"),
            dash.Input(self.ids.export_button, "n_clicks"),
            dash.State(self.ids.file_store, "data"),
            dash.State(self.ids.channels, "value"),
            dash.State(self.ids.drop_spillover, "value"),
            prevent_initial_call=True,
        )
        def export_sliced_batch(n_clicks: Any, file_store: Any, selected_channels: Any, drop_spillover: bool):
            if not n_clicks or not isinstance(file_store, dict):
                return dash.no_update, dash.no_update

            try:
                batch = UploadedFileBatch.from_dict(file_store)
                payload = services.build_sliced_fcs_zip(
                    file_paths=[file.path for file in batch.files],
                    filenames=[file.filename for file in batch.files],
                    selected_channels=selected_channels,
                    available_channels=list(batch.reference_column_names),
                    drop_spillover=drop_spillover,
                )
                file_count = len(batch.files)
                return (
                    dcc.send_bytes(payload, "rosettax_sliced_fcs_files.zip"),
                    f"Prepared {file_count} sliced FCS file{'s' if file_count != 1 else ''}.",
                )
            except Exception as exception:
                message = str(exception).replace(
                    "pass drop_spillover=True to discard",
                    "keep those detectors or select “Omit spillover metadata from all sliced files”",
                )
                return dash.no_update, f"Export failed: {message}"

        return self


_page = FCSSlicerPage().register_callbacks()
layout = _page.layout

dash.register_page(
    __name__,
    path="/fcs-slicer",
    name="Slicing",
    order=8,
    layout=layout,
)
