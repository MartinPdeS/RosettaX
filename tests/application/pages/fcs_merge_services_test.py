"""Regression tests for pages FCS merge services."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import numpy as np
import pandas as pd
import pytest
from FCSBridge import Channel, FCSDataset, read_fcs, write_fcs
from pathlib import Path
from RosettaX.pages.p24_fcs_merge import services
from RosettaX.utils import directories
from RosettaX.utils.reader import FCSFile


@pytest.fixture(scope="module")
def sample_fcs_file_path() -> Path:
    """Write a sample FCS file for the file-operation tests."""
    for candidate_directory in (
        directories.fcs_data,
        directories.asset_directory / "sample-files" / "scatter_calibration",
    ):
        fcs_paths = sorted(candidate_directory.glob("*.fcs"))
        if fcs_paths:
            return fcs_paths[0]
    raise AssertionError("No bundled FCS sample file was found.")


def test_build_merged_fcs_bytes_concatenates_events_in_input_order(
    sample_fcs_file_path: Path,
    tmp_path: Path,
) -> None:
    """Check build merged FCS bytes concatenates events in input order."""
    with FCSFile(sample_fcs_file_path, writable=False) as source_file:
        columns = source_file.get_column_names()
        first_dataframe = source_file.dataframe_copy(columns=columns, dtype=None)
        expected_dataframe = pd.concat(
            [first_dataframe, first_dataframe], ignore_index=True
        )
        expected_version = source_file.get_metadata().fcs_version

    payload = services.build_merged_fcs_bytes(
        file_paths=[sample_fcs_file_path, sample_fcs_file_path],
    )

    merged_path = tmp_path / "merged.fcs"
    merged_path.write_bytes(payload)
    with FCSFile(merged_path, writable=False) as merged_file:
        assert merged_file.get_column_names() == columns
        assert merged_file.get_metadata().fcs_version == expected_version
        merged_dataframe = merged_file.dataframe_copy(columns=columns, dtype=None)
    assert merged_dataframe.equals(expected_dataframe)


def test_merge_aligns_reversed_detectors_and_preserves_uint64(tmp_path):
    """Distinct high counts expose both column swaps and float64 rounding."""
    first_path, second_path = tmp_path / "first.fcs", tmp_path / "second.fcs"
    high = 2**63 + 5
    write_fcs(
        path=first_path,
        channels=["A", "B"],
        data=np.array([[high, 7]], dtype=np.uint64),
        preserve_dtype=True,
    )
    write_fcs(
        path=second_path,
        channels=["B", "A"],
        data=np.array([[13, high + 2]], dtype=np.uint64),
        preserve_dtype=True,
    )
    output = tmp_path / "merged.fcs"
    output.write_bytes(
        services.build_merged_fcs_bytes(file_paths=[first_path, second_path])
    )
    merged = read_fcs(path=output)
    assert [channel.name for channel in merged.channels] == ["A", "B"]
    assert merged.events.dtype == np.uint64
    np.testing.assert_array_equal(
        merged.events, np.array([[high, 7], [high + 2, 13]], dtype=np.uint64)
    )


def test_validate_merge_input_paths_reports_incompatible_files(tmp_path):
    """The same detector assigned to different markers must block merging."""
    paths = [tmp_path / "first.fcs", tmp_path / "second.fcs"]
    for path, marker in zip(paths, ["FITC", "GFP"], strict=True):
        write_fcs(
            path=path,
            data=FCSDataset(events=[[1]], channels=[Channel(name="A", marker=marker)]),
        )
    with pytest.raises(ValueError, match="second.fcs: A marker.*FITC.*GFP"):
        services.validate_merge_input_paths(paths)


def test_build_merged_export_filename_uses_first_file_stem() -> None:
    """Check build merged export filename uses first file stem."""
    assert (
        services.build_merged_export_filename("acquisition.fcs")
        == "acquisition_merged.fcs"
    )
