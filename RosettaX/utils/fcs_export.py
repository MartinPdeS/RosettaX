"""Serialize FCSBridge datasets for RosettaX downloads."""

from dataclasses import replace
from FCSBridge import FCSDataset, write_fcs
from pathlib import Path
from tempfile import TemporaryDirectory


def dataset_to_fcs_bytes(*, dataset: FCSDataset, version: str) -> bytes:
    """Encode a download in the source FCS revision and stored detector types."""
    # Older revisions can carry the compensation matrix under the legacy SPILL keyword.
    if version in {"FCS2.0", "FCS3.0"} and "spillover" in dataset.metadata:
        metadata = dict(dataset.metadata)
        matrix = metadata.pop("spillover")
        if metadata.get("spill", matrix) != matrix:
            raise ValueError("Conflicting SPILL and SPILLOVER metadata in the source acquisition.")
        metadata["spill"] = matrix
        dataset = replace(dataset, metadata=metadata)
    with TemporaryDirectory() as directory:
        output_path = Path(directory) / "download.fcs"
        write_fcs(path=output_path, data=dataset, version=version.removeprefix("FCS"), preserve_dtype=True)
        return output_path.read_bytes()
