"""Regression tests for scattering backend cache."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import numpy as np
from RosettaX.pages.p03_scattering.backend import BackEnd
from unittest.mock import patch
from types import SimpleNamespace
from RosettaX.workflow.scattering import backend


class Test_ScatteringBackendCache:
    """Regression checks for scattering backend cache."""

    def test_compute_modeled_coupling_from_diameters_reuses_cached_result(self) -> None:
        """Check compute modeled coupling from diameters reuses cached result."""
        BackEnd._compute_cached_solid_sphere_coupling.cache_clear()

        with patch.object(
            BackEnd,
            "_compute_coupling_values_with_fallback",
            return_value=np.asarray([1.0, 2.0], dtype=float),
        ) as mocked_compute, patch.object(
            BackEnd,
            "_compute_cached_solid_sphere_cross_section_nm2",
            return_value=(3.0, 4.0),
        ):
            first_result = BackEnd.compute_modeled_coupling_from_diameters(
                particle_diameters_nm=np.asarray([100.0, 200.0], dtype=float),
                wavelength_nm=488.0,
                source_numerical_aperture=0.1,
                optical_power_watt=1.0,
                detector_numerical_aperture=0.4,
                medium_refractive_index=1.33,
                particle_refractive_index=1.45,
                detector_cache_numerical_aperture=0.4,
                detector_sampling=100,
            )
            second_result = BackEnd.compute_modeled_coupling_from_diameters(
                particle_diameters_nm=np.asarray([100.0, 200.0], dtype=float),
                wavelength_nm=488.0,
                source_numerical_aperture=0.1,
                optical_power_watt=1.0,
                detector_numerical_aperture=0.4,
                medium_refractive_index=1.33,
                particle_refractive_index=1.45,
                detector_cache_numerical_aperture=0.4,
                detector_sampling=100,
            )

        assert mocked_compute.call_count == 1
        assert first_result.expected_coupling_values.tolist() == [1.0, 2.0]
        assert second_result.expected_coupling_values.tolist() == [1.0, 2.0]


def test_gaussian_source_class_matches_numerical_aperture_api(monkeypatch):
    """Select the NA-based Gaussian source across the PyMieSim class rename."""
    sources = SimpleNamespace(GaussianSet=object())
    monkeypatch.setattr(backend.PyMieSim, "source_set", sources, raising=False)
    assert BackEnd._gaussian_source_class() is sources.GaussianSet
    sources.GaussianPlaneWaveSet = object()
    assert BackEnd._gaussian_source_class() is sources.GaussianPlaneWaveSet
