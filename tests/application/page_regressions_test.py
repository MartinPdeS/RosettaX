"""Regression tests for application page regressions."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))

import dash
import dash_bootstrap_components as dbc
import importlib
import logging
import numpy as np
import pytest
from RosettaX.application import layout as application_layout
from RosettaX.pages.p00_sidebar.main import Sidebar
from RosettaX.pages.p02_fluorescence.ids import Ids as FluorescenceIds
from RosettaX.pages.p02_fluorescence.sections.s04_calibration.main import Calibration
from RosettaX.pages.p03_scattering.ids import Ids as ScatteringIds
from RosettaX.pages.p03_scattering.sections.s03_model.main import (
    Model as ScatteringModel,
)
from RosettaX.pages.p03_scattering.sections.s04_table.main import ReferenceTable
from RosettaX.pages.p03_scattering.sections.s05_calibration import (
    services as scattering_services,
)
from RosettaX.pages.p03_scattering.sections.s05_calibration.main import (
    Calibration as ScatteringCalibration,
)
from RosettaX.pages.p04_calibrate.sections.s04_apply import services as apply_services
from RosettaX.utils.reader import FCSFile
from RosettaX.utils.upload_limits import format_upload_size, get_max_upload_bytes
from RosettaX.workflow.parameters.refractive_index import (
    calculate_sellmeier_refractive_index,
)
from types import SimpleNamespace


def _collect_component_ids(component) -> set[str]:
    """Collect component identifiers from the test layout."""
    component_id = getattr(component, "id", None)
    collected_ids = {component_id} if isinstance(component_id, str) else set()
    children = getattr(component, "children", None)

    if children is None:
        return collected_ids

    if isinstance(children, (list, tuple)):
        for child in children:
            collected_ids.update(_collect_component_ids(child))
        return collected_ids

    collected_ids.update(_collect_component_ids(children))
    return collected_ids


def _collect_component_hrefs(component) -> set[str]:
    """Collect navigation targets from the test layout."""
    href = getattr(component, "href", None)
    collected_hrefs = {href} if isinstance(href, str) else set()
    children = getattr(component, "children", None)

    if children is None:
        return collected_hrefs

    if isinstance(children, (list, tuple)):
        for child in children:
            collected_hrefs.update(_collect_component_hrefs(child))
        return collected_hrefs

    collected_hrefs.update(_collect_component_hrefs(children))
    return collected_hrefs


def _find_component_by_id(component, target_id: str):
    """Find a component by its identifier in the test layout."""
    component_id = getattr(component, "id", None)

    if component_id == target_id:
        return component

    children = getattr(component, "children", None)

    if children is None:
        return None

    if isinstance(children, (list, tuple)):
        for child in children:
            found_component = _find_component_by_id(child, target_id)

            if found_component is not None:
                return found_component

        return None

    return _find_component_by_id(children, target_id)


def _collect_text(component) -> list[str]:
    """Collect text recursively from the test component tree."""
    if component is None:
        return []

    if isinstance(component, str):
        return [component]

    children = getattr(component, "children", None)

    if children is None:
        return []

    if isinstance(children, (list, tuple)):
        collected: list[str] = []
        for child in children:
            collected.extend(_collect_text(child))
        return collected

    return _collect_text(children)


class Test_FluorescenceCalibrationLayout:
    """Regression checks for fluorescence calibration layout."""

    def test_layout_includes_calibration_graph_component(self) -> None:
        """Check layout includes calibration graph component."""
        section = Calibration(
            page=SimpleNamespace(ids=FluorescenceIds()),
            section_number=4,
        )

        layout = section.get_layout()

        assert section.ids.graph_calibration in _collect_component_ids(layout)


class Test_ScatteringCalibrationPreviewGraph:
    """Regression checks for scattering calibration preview graph."""

    def test_preview_store_is_built_from_computed_solid_sphere_rows(
        self,
        monkeypatch,
    ) -> None:
        """Check preview store is built from computed solid sphere rows."""
        monkeypatch.setattr(
            scattering_services,
            "build_solid_sphere_dense_simulated_coupling_curve",
            lambda **_: (
                np.asarray([90.0, 210.0], dtype=float),
                np.asarray([0.9, 2.1], dtype=float),
            ),
        )

        figure_store = (
            scattering_services.build_calibration_standard_mie_relation_figure_store(
                mie_model="Solid Sphere",
                current_table_rows=[
                    {
                        "particle_diameter_nm": "100",
                        "expected_coupling": "1.0",
                    },
                    {
                        "particle_diameter_nm": "200",
                        "expected_coupling": "2.0",
                    },
                ],
                medium_refractive_index=1.33,
                particle_refractive_index=1.59,
                core_refractive_index=None,
                shell_refractive_index=None,
                wavelength_nm=488.0,
                detector_numerical_aperture=0.4,
                detector_cache_numerical_aperture=0.0,
                blocker_bar_numerical_aperture=0.0,
                detector_sampling=600,
                detector_phi_angle_degree=0.0,
                detector_gamma_angle_degree=0.0,
                simulated_curve_point_count=200,
                logger=logging.getLogger(__name__),
            )
        )

        assert not figure_store["layout"].get("title", {}).get("text")
        assert [trace["name"] for trace in figure_store["data"]] == [
            "Mie relation (200 points)",
            "Calibration standards",
        ]


class Test_ScatteringModelLayout:
    """Regression checks for scattering model layout."""

    def test_layout_includes_detector_brand_model_and_type_controls(self) -> None:
        """Check layout includes detector brand model and type controls."""
        section = ScatteringModel(
            page=SimpleNamespace(ids=ScatteringIds()),
            section_number=3,
        )

        layout = section.get_layout()
        component_ids = _collect_component_ids(layout)

        assert section.ids.detector_configuration_brand in component_ids
        assert section.ids.detector_configuration_model in component_ids
        assert section.ids.detector_configuration_type in component_ids
        assert section.ids.detector_configuration_preset in component_ids
        assert "Detector preset" not in _collect_text(layout)
        assert {"Brand", "Model", "Detector", "Auto-detect"}.issubset(_collect_text(layout))

        custom_values_container = _find_component_by_id(
            layout,
            section.ids.detector_configuration_custom_values_container,
        )

        assert custom_values_container is not None
        assert section.ids.wavelength_nm in _collect_component_ids(
            custom_values_container
        )
        assert section.ids.detector_angular_weighting_json in _collect_component_ids(
            custom_values_container
        )

        wavelength_input = _find_component_by_id(
            custom_values_container,
            section.ids.wavelength_nm,
        )
        detector_sampling_input = _find_component_by_id(
            custom_values_container,
            section.ids.detector_sampling,
        )

        assert wavelength_input is not None
        assert wavelength_input.type == "text"
        assert wavelength_input.inputMode == "numeric"
        assert detector_sampling_input is not None
        assert detector_sampling_input.type == "text"
        assert detector_sampling_input.inputMode == "numeric"
        for component_id in (
            section.ids.detector_numerical_aperture,
            section.ids.detector_cache_numerical_aperture,
            section.ids.blocker_bar_numerical_aperture,
            section.ids.detector_phi_angle_degree,
            section.ids.detector_gamma_angle_degree,
        ):
            decimal_input = _find_component_by_id(custom_values_container, component_id)
            assert decimal_input.type == "text"
            assert decimal_input.inputMode is None


def test_compute_coupling_action_follows_the_standards_table() -> None:
    """Keep the action below the standards and isolate the plots in Results."""
    section = ReferenceTable(page=SimpleNamespace(ids=ScatteringIds()), section_number=3)
    tabs = section.get_layout().children[1].children
    setup, results = tabs.children
    tabs_props = tabs.to_plotly_json()["props"] if hasattr(tabs, "to_plotly_json") else tabs.kwargs
    setup_props = setup.to_plotly_json()["props"] if hasattr(setup, "to_plotly_json") else setup.kwargs
    results_props = results.to_plotly_json()["props"] if hasattr(results, "to_plotly_json") else results.kwargs
    assert tabs_props["active_tab"] == setup_props["tab_id"] == "setup"
    assert results_props["tab_id"] == "results"
    assert not results_props.get("disabled", False)
    empty_results, results_content = results.children
    assert "Diagnostics" not in _collect_text(results)
    assert "RosettaX reference version" not in " ".join(_collect_text(results))
    assert empty_results.id == section.ids.coupling_results_empty
    assert results_content.id == section.ids.coupling_results_content
    assert results_content.hidden
    children_ids = [_collect_component_ids(child) for child in setup.children]
    table_position = next(index for index, ids in enumerate(children_ids) if section.ids.bead_table in ids)
    action_position = next(index for index, ids in enumerate(children_ids) if section.ids.compute_model_btn in ids)
    assert table_position < action_position
    assert "Compute coupling" in _collect_text(setup.children[action_position])
    assert section.ids.compute_model_status in children_ids[action_position]
    assert "Detector geometry" not in _collect_text(setup)
    assert section.model_section.ids.optical_configuration_preview not in _collect_component_ids(setup)
    assert section.ids.graph_model not in _collect_component_ids(setup)
    assert section.ids.graph_model in _collect_component_ids(results)
    assert sum(isinstance(child, dash.dcc.Graph) for child in results_content._traverse()) == 1
    for columns in (section.sphere_table_columns, section.core_shell_table_columns):
        assert columns[-1]["name"] == "Cross section [nm²]"


class Test_ScatteringCalibrationCallbackOutputs:
    """Regression checks for scattering calibration callback outputs."""

    def test_table_refractive_index_accepts_float_and_numeric_text(self) -> None:
        """Check table refractive index accepts float and numeric text."""
        assert scattering_services.resolve_table_refractive_index(
            [{"particle_refractive_index": 1.51}],
            column_name="particle_refractive_index",
            fallback_value=1.59,
            wavelength_nm=488.0,
        ) == pytest.approx(1.51)
        assert scattering_services.resolve_table_refractive_index(
            [{"medium_refractive_index": "1.345"}],
            column_name="medium_refractive_index",
            fallback_value=1.333,
            wavelength_nm=488.0,
        ) == pytest.approx(1.345)

    def test_table_refractive_index_still_accepts_material_label(self) -> None:
        """Check table refractive index still accepts material label."""
        assert scattering_services.resolve_table_refractive_index(
            [{"medium_refractive_index": "Water(1.33698)"}],
            column_name="medium_refractive_index",
            fallback_value=1.333,
            wavelength_nm=488.0,
        ) == pytest.approx(1.33698)

    def test_missing_table_update_keeps_existing_rows(self) -> None:
        """Check missing table update keeps existing rows."""
        assert ScatteringCalibration._resolve_bead_table_output(None) is dash.no_update

    def test_explicit_table_update_is_forwarded(self) -> None:
        """Check explicit table update is forwarded."""
        rows = [{"particle_diameter_nm": "100"}]

        assert ScatteringCalibration._resolve_bead_table_output(rows) == rows


class Test_ApplyCalibrationPage:
    """Regression checks for apply calibration page."""

    def test_layout_uses_model_panels_without_target_particle_model_wrapper(
        self,
        monkeypatch,
    ) -> None:
        """Check layout uses model panels without target particle model wrapper."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        apply_main = importlib.import_module("RosettaX.pages.p04_calibrate.main")
        page = apply_main.ApplyCalibrationPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)

        assert "Target particle model" not in text_nodes
        assert "Calibration preview" not in text_nodes
        assert "Model parameters" not in text_nodes
        first_card = _find_component_by_id(layout, "apply_calibration-workflow-section-1")
        second_card = _find_component_by_id(layout, "apply_calibration-workflow-section-2")
        assert "Model preset" not in _collect_text(first_card)
        assert "Model preset" in _collect_text(second_card)
        assert "Target Mie relation preview" in _collect_text(second_card)

    def test_layout_starts_with_custom_preset_and_hidden_target_model_boxes(
        self,
        monkeypatch,
    ) -> None:
        """Check layout starts with custom preset and hidden target model boxes."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        apply_main = importlib.import_module("RosettaX.pages.p04_calibrate.main")
        page = apply_main.ApplyCalibrationPage()

        layout = page.layout()

        preset_dropdown = _find_component_by_id(
            layout,
            page.ids.CalibrationPicker.target_model_preset,
        )
        details_container = _find_component_by_id(
            layout,
            page.ids.CalibrationPicker.target_model_details_container,
        )
        preview_container = _find_component_by_id(
            layout,
            page.ids.CalibrationPicker.target_mie_relation_preview_container,
        )

        assert preset_dropdown is not None
        assert preset_dropdown.value == ""
        assert preset_dropdown.options[0] == {
            "label": "Select",
            "value": "",
        }
        assert details_container is not None
        assert details_container.style["display"] == "none"
        assert preview_container is not None
        assert preview_container.style["display"] == "none"

    def test_calibration_json_upload_uses_configured_size_cap(
        self,
        monkeypatch,
    ) -> None:
        """Check calibration JSON upload uses configured size cap."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        apply_main = importlib.import_module("RosettaX.pages.p04_calibrate.main")
        page = apply_main.ApplyCalibrationPage()

        layout = page.layout()
        upload_component = _find_component_by_id(
            layout,
            page.ids.CalibrationPicker.upload,
        )

        assert upload_component is not None
        assert upload_component.max_size == min(1024**2, get_max_upload_bytes())

        component_ids = _collect_component_ids(layout)
        assert page.ids.FilePicker.preview_file in component_ids
        assert page.ids.FilePicker.preview_channel in component_ids
        assert page.ids.FilePicker.preview_axis_scale_toggle in component_ids
        assert page.ids.FilePicker.preview_graph_visibility_toggle in component_ids
        assert page.ids.FilePicker.preview_nbins_input in component_ids
        assert page.ids.FilePicker.preview_event_count_input in component_ids
        assert page.ids.FilePicker.preview_graph in component_ids

    def test_build_apply_calibration_request_requires_target_model_selection_for_scattering(
        self,
    ) -> None:
        """Check build apply calibration request requires target model selection for scattering."""
        with pytest.raises(ValueError, match="Select a target model preset first."):
            apply_services.build_apply_calibration_request(
                uploaded_fcs_path=["/tmp/input.fcs"],
                export_columns=[],
                selected_calibration_summary={
                    "requires_target_model": True,
                    "file_name": "scattering.json",
                    "calibration_payload": {
                        "calibration_type": "scattering",
                    },
                },
                target_model_preset="",
                advanced_monotonic_mode_enabled=[],
                use_monotonic_smoothing_kernel=[],
                monotonic_smoothing_sigma_points=2.0,
                target_mie_model="Solid Sphere",
                target_medium_refractive_index=1.333,
                target_particle_refractive_index=1.39,
                target_solid_sphere_diameter_min_nm=30,
                target_solid_sphere_diameter_max_nm=1000,
                target_solid_sphere_diameter_count=500,
                target_core_refractive_index=1.37,
                target_shell_refractive_index=1.46,
                target_shell_thickness_nm=5,
                target_core_shell_core_diameter_min_nm=30,
                target_core_shell_core_diameter_max_nm=1000,
                target_core_shell_core_diameter_count=500,
            )

    def test_build_apply_calibration_request_resolves_polystyrene_preset_from_calibration_wavelength(
        self,
    ) -> None:
        """Check build apply calibration request resolves polystyrene preset from calibration wavelength."""
        request = apply_services.build_apply_calibration_request(
            uploaded_fcs_path=["/tmp/input.fcs"],
            export_columns=[],
            selected_calibration_summary={
                "requires_target_model": True,
                "file_name": "scattering.json",
                "calibration_payload": {
                    "calibration_type": "scattering",
                    "metadata": {
                        "calibration_standard_parameters": {
                            "wavelength_nm": 405.0,
                            "detector_numerical_aperture": 0.2,
                        }
                    },
                },
            },
            target_model_preset="Polystyrene Beads",
            advanced_monotonic_mode_enabled=[],
            use_monotonic_smoothing_kernel=[],
            monotonic_smoothing_sigma_points=2.0,
            target_mie_model="Solid Sphere",
            target_medium_refractive_index=1.333,
            target_particle_refractive_index=1.59,
            target_solid_sphere_diameter_min_nm=30,
            target_solid_sphere_diameter_max_nm=1000,
            target_solid_sphere_diameter_count=500,
            target_core_refractive_index=1.37,
            target_shell_refractive_index=1.46,
            target_shell_thickness_nm=5,
            target_core_shell_core_diameter_min_nm=30,
            target_core_shell_core_diameter_max_nm=1000,
            target_core_shell_core_diameter_count=500,
        )

        parameters = request.calibrations[0].scattering_target_model_parameters

        assert parameters is not None
        assert (
            parameters.target_model.medium_refractive_index
            == calculate_sellmeier_refractive_index(
                "water",
                wavelength_nm=405.0,
            )
        )
        assert (
            parameters.target_model.particle_refractive_index
            == calculate_sellmeier_refractive_index(
                "polystyrene",
                wavelength_nm=405.0,
            )
        )


