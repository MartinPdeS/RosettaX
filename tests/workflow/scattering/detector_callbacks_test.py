"""Preset synchronization updates selections without repeating unchanged outputs."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import dash
import pytest
from RosettaX.pages.p03_scattering.ids import Ids
from RosettaX.pages.p03_scattering.sections.s03_model import detector_callbacks
from RosettaX.pages.p03_scattering.sections.s03_model.main import Model
from types import SimpleNamespace


@pytest.fixture
def registered_callbacks(monkeypatch):
    """Capture registered callbacks and their specifications for testing."""
    callbacks = {}
    specifications = {}

    def register(*args, **kwargs):
        """Capture the callback registration requested by the test."""
        def decorate(function):
            """Record the decorated callback and return it unchanged."""
            callbacks[function.__name__] = function
            specifications[function.__name__] = args
            return function

        return decorate

    monkeypatch.setattr(dash, "callback", register)
    section = Model(page=SimpleNamespace(ids=Ids()), section_number=3)
    detector_callbacks.register_detector_configuration_callbacks(section)
    return callbacks, specifications, section


def test_preset_changes_with_same_brand_still_update_model_and_type(
    registered_callbacks, monkeypatch,
):
    """Check preset changes with same brand still update model and type."""
    callbacks, specifications, section = registered_callbacks
    configuration = section.model_configuration
    monkeypatch.setattr(dash, "ctx", SimpleNamespace(triggered_id=section.ids.detector_configuration_preset))
    configuration.resolve_detector_preset_brand = lambda _: "Brand"
    configuration.resolve_detector_preset_model = lambda _: "New model"
    configuration.build_detector_preset_model_options = lambda _: [
        {"label": "New model", "value": "New model"},
        {"label": "Old model", "value": "Old model"},
    ]
    configuration.build_detector_preset_type_options = lambda **_: [
        {"label": "New preset", "value": "New preset"},
        {"label": "Old preset", "value": "Old preset"},
    ]
    assert (
        callbacks["sync_detector_configuration_brand"](
            "New preset", None, "Brand"
        )[1] is dash.no_update
    )
    model = callbacks["sync_detector_configuration_models_for_brand"](
        "Brand", "New preset", None, "Old model", [], False
    )
    assert model[1] == "New model"
    types = callbacks["sync_detector_configuration_types_for_model"](
        "New model", "Brand", "New preset", "Old preset", [], False
    )
    assert types[1] == "New preset"
    assert (
        callbacks["sync_detector_configuration_preset_from_model"](
            "New preset", "New preset"
        )
        is dash.no_update
    )
    for name in (
        "sync_detector_configuration_models_for_brand",
        "sync_detector_configuration_types_for_model",
    ):
        assert any(
            isinstance(specification, dash.Input)
            and specification.component_id == section.ids.detector_configuration_preset
            for specification in specifications[name]
        )


def test_new_recording_prefills_the_detector_model(registered_callbacks, monkeypatch):
    """Use a new detection in place of the previously selected model for the same brand."""
    callbacks, _, section = registered_callbacks
    system_id = section.page.ids.State.system_detection
    monkeypatch.setattr(dash, "ctx", SimpleNamespace(
        triggered_id=system_id, triggered_prop_ids={f"{system_id}.data": system_id},
    ))
    detection = {"brand": "Apogee", "model": "A60-Micro Standard"}
    preset = "Apogee A50-Micro Standard LALS"

    _, brand = callbacks["sync_detector_configuration_brand"](preset, detection, "BD Biosciences")
    _, model, disabled = callbacks["sync_detector_configuration_models_for_brand"](
        "Apogee", preset, detection, "A50-Micro Standard", [], False,
    )

    assert brand == "Apogee"
    assert model == "A60-Micro Standard"
    assert disabled is dash.no_update


def test_settled_and_empty_selectors_skip_unchanged_values(registered_callbacks):
    """Check settled and empty selectors skip unchanged values."""
    callbacks, _, section = registered_callbacks
    configuration = section.model_configuration
    options = [{"label": "Only model", "value": "Only model"}]
    configuration.resolve_detector_preset_model = lambda _: "Only model"
    configuration.build_detector_preset_model_options = lambda _: options
    model_callback = callbacks["sync_detector_configuration_models_for_brand"]
    assert model_callback("Brand", "Preset", None, "Only model", options, False) == (
        dash.no_update,
        dash.no_update,
        dash.no_update,
    )
    configuration.build_detector_preset_model_options = lambda _: []
    assert model_callback("Brand", "Preset", None, None, [], True) == (
        dash.no_update,
        dash.no_update,
        dash.no_update,
    )
    configuration.build_detector_preset_type_options = lambda **_: []
    assert callbacks["sync_detector_configuration_types_for_model"](
        None, "Brand", "Preset", None, [], True
    ) == (dash.no_update, dash.no_update, dash.no_update)
    assert (
        callbacks["sync_detector_configuration_preset_from_model"](None, "Old preset")
        == ""
    )


@pytest.mark.parametrize(
    ("channel", "expected_wavelength", "expected_status"),
    [
        ("SSC LogH", dash.no_update, "Enter or verify the detector geometry and wavelength."),
        ("488 SSC-H", 488, "Detected 488 nm from 488 SSC-H."),
    ],
)
def test_detector_auto_detect_handles_channels_without_optical_preset(
    registered_callbacks, monkeypatch, channel, expected_wavelength, expected_status,
):
    """Keep the preset unchanged and use only a wavelength encoded in the channel."""
    callbacks, _, section = registered_callbacks
    monkeypatch.setattr(dash, "ctx", SimpleNamespace(
        triggered_id=section.ids.detector_configuration_auto_detect_button,
    ))
    preset, wavelength, status = callbacks["auto_detect_detector_configuration_preset"](
        1,
        "Rosetta Script",
        [channel],
        "",
        "",
        {"uploaded_fcs_path": "sample.fcs"},
        [{"process": "Rosetta Script", "channel": "scattering"}],
        405,
    )
    assert preset is dash.no_update
    assert wavelength == expected_wavelength
    assert expected_status in status


def test_apogee_preset_applies_wavelength_without_success_text(registered_callbacks, monkeypatch):
    """Apply the detected 405 nm setting silently while retaining missing-file guidance."""
    callbacks, _, section = registered_callbacks
    monkeypatch.setattr(dash, "ctx", SimpleNamespace(triggered_id=section.ids.detector_configuration_auto_detect_button))
    monkeypatch.setattr(detector_callbacks.services, "resolve_selected_peak_detector_channel", lambda **kwargs: "405LALS(Peak)")
    detect = callbacks["auto_detect_detector_configuration_preset"]
    preset, wavelength, status = detect(1, None, [], "apogee_a50_micro", None, {"uploaded_fcs_path": "sample.fcs"}, [], 488)
    assert preset == "Apogee A50-Micro Standard LALS"
    assert wavelength == 405
    assert status == ""
    assert callbacks["describe_detector_preset"](preset) == ""
    assert "Upload" in detect(1, None, [], "apogee_a50_micro", None, {}, [], 488)[-1]
