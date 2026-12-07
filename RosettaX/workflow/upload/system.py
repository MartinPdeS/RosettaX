"""Identify the cytometer for FCS calibration workflows."""

import dash
from dash import dcc, html
from RosettaX.utils.reader import FCSFile
from RosettaX.workflow.detector.catalog import match_recording_instrument
from RosettaX.workflow.peak.core.detectors import extract_instrument_name_from_metadata
from typing import Any


def build_detected_system_summary(*, ids) -> html.Div:
    """Show the instrument identified from an uploaded recording."""
    return html.Div([
        dcc.Store(id=ids.system_detection, storage_type="session"),
        dcc.Input(id=ids.system_model, type="hidden"),
        html.Div(id=ids.system_status, className="rosettax-upload-system", role="status"),
    ])


def register_detected_system_summary(*, ids) -> None:
    """Identify the recording once and publish its catalog key and display name."""

    @dash.callback(
        dash.Output(ids.system_model, "value"),
        dash.Output(ids.system_detection, "data"),
        dash.Output(ids.system_status, "children"),
        dash.Output(ids.system_status, "className"),
        dash.Input(ids.page_state_store, "data"),
        dash.State(ids.system_detection, "data"),
        dash.State(ids.system_model, "value"),
    )
    def summarize_system(page_state, saved_detection, current_model):
        """Read metadata for a new file and restore the summary on page reload."""
        file_path = (page_state or {}).get("uploaded_fcs_path")
        saved_detection = saved_detection or {}
        detection = saved_detection
        if file_path != saved_detection.get("file"):
            match = _match_uploaded_instrument(file_path=file_path) if file_path else None
            detection = {"file": file_path}
            if match:
                detection.update(
                    key=match["catalog_key"],
                    brand=match["manufacturer"],
                    model=match["model"],
                )

        system_name = ""
        status_class = "rosettax-upload-system"
        catalog_key = None
        if file_path:
            catalog_key = detection.get("key", "")
            if catalog_key:
                system_name = f"{detection['brand']} {detection['model']}"
                status_class += " is-recognized"
            else:
                system_name = "System not recognized"
                status_class += " is-unrecognized"

        return (
            dash.no_update if catalog_key == current_model else catalog_key,
            dash.no_update if detection == saved_detection else detection,
            system_name,
            status_class,
        )


def _match_uploaded_instrument(*, file_path: str) -> dict[str, Any] | None:
    """Return the catalog match for the recording's instrument and channels."""
    try:
        with FCSFile(file_path) as recording:
            metadata = recording.get_metadata()
            return match_recording_instrument(
                instrument_name=extract_instrument_name_from_metadata(metadata=metadata),
                channel_names=metadata.column_names,
            )
    except (OSError, ValueError):
        return None