class Test_DocumentationPage:
    """Regression checks for documentation page."""

    def test_layout_includes_core_documentation_sections(self, monkeypatch) -> None:
        """Check layout includes core documentation sections."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        documentation_main = importlib.import_module(
            "RosettaX.pages.p07_documentation.main"
        )
        page = documentation_main.DocumentationPage()

        layout = page.layout()
        component_ids = _collect_component_ids(layout)
        text_nodes = _collect_text(layout)

        assert page._id("hero") in component_ids
        assert page._id("workflow-map") not in component_ids
        assert page._id("refractive-index") not in component_ids
        assert page._id("calibration-files") not in component_ids
        assert page._id("apply-checks") not in component_ids
        assert page._id("system-model") not in component_ids
        assert page._id("supported-cytometers") not in component_ids
        assert page._id("regression-models") not in component_ids
        assert page._id("peak-identification") not in component_ids
        assert page._id("reports") not in component_ids
        assert "How detector support works" not in text_nodes

    def test_workflow_guides_link_to_tools_and_documentation(self, monkeypatch) -> None:
        """Check that the searchable index and each guide expose a complete path."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)
        documentation = importlib.import_module("RosettaX.pages.p07_documentation.main")
        index = documentation.layout()
        assert "documentation-search" in _collect_component_ids(index)
        assert "documentation-matches" in _collect_component_ids(index)
        links = _collect_component_hrefs(index)
        assert {"/help", "/sample-files", "/tutorials"} <= links
        for slug, destination in (
            ("fluorescence", "/fluorescence"),
            ("scattering", "/scattering"),
            ("apply", "/calibrate"),
            ("fcs-tools", "/fcs-inspector"),
        ):
            assert f"/documentation/{slug}" in links
            guide = documentation.guide_layout(slug=slug)
            assert {"/documentation", destination} <= _collect_component_hrefs(guide)
            assert documentation.GUIDES[slug].title in _collect_text(guide)

    def test_layout_links_to_documentation_deep_dive_pages(self, monkeypatch) -> None:
        """Check layout links to documentation deep dive pages."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        documentation_main = importlib.import_module(
            "RosettaX.pages.p07_documentation.main"
        )
        page = documentation_main.DocumentationPage()

        layout = page.layout()
        hrefs = _collect_component_hrefs(layout)

        assert "/documentation/system-model" in hrefs
        assert "/documentation/peak-scripts" in hrefs
        assert "/documentation/supported-cytometers" in hrefs
        assert "/documentation/refractive-index" in hrefs
        assert "/documentation/calibration-payload" in hrefs
        assert "/documentation/apply-checks" in hrefs
        assert "/documentation/regression-models" in hrefs
        assert "/documentation/reports" in hrefs
        assert "/documentation/validation/fluorescence" in hrefs
        assert "/documentation/validation/scattering" in hrefs


class Test_DocumentationDeepDivePages:
    """Regression checks for documentation deep dive pages."""

    def test_peak_scripts_page_layout_contains_related_navigation(
        self, monkeypatch
    ) -> None:
        """Check peak scripts page layout contains related navigation."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        peak_docs_main = importlib.import_module(
            "RosettaX.pages.p11_docs_peak_scripts.main"
        )
        page = peak_docs_main.PeakScriptsDocumentationPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "Peak Process Scripts" in text_nodes
        assert "Rosetta script" in text_nodes
        assert "/documentation" in hrefs
        assert "/documentation/regression-models" in hrefs

    def test_system_model_page_layout_contains_instrument_assumptions(
        self, monkeypatch
    ) -> None:
        """Check system model page layout contains instrument assumptions."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        system_docs_main = importlib.import_module(
            "RosettaX.pages.p15_docs_system_model.main"
        )
        page = system_docs_main.SystemModelDocumentationPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "System Model and Optics" in text_nodes
        assert "What kind of system RosettaX assumes" in text_nodes
        assert "Scattering optical model" in text_nodes
        assert "/documentation" in hrefs
        assert "/documentation/supported-cytometers" in hrefs

    def test_sample_files_page_lists_cross_device_rosetta_acquisitions(
        self, monkeypatch
    ) -> None:
        """Cross-device Rosetta downloads list the recorded channels and file sizes."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)
        monkeypatch.setattr(dash, "get_asset_url", lambda path: f"/assets/{path}")
        sample_files_main = importlib.import_module("RosettaX.pages.p09_sample_files.main")
        page = sample_files_main.SampleFilesPage()
        tabs = page._build_tabs()
        assert [tab.kwargs["label"] for tab in tabs.children] == [
            "Fluorescence calibration", "Scatter calibration", "Summer school"
        ]
        assert tabs.kwargs["active_tab"] == tabs.children[0].kwargs["tab_id"]
        fluorescence_layout, validation_layout, summer_school_layout = (tab.children for tab in tabs.children)
        fluorescence_hrefs = _collect_component_hrefs(fluorescence_layout)
        fluorescence_directory = sample_files_main.SAMPLE_FILES_DIRECTORY / "fluorescence_calibration"
        expected_hrefs = {f"/assets/sample-files/fluorescence_calibration/{path.name}" for path in fluorescence_directory.glob("*.fcs")}
        assert len(expected_hrefs) == 20
        assert set(fluorescence_hrefs) == expected_hrefs
        fluorescence_text = _collect_text(fluorescence_layout)
        for href in expected_hrefs:
            filename = href.removeprefix("/assets/sample-files/")
            metadata = sample_files_main.SAMPLE_FILE_METADATA[filename]
            assert metadata["instrument"] in fluorescence_text
            assert metadata["title"] in fluorescence_text
            assert format_upload_size(metadata["size_bytes"]) in fluorescence_text
        text_nodes = _collect_text(validation_layout)
        hrefs = _collect_component_hrefs(validation_layout)
        metadata_by_path = sample_files_main.SAMPLE_FILE_METADATA
        reviewed_models = {
            (record["manufacturer"], record["model"])
            for sample in metadata_by_path.values() if (record := sample.get("validation"))
        }
        filenames = [href.removeprefix("/assets/sample-files/") for href in hrefs]
        shown = [metadata_by_path[name]["validation"] for name in filenames]
        assert len(filenames) == len(reviewed_models)
        assert {(record["manufacturer"], record["model"]) for record in shown} == reviewed_models
        assert all(record["title"] in text_nodes for record in shown)
        assert "scatter_calibration/sony_id7000_experiment_2_beads.fcs" in filenames
        assert "scatter_calibration/sony_id7000_experiment_1_beads.fcs" in metadata_by_path
        for filename in filenames:
            sample_path = sample_files_main.SAMPLE_FILES_DIRECTORY / filename
            metadata = sample_files_main.SAMPLE_FILE_METADATA[filename]
            with FCSFile(sample_path, writable=False) as sample:
                channels = sample.get_column_names()
            assert channels == metadata["detectors"]
            assert metadata["size_bytes"] == sample_path.stat().st_size
            assert format_upload_size(metadata["size_bytes"]) in text_nodes
            assert ", ".join(channels) not in text_nodes
            assert all(channel in text_nodes for channel in channels)
        assert "15 May 2015" not in text_nodes
        assert "1 minute" not in text_nodes

        assert "Rosetta beads" not in text_nodes
        assert "Rosetta beads + 3 µm beads" not in text_nodes
        assert "FSC and SSC at 350 V" not in text_nodes

        summer_school_text = _collect_text(summer_school_layout)
        summer_school_hrefs = _collect_component_hrefs(summer_school_layout)
        for href in summer_school_hrefs:
            filename = href.split("/sample-files/", 1)[1]
            metadata = sample_files_main.SAMPLE_FILE_METADATA[filename]
            assert format_upload_size(metadata["size_bytes"]) in summer_school_text
            assert ", ".join(metadata["detectors"]) not in summer_school_text
        assert "/assets/sample-files/summer_school/apogee_rosetta_beads_1_min.fcs" in summer_school_hrefs
        assert "/assets/sample-files/summer_school/northern_lights_rosetta_beads_2_min.fcs" in summer_school_hrefs

    def test_validation_results_link_to_recording_plots(self, monkeypatch) -> None:
        """Every reported row links to its own event graph and any reported fit."""
        from RosettaX.pages.p07_documentation import validation

        monkeypatch.setattr(dash, "get_asset_url", lambda path: f"/assets/{path}")
        landing_links = _collect_component_hrefs(validation.validation_layout())
        for workflow in ("fluorescence", "scattering"):
            assert f"{validation.VALIDATION_PATH}/{workflow}" in landing_links
            layout = validation.validation_layout(workflow=workflow)
            assert "Overview figures" not in _collect_text(layout)
            links = _collect_component_hrefs(layout)
            expected = set()
            for row in validation.recording_rows(workflow=workflow):
                case = validation.validation_case_slug(row=row)
                href = f"{validation.VALIDATION_PATH}/{workflow}/{case}"
                assert href not in expected
                expected.add(href)
                detail = validation.validation_detail_layout(workflow=workflow, case=case)
                graphs = [child.figure for child in detail.children if getattr(child, "figure", None)]
                has_fit = row.get("Fitted R²", row.get("R²")) != "—"
                assert len(graphs) == 1 + has_fit
                assert all(graph["data"] for graph in graphs)
                assert f"{validation.VALIDATION_PATH}/{workflow}" in _collect_component_hrefs(detail)
            assert links == expected | {
                "/documentation", f"/documentation/{workflow}", "/documentation/regression-models",
            }

    def test_supported_cytometers_page_layout_contains_catalog_and_contact(
        self, monkeypatch
    ) -> None:
        """Check supported cytometers page layout contains catalog and contact."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        cytometer_docs_main = importlib.import_module(
            "RosettaX.pages.p12_docs_supported_cytometers.main"
        )
        page = cytometer_docs_main.SupportedCytometersDocumentationPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "Supported Flow Cytometers" in text_nodes
        assert cytometer_docs_main.GEOMETRY_ID not in _collect_component_ids(layout)
        assert cytometer_docs_main.PRESET_ID not in _collect_component_ids(layout)
        assert "/documentation/supported-cytometers/agilent-novocyte" in hrefs
        additional = cytometer_docs_main.build_model_detail_page(model="agilent-novocyte")
        assert "Agilent NovoCyte FSC" in _find_component_by_id(additional, cytometer_docs_main.PRESET_ID).options
        assert "FACSCanto II" not in text_nodes
        assert "/documentation/supported-cytometers/sony-id7000" in hrefs
        assert "FACSymphony A5" in text_nodes
        assert "/documentation/supported-cytometers/bd-facsymphony-a1" in hrefs
        assert f"mailto:{page.contact_email}" in hrefs

    def test_model_detail_ignores_generic_presets(self, monkeypatch) -> None:
        """Model pages handle presets that have no associated instrument."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)
        page = importlib.import_module("RosettaX.pages.p12_docs_supported_cytometers.main")
        monkeypatch.setattr(page.ModelConfiguration, "build_optical_configuration_preview_figure", lambda **_: {})
        layout = page.build_model_detail_page(model="apogee-a60-micro")
        assert page.GEOMETRY_ID in _collect_component_ids(layout)
        selector = _find_component_by_id(layout, page.PRESET_ID)
        assert "Apogee A60-Micro Standard SALS" in selector.options
        assert "Apogee A60-Micro Modified MALS" in selector.options
        assert "Generic detector" not in selector.options
        assert page.UNCERTAINTY_ID in _collect_component_ids(layout)
        details = " ".join(_collect_text(page.show_detector_uncertainty("Apogee A60-Micro Modified MALS")[0]))
        assert "Blocker bar NA" in details and "0.0375" in details and "Estimated" in details
        assert "No uncertainty values" in str(page.show_detector_uncertainty("Agilent NovoCyte FSC"))
        assert page.save_generic_uncertainties(1., None, None, None, None, None) == {"wavelength_nm": 1.}
        _, settings = page.update_geometry("Apogee A60-Micro Modified MALS")
        assert "Modified MALS" in settings
        assert "_path" not in settings
        assert page.GEOMETRY_ID not in _collect_component_ids(page.build_model_detail_page(model="bd-facsymphony-a5"))
        assert "BD FACSymphony A5" in _collect_text(page.build_model_detail_page(model="bd-facsymphony-a5"))

    def test_regression_models_page_layout_contains_fit_descriptions(
        self, monkeypatch
    ) -> None:
        """Check regression models page layout contains fit descriptions."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        regression_docs_main = importlib.import_module(
            "RosettaX.pages.p13_docs_regression_models.main"
        )
        page = regression_docs_main.RegressionModelsDocumentationPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "Regression Models" in text_nodes
        assert "Fluorescence fit model" in text_nodes
        assert "Scattering fit model" in text_nodes
        assert "/documentation/peak-scripts" in hrefs

    def test_reports_page_layout_contains_provenance_descriptions(
        self, monkeypatch
    ) -> None:
        """Check reports page layout contains provenance descriptions."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        reports_docs_main = importlib.import_module(
            "RosettaX.pages.p14_docs_reports.main"
        )
        page = reports_docs_main.ReportsDocumentationPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "Reports and Provenance" in text_nodes
        assert "What the PDF report records" in text_nodes
        assert "How the report differs from calibration JSON" in text_nodes
        assert "/documentation" in hrefs
        assert "/documentation/regression-models" in hrefs

    def test_refractive_index_page_layout_contains_resolution_details(
        self, monkeypatch
    ) -> None:
        """Check refractive index page layout contains resolution details."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        refractive_docs_main = importlib.import_module(
            "RosettaX.pages.p16_docs_refractive_index.main"
        )
        page = refractive_docs_main.RefractiveIndexDocumentationPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "Material Refractive Index Resolution" in text_nodes
        assert "How RosettaX resolves refractive indices" in text_nodes
        assert "/documentation" in hrefs
        assert "/documentation/system-model" in hrefs

    def test_calibration_payload_page_layout_contains_wrapper_and_payload_sections(
        self, monkeypatch
    ) -> None:
        """Check calibration payload page layout contains wrapper and payload sections."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        payload_docs_main = importlib.import_module(
            "RosettaX.pages.p17_docs_calibration_payload.main"
        )
        page = payload_docs_main.CalibrationPayloadDocumentationPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "Calibration File Wrapper and Payload" in text_nodes
        assert "Calibration file wrapper" in text_nodes
        assert "What the inner payload contains" in text_nodes
        assert "/documentation" in hrefs
        assert "/documentation/apply-checks" in hrefs

    def test_apply_checks_page_layout_contains_validation_rules(
        self, monkeypatch
    ) -> None:
        """Check apply checks page layout contains validation rules."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        apply_checks_docs_main = importlib.import_module(
            "RosettaX.pages.p18_docs_apply_checks.main"
        )
        page = apply_checks_docs_main.ApplyChecksDocumentationPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "Checks Performed While Applying a Calibration" in text_nodes
        assert "Apply-time checks" in text_nodes
        assert "/documentation" in hrefs
        assert "/documentation/calibration-payload" in hrefs


class Test_CrossCalibrationPage:
    """Regression checks for cross calibration page."""

    def test_layout_includes_upload_build_review_and_export_controls(
        self,
        monkeypatch,
    ) -> None:
        """Check layout includes upload build review and export controls."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        cross_main = importlib.import_module(
            "RosettaX.pages.p08_cross_calibration.main"
        )
        page = cross_main.CrossCalibrationPage()

        layout = page.layout()
        component_ids = _collect_component_ids(layout)
        text_nodes = _collect_text(layout)

        assert page.ids.primary_upload in component_ids
        assert page.ids.secondary_upload in component_ids
        assert page.ids.build_button in component_ids
        assert page.ids.graph in component_ids
        assert page.ids.table in component_ids
        assert page.ids.export_name in component_ids
        assert page.ids.export_button in component_ids
        assert "Create transfer calibration" in text_nodes
        assert "Download transfer calibration JSON" in text_nodes


