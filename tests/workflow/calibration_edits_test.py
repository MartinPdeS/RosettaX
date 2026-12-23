"""Regression coverage for review and export of calibrated channels."""

if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import numpy as np
from FCSBridge import Channel, FCSDataset, write_fcs
from RosettaX.pages.p04_calibrate.sections.s04_apply.services import build_export_column_options_and_values
from RosettaX.utils.reader import FCSFile
from RosettaX.workflow.apply_calibration.io import build_exported_fcs_bytes
from RosettaX.workflow.peak.adapters.fluorescence import FluorescencePeakWorkflowAdapter
from RosettaX.workflow.peak.callbacks.mutation import handle_manual_graph_click


def test_insert_before_automatic_peaks():
    """Keep edited signals and assigned references when inserting a dim peak."""
    adapter = FluorescencePeakWorkflowAdapter()
    state = adapter.build_page_state(payload={"uploaded_fcs_path": "test.fcs", "peak_lines_payload": {"positions": [7, 9]}})
    result = handle_manual_graph_click(
        ids=None, adapter=adapter, triggered_graph_property="clickData",
        click_data={"points": [{"x": 2}]}, selected_data=None, process_name="Automatic 1D",
        page_state=state, detector_dropdown_ids=[{"process": "Automatic 1D", "channel": "primary"}],
        detector_dropdown_values=["APC"], process_setting_ids=[], process_setting_values=[],
        data_filter_value=None, axis_scale_toggle_values=None,
        table_data=[{"col2": 8, "col1": 80}, {"col2": 9, "col1": 90}],
        mie_model=None, runtime_config_data={"fluorescence_calibration": {"peak_table_sort_order": "ascending"}},
        status_component_ids=[],
    )
    assert [row["col2"] for row in result.table_data] == [2, 8, 9]
    assert [row["col1"] for row in result.table_data[1:]] == [80, 90]


def test_export_defaults_and_filename(tmp_path):
    """Round-trip mixed-case time values and the actual FCS download filename."""
    source = tmp_path / "input.fcs"
    write_fcs(path=source, data=FCSDataset(
        events=np.array([[1, 10], [2, 20]], dtype=np.float32),
        channels=[Channel(name="APC"), Channel(name="Time")], metadata={},
    ))
    _, columns = build_export_column_options_and_values(uploaded_fcs_path=str(source), current_export_columns=["APC"])
    assert columns == ["APC", "Time"]
    for filename in [None, "input_RosettaX_2.fcs"]:
        output = tmp_path / (filename or "input_RosettaX.fcs")
        output.write_bytes(build_exported_fcs_bytes(
            uploaded_fcs_path=str(source), input_export_columns=columns,
            dataframe_transformer=lambda frame: frame, export_filename=filename,
        ))
        with FCSFile(str(output), writable=False) as recording:
            assert recording.text["Keywords"]["$FIL"] == output.name
            assert recording.dataframe_copy(columns=["Time"])["Time"].tolist() == [10, 20]
