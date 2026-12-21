"""Regression tests for apply calibration scattering roundtrip."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import logging
import numpy as np
import pandas as pd
import pytest
from RosettaX.pages.p03_scattering.sections.s05_calibration import (
    services as calibration_services,
)
from RosettaX.workflow.apply_calibration.scattering import (
    CoreShellSphereTargetModel,
    ScatteringTargetModelParameters,
    SolidSphereTargetModel,
    apply_scattering_calibration_to_dataframe,
)
from RosettaX.workflow.scattering.bead_uncertainty import propagate_bead_uncertainty
from types import SimpleNamespace


def _fake_modeled_coupling_from_diameters(*args, **kwargs) -> SimpleNamespace:
    """Simulate modeled coupling from diameters for this test."""
    particle_diameters_nm = np.asarray(
        kwargs["particle_diameters_nm"],
        dtype=float,
    ).reshape(-1)
    expected_coupling_values = particle_diameters_nm * 1e-8

    return SimpleNamespace(
        particle_diameters_nm=particle_diameters_nm,
        expected_coupling_values=expected_coupling_values,
    )


def _fake_modeled_coupling_from_core_shell_dimensions(*args, **kwargs) -> SimpleNamespace:
    """Simulate modeled coupling from core shell dimensions for this test."""
    core_diameters_nm = np.asarray(
        kwargs["core_diameters_nm"],
        dtype=float,
    ).reshape(-1)
    shell_thicknesses_nm = np.asarray(
        kwargs["shell_thicknesses_nm"],
        dtype=float,
    ).reshape(-1)
    outer_diameters_nm = core_diameters_nm + (2.0 * shell_thicknesses_nm)
    expected_coupling_values = outer_diameters_nm * 1e-8

    return SimpleNamespace(
        particle_diameters_nm=outer_diameters_nm,
        expected_coupling_values=expected_coupling_values,
    )


@pytest.mark.parametrize("percent", [1.0, 0.5, 0.25])
def test_bead_uncertainty_matches_linear_response(percent):
    """Compare independent size and common RI errors to an analytic log-slope derivative."""
    diameters = np.array([80., 130., 200.])

    def model(*, particle_diameters_nm, particle_refractive_index):
        """Return synthetic coupling linear in both material and size."""
        return SimpleNamespace(expected_coupling_values=particle_diameters_nm * particle_refractive_index * 1e-8)

    result = propagate_bead_uncertainty(
        model=model, parameters=dict(particle_diameters_nm=diameters, particle_refractive_index=1.5),
        coupling=diameters * 1.5e-8, signals=diameters * 10, diameter_percent=percent,
        index_sd=1.5 * percent / 100,
    )
    weights = diameters**2 / (diameters @ diameters)
    expected = percent / 100 * np.sqrt(1 + weights @ weights)
    assert result["log_slope_sd"] == pytest.approx(expected, rel=percent**2 * 1e-4)
    assert result["coupling_factors_95"] == pytest.approx(np.exp(np.array([-1.96, 1.96]) * expected), rel=5e-6)
    assert not result["nonlinear"]


@pytest.mark.parametrize("invalid", [-1, "nan", "inf", "bad", 100])
def test_invalid_bead_uncertainty(invalid):
    """Reject invalid size errors before invoking the solver."""
    with pytest.raises(ValueError, match="uncertaint"):
        propagate_bead_uncertainty(
            model=_fake_modeled_coupling_from_diameters, parameters={"particle_diameters_nm": np.array([1., 2.])},
            coupling=np.array([1., 2.]), signals=np.array([1., 2.]), diameter_percent=invalid,
        )


def test_nonlinear_index_response_withholds_misleading_band():
    """Reject the zero linear sensitivity of a quadratic minimum."""
    coupling = np.array([1.0, 2.0, 4.0])

    def model(*, particle_refractive_index):
        """Simulate a symmetric turning point in refractive index."""
        return SimpleNamespace(expected_coupling_values=coupling * (1 + (particle_refractive_index - 1.5)**2))

    uncertainty = propagate_bead_uncertainty(
        model=model, parameters=dict(particle_refractive_index=1.5),
        coupling=coupling, signals=coupling * 100, index_sd=0.1,
    )
    assert uncertainty["nonlinear"]
    figure = calibration_services.build_instrument_response_figure(
        measured_peak_positions=coupling * 100, expected_coupling_values=coupling,
        particle_diameters_nm=np.array([80., 100., 120.]), slope=0.01, intercept=0., force_zero_intercept=True,
    )
    status = calibration_services.add_bead_band(figure=figure, uncertainty=uncertainty)
    assert "Band withheld" in status
    assert all(not (trace.meta or {}).get("bead_band") for trace in figure.data)


class Test_ScatteringRoundTrip:
    """Regression checks for scattering round trip."""

    @pytest.mark.parametrize("diameter_percent", [0, 1])
    def test_synthetic_solid_sphere_calibration_roundtrips_reference_peaks(
        self,
        monkeypatch,
        diameter_percent,
    ) -> None:
        """Check synthetic solid sphere calibration roundtrips reference peaks."""
        monkeypatch.setattr(
            calibration_services.BackEnd,
            "compute_modeled_coupling_from_diameters",
            staticmethod(_fake_modeled_coupling_from_diameters),
        )
        monkeypatch.setattr(
            "RosettaX.workflow.apply_calibration.scattering.mie_relation_builder.BackEnd.compute_modeled_coupling_from_diameters",
            _fake_modeled_coupling_from_diameters,
        )

        calibration_result = calibration_services.run_scattering_calibration(
            uploaded_fcs_path="/tmp/synthetic.fcs",
            detector_column="SSC-A",
            mie_model="Solid Sphere",
            bead_table_data=[
                {
                    "particle_diameter_nm": "100",
                    "measured_peak_position": "10000",
                },
                {
                    "particle_diameter_nm": "200",
                    "measured_peak_position": "20000",
                },
            ],
            medium_refractive_index=1.333,
            particle_refractive_index=1.59,
            core_refractive_index=1.59,
            shell_refractive_index=1.59,
            wavelength_nm=405.0,
            detector_numerical_aperture=1.2,
            detector_cache_numerical_aperture=0.0,
            blocker_bar_numerical_aperture=0.0,
            detector_sampling=32,
            detector_phi_angle_degree=28.0,
            detector_gamma_angle_degree=0.0,
            detector_configuration_preset="",
            simulated_curve_point_count=32,
            logger=logging.getLogger(__name__),
            bead_uncertainties={"diameter_percent": diameter_percent},
        )

        assert calibration_result.calibration_store is not None
        metadata = calibration_result.calibration_store["metadata"]
        assert "Largest signal deviation" in calibration_result.fit_summary
        if diameter_percent:
            assert metadata["bead_uncertainty"]["log_slope_sd"] > 0
            assert calibration_result.figure_store["data"][-1]["meta"]["bead_band"]
            assert "95%" in calibration_result.apply_status
        else:
            assert "bead_uncertainty" not in metadata
            assert calibration_result.apply_status == "Instrument response fitted successfully."

        apply_result = apply_scattering_calibration_to_dataframe(
            dataframe=pd.DataFrame(
                {
                    "SSC-A": [10000.0, 20000.0, 2500.0, 30000.0, 35000.0],
                }
            ),
            source_channel="SSC-A",
            output_channel_names=["nm"],
            calibration_payload=calibration_result.calibration_store,
            target_model_parameters=ScatteringTargetModelParameters(
                target_model=SolidSphereTargetModel(
                    medium_refractive_index=1.333,
                    particle_refractive_index=1.59,
                    particle_diameter_min_nm=50.0,
                    particle_diameter_max_nm=250.0,
                    particle_diameter_count=201,
                )
            ),
        )

        assert apply_result.output_columns == ["", "nm"]
        assert list(apply_result.dataframe.columns) == ["SSC-A", "nm"]
        assert np.allclose(
            apply_result.dataframe["nm"].to_numpy(),
            np.asarray([100.0, 200.0, 25.0, 300.0, 350.0], dtype=float),
            atol=1e-9,
        )
        assert any(
            "100 nm @ 10000 -> 100 nm" in warning
            and "200 nm @ 20000 -> 200 nm" in warning
            for warning in apply_result.warnings
        )
        assert any(
            "3 of 5 events (60.00%)" in warning
            and "below 5e-07 (1)" in warning
            and "above 2.5e-06 (2)" in warning
            for warning in apply_result.warnings
        )

    @pytest.mark.parametrize("diameter_percent", [0, 1])
    def test_synthetic_core_shell_apply_outputs_outer_diameter(
        self,
        monkeypatch,
        diameter_percent,
    ) -> None:
        """Check synthetic core shell apply outputs outer diameter."""
        monkeypatch.setattr(
            calibration_services.BackEnd,
            "compute_modeled_coupling_from_core_shell_dimensions",
            staticmethod(_fake_modeled_coupling_from_core_shell_dimensions),
        )
        monkeypatch.setattr(
            "RosettaX.workflow.apply_calibration.scattering.mie_relation_builder.BackEnd.compute_modeled_coupling_from_core_shell_dimensions",
            _fake_modeled_coupling_from_core_shell_dimensions,
        )

        calibration_result = calibration_services.run_scattering_calibration(
            uploaded_fcs_path="/tmp/synthetic.fcs",
            detector_column="SSC-A",
            mie_model="Core/Shell Sphere",
            bead_table_data=[
                {
                    "core_diameter_nm": "80",
                    "shell_thickness_nm": "10",
                    "measured_peak_position": "10000",
                },
                {
                    "core_diameter_nm": "180",
                    "shell_thickness_nm": "10",
                    "measured_peak_position": "20000",
                },
            ],
            medium_refractive_index=1.333,
            particle_refractive_index=1.59,
            core_refractive_index=1.45,
            shell_refractive_index=1.38,
            wavelength_nm=405.0,
            detector_numerical_aperture=1.2,
            detector_cache_numerical_aperture=0.0,
            blocker_bar_numerical_aperture=0.0,
            detector_sampling=32,
            detector_phi_angle_degree=28.0,
            detector_gamma_angle_degree=0.0,
            detector_configuration_preset="",
            simulated_curve_point_count=32,
            logger=logging.getLogger(__name__),
            bead_uncertainties={"diameter_percent": diameter_percent},
        )

        assert calibration_result.calibration_store is not None
        metadata = calibration_result.calibration_store["metadata"]
        assert "Largest signal deviation" in calibration_result.fit_summary
        if diameter_percent:
            assert metadata["bead_uncertainty"]["log_slope_sd"] > 0
            assert calibration_result.figure_store["data"][-1]["meta"]["bead_band"]
            assert "95%" in calibration_result.apply_status
        else:
            assert "bead_uncertainty" not in metadata
            assert calibration_result.apply_status == "Core shell instrument response fitted successfully."

        apply_result = apply_scattering_calibration_to_dataframe(
            dataframe=pd.DataFrame(
                {
                    "SSC-A": [10000.0, 20000.0],
                }
            ),
            source_channel="SSC-A",
            output_channel_names=["nm"],
            calibration_payload=calibration_result.calibration_store,
            target_model_parameters=ScatteringTargetModelParameters(
                target_model=CoreShellSphereTargetModel(
                    medium_refractive_index=1.333,
                    core_refractive_index=1.45,
                    shell_refractive_index=1.38,
                    shell_thickness_nm=10.0,
                    core_diameter_min_nm=50.0,
                    core_diameter_max_nm=250.0,
                    core_diameter_count=201,
                )
            ),
        )

        assert apply_result.output_columns == ["", "nm"]
        assert list(apply_result.dataframe.columns) == ["SSC-A", "nm"]
        assert np.allclose(
            apply_result.dataframe["nm"].to_numpy(),
            np.asarray([100.0, 200.0], dtype=float),
            atol=1e-9,
        )
        assert apply_result.target_mie_relation.parameters["diameter_axis"] == "outer_diameter_nm"