class Test_ApplicationLayout:
    """Regression checks for application layout."""

    def test_layout_includes_global_maintainer_footer(self) -> None:
        """Check layout includes global maintainer footer."""
        layout = application_layout.build_application_layout()

        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "RosettaX is developed and maintained by " in text_nodes
        assert "Martin Poinsinet de Sivry-Houle" in text_nodes
        assert "mailto:martin.poinsinet.de.sivry@gmail.com" in hrefs


class Test_HelpPage:
    """Regression checks for help page."""

    def test_layout_includes_workflow_help_and_project_resources(
        self, monkeypatch
    ) -> None:
        """Check Help links to workflows, troubleshooting, and issue reporting."""
        monkeypatch.setattr(dash, "register_page", lambda *args, **kwargs: None)

        help_main = importlib.import_module("RosettaX.pages.p06_help.main")
        page = help_main.HelpPage()

        layout = page.layout()
        text_nodes = _collect_text(layout)
        hrefs = _collect_component_hrefs(layout)

        assert "Project resources" in text_nodes
        assert "Technical docs" in text_nodes
        assert "Troubleshooting" in text_nodes
        assert "Support Developer" not in text_nodes
        assert {"/documentation", "/sample-files", "/tutorials", "/fluorescence", "/scattering", "/calibrate"} <= hrefs
        assert "https://github.com/sponsors/MartinPdeS" not in hrefs
        assert "https://github.com/MartinPdeS/RosettaX/issues" in hrefs
        assert "https://github.com/MartinPdeS/RosettaX" in hrefs


