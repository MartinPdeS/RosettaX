
import numpy as np
from collections.abc import Iterable
from FCSBridge import FCSDataset, FCSFile, inspect_fcs, inspect_fcs_merge
from pathlib import Path
from RosettaX.utils.fcs_export import dataset_to_fcs_bytes
from RosettaX.workflow.upload import services as upload_services
from typing import Any

DEFAULT_UPLOAD_DIRECTORY = Path.home() / ".rosettax" / "uploads" / "fcs-merge"


def save_uploaded_batch(
    *,
    contents: Any,
    filenames: Any,
    upload_directory: Path = DEFAULT_UPLOAD_DIRECTORY,
) -> tuple[list[Path], list[str]]:
    """Save one FCS merge batch in the merge workflow upload directory."""
    return upload_services.save_uploaded_batch(
        contents=contents,
        filenames=filenames,
        upload_directory=upload_directory,
    )


def validate_merge_input_paths(
    file_paths: Iterable[str | Path],
) -> tuple[list[Path], dict[str, Any]]:
    """Validate that a multi-file FCS batch can be merged safely."""
    normalized_paths = [Path(file_path) for file_path in file_paths if str(file_path).strip()]
    if len(normalized_paths) < 2:
        raise ValueError("Select at least two FCS files to merge.")

    report = inspect_fcs_merge(paths=normalized_paths)
    if not report.compatible:
        details = [f"{entry.path.name}: {conflict}" for entry in report.files for conflict in entry.conflicts]
        raise ValueError("Incompatible acquisitions. " + "; ".join(details))

    summaries = [inspect_fcs(path=path) for path in normalized_paths]
    reference = summaries[0]
    for path, summary in zip(normalized_paths, summaries, strict=True):
        if summary.version != reference.version:
            raise ValueError(f"{path.name}: expected {reference.version}, found {summary.version}.")
    return normalized_paths, {
        "are_all_files_consistent": True,
        "reference_column_names": [channel.name for channel in reference.channels],
        "reference_fcs_version": reference.version,
        "event_count": sum(summary.event_count for summary in summaries),
    }


def build_merged_fcs_bytes(
    *,
    file_paths: Iterable[str | Path],
) -> bytes:
    """Append raw events in upload order, aligning columns to the first acquisition."""
    paths, report = validate_merge_input_paths(file_paths)
    columns = report["reference_column_names"]
    events = None
    offset = 0
    for index, path in enumerate(paths):
        with FCSFile(path=path) as acquisition:
            if index == 0:
                reference = acquisition.summary
            for block in acquisition.iter_events(channels=columns):
                if events is None:
                    events = np.empty((report["event_count"], len(columns)), dtype=block.dtype)
                stop = offset + len(block)
                events[offset:stop] = block
                offset = stop
    if events is None:
        raise ValueError("The selected files contain no events.")
    if offset != len(events):
        raise ValueError("The event count changed during export.")
    # Per-run acquisition times, counters and volume describe only one input.
    per_run = {"date", "btim", "etim", "begindatetime", "enddatetime", "abrt", "lost", "vol", "fil"}
    metadata = {key: value for key, value in reference.metadata.items() if key not in per_run}
    dataset = FCSDataset(events=events, channels=reference.channels, metadata=metadata)
    return dataset_to_fcs_bytes(dataset=dataset, version=reference.version)


def build_merged_export_filename(first_filename: str) -> str:
    """Build the merged download filename from the first uploaded file name."""
    stem = Path(str(first_filename)).stem
    return f"{stem or 'rosettax'}_merged.fcs"
