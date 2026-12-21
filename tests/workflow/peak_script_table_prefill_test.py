"""Regression tests for workflow peak script table prefill."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import logging
from RosettaX.workflow.peak.adapters.fluorescence import FluorescencePeakWorkflowAdapter
from RosettaX.workflow.peak.adapters.scattering import ScatteringPeakWorkflowAdapter

logger = logging.getLogger(__name__)


class Test_FluorescencePeakScriptTablePrefill:
    """Regression checks for fluorescence peak script table prefill."""

    def test_apply_peak_process_result_to_table_merges_script_prefill_rows(self):
        """Check apply peak process result to table merges script prefill rows."""
        adapter = FluorescencePeakWorkflowAdapter()

        table_result = adapter.apply_peak_process_result_to_table(
            table_data=[
                {"col1": "old-standard-1", "col2": "old-measured-1"},
                {"col1": "old-standard-2", "col2": "old-measured-2"},
                {"col1": "keep-standard-3", "col2": "keep-measured-3"},
            ],
            result={
                "table_prefill_rows": [
                    {
                        "measured_intensity": 12.3,
                        "calibrated_intensity": "1200 MESF",
                    },
                    {
                        "measured_intensity": 45.6,
                        "calibrated_intensity": "4500 MESF",
                    },
                ],
            },
            context={},
            logger=logger,
        )

        assert table_result == [
            {"col1": "1200 MESF", "col2": 12.3},
            {"col1": "4500 MESF", "col2": 45.6},
            {"col1": "keep-standard-3", "col2": "keep-measured-3"},
        ]


class Test_ScatteringPeakScriptTablePrefill:
    """Regression checks for scattering peak script table prefill."""

    def test_measured_peak_positions_are_rounded_to_one_decimal_place(self):
        """Check measured peak positions are rounded to one decimal place."""
        adapter = ScatteringPeakWorkflowAdapter()

        table_result = adapter.apply_peak_process_result_to_table(
            table_data=[{"particle_diameter_nm": "100", "measured_peak_position": ""}],
            result={"new_peak_positions": [111.26]},
            context={"mie_model": "Solid Sphere"},
            logger=logger,
        )

        assert table_result[0]["measured_peak_position"] == 111.3

    def test_scripts_can_fill_particle_refractive_index_semantically(self):
        """Check scripts can fill particle refractive index semantically."""
        adapter = ScatteringPeakWorkflowAdapter()

        table_result = adapter.apply_peak_process_result_to_table(
            table_data=[{"particle_diameter_nm": "100", "measured_peak_position": ""}],
            result={
                "table_prefill_rows": [
                    {
                        "measured_peak_position": 111.0,
                        "particle_diameter_nm": 100.0,
                        "particle_refractive_index": 1.59796,
                    }
                ]
            },
            context={"mie_model": "Solid Sphere"},
            logger=logger,
        )

        assert table_result[0]["particle_refractive_index"] == 1.59796

    def test_all_scattering_scripts_backfill_refractive_index_from_runtime_config(self):
        """Check all scattering scripts backfill refractive index from runtime config."""
        adapter = ScatteringPeakWorkflowAdapter()

        table_result = adapter.apply_peak_process_result_to_table(
            table_data=[{"particle_diameter_nm": "100", "measured_peak_position": ""}],
            result={"new_peak_positions": [111.0]},
            context={
                "mie_model": "Solid Sphere",
                "runtime_config_data": {
                    "particle_model": {"particle_refractive_index": 1.59},
                    "optics": {
                        "wavelength_nm": 488.0,
                        "medium_refractive_index": 1.333,
                    },
                },
            },
            logger=logger,
        )

        assert table_result[0]["particle_refractive_index"] == "1.59"
        assert table_result[0]["medium_refractive_index"] == "1.333"

    def test_scripts_show_sellmeier_material_name_with_medium_index(self):
        """Check scripts show sellmeier material name with medium index."""
        adapter = ScatteringPeakWorkflowAdapter()

        table_result = adapter.apply_peak_process_result_to_table(
            table_data=[{"particle_diameter_nm": "100", "measured_peak_position": ""}],
            result={"new_peak_positions": [111.0]},
            context={
                "mie_model": "Solid Sphere",
                "runtime_config_data": {
                    "particle_model": {"particle_refractive_index": 1.59},
                    "optics": {
                        "wavelength_nm": 488.0,
                        "medium_refractive_index_source": "water",
                        "medium_refractive_index": 1.333,
                    },
                },
            },
            logger=logger,
        )

        assert table_result[0]["medium_refractive_index"] == "Water(1.33698)"

    def test_rosetta_script_forces_polystyrene_in_water(self):
        """Use Rosetta materials for sized rows and keep unsized rows out of the table."""
        adapter = ScatteringPeakWorkflowAdapter()

        table_result = adapter.apply_peak_process_result_to_table(
            table_data=[{"particle_diameter_nm": "100", "measured_peak_position": ""}],
            result={
                "table_prefill_rows": [
                    {"measured_peak_position": 111.0, "particle_diameter_nm": 100.0},
                    {"measured_peak_position": 222.0, "particle_diameter_nm": ""},
                ],
            },
            context={
                "mie_model": "Solid Sphere",
                "process_name": "Rosetta Script",
                "runtime_config_data": {
                    "particle_model": {"particle_refractive_index": 1.45},
                    "optics": {"wavelength_nm": 488.0, "medium_refractive_index": 1.4},
                },
            },
            logger=logger,
        )

        measured_row, = [row for row in table_result if row["measured_peak_position"] != ""]
        assert float(measured_row["measured_peak_position"]) == 111.0
        assert measured_row["particle_diameter_nm_sd"] == 1.5
        assert measured_row["particle_refractive_index_sd"] == .003
        assert measured_row["bead_uncertainty_preset"] == "Rosetta Mix"
        assert all("particle_diameter_nm_sd" not in row for row in table_result if not row["particle_diameter_nm"])
        assert measured_row["particle_refractive_index"] == "Polystyrene(1.59796)"
        assert measured_row["medium_refractive_index"] == "Water(1.33698)"

    def test_apply_peak_process_result_to_table_merges_script_prefill_rows_for_solid_sphere(self):
        """Check apply peak process result to table merges script prefill rows for solid sphere."""
        adapter = ScatteringPeakWorkflowAdapter()

        table_result = adapter.apply_peak_process_result_to_table(
            table_data=[
                {
                    "particle_diameter_nm": "100",
                    "measured_peak_position": "10",
                    "expected_coupling": "1.5",
                    "expected_cross_section_nm2": "20",
                },
                {
                    "particle_diameter_nm": "200",
                    "measured_peak_position": "20",
                    "expected_coupling": "2.5",
                    "expected_cross_section_nm2": "30",
                },
                {
                    "particle_diameter_nm": "300",
                    "measured_peak_position": "",
                    "expected_coupling": "3.5",
                    "expected_cross_section_nm2": "40",
                },
            ],
            result={
                "table_prefill_rows": [
                    {
                        "measured_peak_position": 111.0,
                        "particle_diameter_nm": 555.0,
                    },
                    {
                        "measured_peak_position": 222.0,
                        "particle_diameter_nm": 777.0,
                    },
                ],
            },
            context={
                "mie_model": "Solid Sphere",
            },
            logger=logger,
        )

        assert table_result == [
            {
                "particle_diameter_nm": 555.0,
                "measured_peak_position": 111.0,
                "expected_coupling": "",
                "expected_cross_section_nm2": "",
            },
            {
                "particle_diameter_nm": 777.0,
                "measured_peak_position": 222.0,
                "expected_coupling": "",
                "expected_cross_section_nm2": "",
            },
            {
                "particle_diameter_nm": "300",
                "measured_peak_position": "",
                "expected_coupling": "3.5",
                "expected_cross_section_nm2": "40",
            },
        ]

    def test_apply_peak_process_result_to_table_merges_script_prefill_rows_for_core_shell(self):
        """Check apply peak process result to table merges script prefill rows for core shell."""
        adapter = ScatteringPeakWorkflowAdapter()

        table_result = adapter.apply_peak_process_result_to_table(
            table_data=[
                {
                    "core_diameter_nm": "90",
                    "shell_thickness_nm": "5",
                    "outer_diameter_nm": "100",
                    "measured_peak_position": "10",
                    "expected_coupling": "1.5",
                    "expected_cross_section_nm2": "20",
                },
            ],
            result={
                "table_prefill_rows": [
                    {
                        "measured_peak_position": 333.0,
                        "core_diameter_nm": 120.0,
                        "shell_thickness_nm": 15.0,
                    },
                ],
            },
            context={
                "mie_model": "Core/Shell Sphere",
            },
            logger=logger,
        )

        assert table_result == [
            {
                "core_diameter_nm": 120.0,
                "shell_thickness_nm": 15.0,
                "outer_diameter_nm": 150.0,
                "measured_peak_position": 333.0,
                "expected_coupling": "",
                "expected_cross_section_nm2": "",
            },
            {
                "core_diameter_nm": "",
                "shell_thickness_nm": "",
                "outer_diameter_nm": "",
                "measured_peak_position": "",
                "expected_coupling": "",
                "expected_cross_section_nm2": "",
            },
            {
                "core_diameter_nm": "",
                "shell_thickness_nm": "",
                "outer_diameter_nm": "",
                "measured_peak_position": "",
                "expected_coupling": "",
                "expected_cross_section_nm2": "",
            },
        ]

    def test_core_shell_scripts_fill_refractive_index_columns(self):
        """Check core shell scripts fill refractive index columns."""
        adapter = ScatteringPeakWorkflowAdapter()

        table_result = adapter.apply_peak_process_result_to_table(
            table_data=[
                {
                    "core_diameter_nm": "90",
                    "shell_thickness_nm": "5",
                    "measured_peak_position": "",
                }
            ],
            result={"new_peak_positions": [123.45]},
            context={
                "mie_model": "Core/Shell Sphere",
                "runtime_config_data": {
                    "particle_model": {
                        "core_refractive_index_source": "polystyrene",
                        "core_refractive_index": 1.59,
                        "shell_refractive_index_source": "phospholipid",
                        "shell_refractive_index": 1.46,
                    },
                    "optics": {
                        "wavelength_nm": 488.0,
                        "medium_refractive_index_source": "water",
                        "medium_refractive_index": 1.333,
                    },
                },
            },
            logger=logger,
        )

        assert table_result[0]["core_refractive_index"] == "Polystyrene(1.59796)"
        assert table_result[0]["shell_refractive_index"].startswith("Phospholipid(")
        assert table_result[0]["medium_refractive_index"] == "Water(1.33698)"