class Test_SidebarNavigation:
    """Regression checks for sidebar navigation."""

    def test_navigation_shows_all_links_in_labeled_section_panels(self) -> None:
        """Keep each workflow group visible with its links in the correct panel."""
        navigation = Sidebar()._build_navigation_section()
        text_nodes = _collect_text(navigation)
        groups = {
            group.to_plotly_json()["props"]["aria-label"]: group
            for group in navigation.children[1:]
        }
        assert set(groups) == {"Calibration", "FCS tools", "Learn"}
        expected_links = {
            "Calibration": {"/fluorescence", "/scattering", "/cross-calibration", "/calibrate"},
            "FCS tools": {"/fcs-inspector", "/visualization", "/fcs-gating", "/fcs-slicer", "/fcs-merge"},
            "Learn": {"/sample-files", "/tutorials", "/documentation", "/help"},
        }
        for label, group in groups.items():
            assert group.className == "rosettax-sidebar-group"
            assert group.children[0].children == label
            assert isinstance(group.children[1], dbc.Nav)
            assert _collect_component_hrefs(group) == expected_links[label]
        assert ">" not in text_nodes
        assert not _collect_component_ids(navigation)
        assert "/settings" not in _collect_component_hrefs(navigation)
        assert text_nodes.index("Learn") < text_nodes.index("Documentation")
        assert text_nodes.index("Documentation") < text_nodes.index("Help")

    def test_navigation_icons_and_settings_footer(self) -> None:
        """Show decorative navigation icons and put settings at the sidebar end."""
        sidebar = Sidebar()
        scattering_link = sidebar._nav_link("Scattering", "/scattering", tier="child")
        icon, label = scattering_link.children

        assert label.children == "Scattering"
        assert icon.className == "rosettax-navigation-icon"
        assert icon.style["--navigation-icon"].startswith('url("data:image/svg+xml,')
        assert icon.to_plotly_json()["props"]["aria-hidden"] == "true"

        footer = sidebar.layout().children[-1]
        assert footer.className == "rosettax-sidebar-footer"
        assert "/settings" in _collect_component_hrefs(footer)
        assert "Settings" in _collect_text(footer)

    def test_logo_links_to_home_page(self) -> None:
        """Check logo links to home page."""
        sidebar = Sidebar()

        logo_section = sidebar._build_logo_section()

        assert "/" in _collect_component_hrefs(logo_section)


def test_compute_coupling_reports_backend_failure(monkeypatch):
    """Keep setup open and explain a failed computation without replacing bead rows."""
    section = ReferenceTable(page=SimpleNamespace(ids=ScatteringIds()), section_number=3)
    callbacks = []
    monkeypatch.setattr(dash, "callback", lambda *args, **kwargs: callbacks.append)
    section._register_compute_model_callback()
    monkeypatch.setattr(dash, "ctx", SimpleNamespace(triggered_id=section.ids.compute_model_btn))

    def fail_simulation(**kwargs):
        """Simulate an incompatible source constructor."""
        raise TypeError("build_sequential(): incompatible function arguments")

    monkeypatch.setattr(
        "RosettaX.workflow.scattering.backend.BackEnd.compute_modeled_coupling_from_diameters",
        fail_simulation,
    )
    rows = [dict(measured_peak_position=5869.6, particle_diameter_nm=125,
                 particle_refractive_index="Polystyrene(1.59796)", medium_refractive_index="Water(1.33698)")]
    output = callbacks[0](
        1, 0, 0, None, "Solid Sphere", rows, 1.33698, 1.59796, None, None, 405,
        1.3, 0.0, 0.117, 1000, 28.8, 0.0, "Apogee A50-Micro Standard LALS", None, {},
    )
    assert output[0] is dash.no_update
    assert "PyMieSim" in output[-1].children
    assert output[-1].role == "alert"


def test_compute_coupling_leaves_tab_selection_to_user(monkeypatch):
    """Update results without writing to the selected tab."""
    section = ReferenceTable(page=SimpleNamespace(ids=ScatteringIds()), section_number=3)
    dependencies = []

    def capture(*args, **kwargs):
        """Collect the registered Dash dependencies."""
        dependencies.extend(args)
        return lambda callback: callback

    monkeypatch.setattr(dash, "callback", capture)
    section._register_compute_model_callback()
    outputs = [item.component_id for item in dependencies if isinstance(item, dash.Output)]
    assert section.ids.bead_table in outputs
    assert section.ids.coupling_tabs not in outputs
