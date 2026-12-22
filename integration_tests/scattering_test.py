"""Numerical contracts exercised through the installed native PyMieSim API."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import numpy as np
import pytest
from RosettaX.workflow.detector import resolve_detector_angular_weights
from RosettaX.workflow.scattering.backend import BackEnd
from RosettaX.workflow.scattering.mie_relation import build_mie_relation_from_arrays


@pytest.fixture
def optical_parameters():
    """Provide optical parameters for native scattering calculations."""
    return {
        "wavelength_nm": 488.0,
        "source_numerical_aperture": 0.1,
        "optical_power_watt": 1.0,
        "detector_numerical_aperture": 0.4,
        "medium_refractive_index": 1.33,
        # An unobstructed detector: the cache aperture must be below its aperture.
        "detector_cache_numerical_aperture": 0.0,
        "detector_sampling": 100,
    }


def test_solid_sphere_power_scaling_and_cross_section(optical_parameters):
    """Check solid sphere power scaling and cross section."""
    diameters = np.array([80.0, 120.0, 160.0])
    first = BackEnd.compute_modeled_coupling_from_diameters(
        diameters, particle_refractive_index=1.45, **optical_parameters,
    )
    second = BackEnd.compute_modeled_coupling_from_diameters(
        diameters, particle_refractive_index=1.45,
        **{**optical_parameters, "optical_power_watt": 2.0},
    )
    for result in (first, second):
        np.testing.assert_array_equal(result.particle_diameters_nm, diameters)
        for values in (result.expected_coupling_values, result.expected_cross_section_nm2_values):
            assert values.shape == diameters.shape
            assert np.all(np.isfinite(values))
            assert np.all(values > 0)
    np.testing.assert_allclose(second.expected_coupling_values, 2 * first.expected_coupling_values, rtol=1e-10)
    np.testing.assert_allclose(second.expected_cross_section_nm2_values, first.expected_cross_section_nm2_values, rtol=1e-10)


def test_homogeneous_core_shell_matches_solid_sphere(optical_parameters):
    """Check homogeneous core shell matches solid sphere."""
    core_diameters = np.array([60.0, 120.0])
    thicknesses = np.array([10.0, 20.0])
    core_shell = BackEnd.compute_modeled_coupling_from_core_shell_dimensions(
        core_diameters, thicknesses, core_refractive_index=1.45,
        shell_refractive_index=1.45, **optical_parameters,
    )
    solid = BackEnd.compute_modeled_coupling_from_diameters(
        core_diameters + 2 * thicknesses, particle_refractive_index=1.45,
        **optical_parameters,
    )
    np.testing.assert_array_equal(core_shell.particle_diameters_nm, solid.particle_diameters_nm)
    np.testing.assert_allclose(core_shell.expected_coupling_values, solid.expected_coupling_values, rtol=1e-8)
    np.testing.assert_allclose(core_shell.expected_cross_section_nm2_values, solid.expected_cross_section_nm2_values, rtol=1e-8)


def test_core_shell_geometry_is_paired_per_row(optical_parameters):
    """Check core shell geometry is paired per row."""
    cores = np.array([70.0, 130.0])
    shells = np.array([12.0, 24.0])
    parameters = {**optical_parameters, "core_refractive_index": 1.50, "shell_refractive_index": 1.40}
    paired = BackEnd.compute_modeled_coupling_from_core_shell_dimensions(cores, shells, **parameters)
    assert paired.expected_coupling_values.shape == (2,)
    for index in range(2):
        individual = BackEnd.compute_modeled_coupling_from_core_shell_dimensions(
            cores[index:index + 1], shells[index:index + 1], **parameters,
        )
        np.testing.assert_allclose(paired.expected_coupling_values[index], individual.expected_coupling_values[0], rtol=1e-10)
        np.testing.assert_allclose(paired.expected_cross_section_nm2_values[index], individual.expected_cross_section_nm2_values[0], rtol=1e-10)


def test_real_mie_relation_inverts_modeled_diameters(optical_parameters):
    """Check real Mie relation inverts modeled diameters."""
    diameters = np.linspace(60.0, 160.0, 11)
    modeled = BackEnd.compute_modeled_coupling_from_diameters(
        diameters, particle_refractive_index=1.45, **optical_parameters,
    )
    relation = build_mie_relation_from_arrays(
        diameter_nm=modeled.particle_diameters_nm,
        theoretical_coupling=modeled.expected_coupling_values,
        mie_model="Solid Sphere", parameters=optical_parameters,
        relation_role="target_particle",
    )
    assert relation.is_monotonic
    np.testing.assert_allclose(relation.coupling_to_diameter(modeled.expected_coupling_values), diameters, rtol=1e-10)
    assert np.isnan(relation.coupling_to_diameter(np.array([0.0]))[0])


def test_weighted_detector_solid_and_core_shell_coupling(optical_parameters):
    """Weighted native calculations preserve power scaling and sphere equivalence."""
    weighted = {
        **optical_parameters,
        "detector_angular_weights": np.ones(optical_parameters["detector_sampling"], dtype=complex),
    }
    diameters = np.array([80.0, 120.0])
    solid = BackEnd.compute_modeled_coupling_from_diameters(
        diameters, particle_refractive_index=1.45, **weighted,
    )
    doubled = BackEnd.compute_modeled_coupling_from_diameters(
        diameters, particle_refractive_index=1.45,
        **{**weighted, "optical_power_watt": 2.0},
    )
    core_shell = BackEnd.compute_modeled_coupling_from_core_shell_dimensions(
        diameters - 20.0, np.full(2, 10.0), core_refractive_index=1.45,
        shell_refractive_index=1.45, **weighted,
    )

    assert np.all(np.isfinite(solid.expected_coupling_values))
    assert np.all(solid.expected_coupling_values > 0)
    np.testing.assert_allclose(doubled.expected_coupling_values, 2 * solid.expected_coupling_values, rtol=1e-10)
    np.testing.assert_allclose(core_shell.expected_coupling_values, solid.expected_coupling_values, rtol=1e-8)


def test_apogee_standard_lals_coupling():
    """Check the 405 nm off-axis detector with its asymmetric mirror mask."""
    medium_index = 1.3424372713274937
    weights = resolve_detector_angular_weights(
        preset_name="Apogee A60-Micro Standard LALS",
        detector_sampling=1000,
        current_medium_refractive_index=medium_index,
    )
    assert weights is not None
    result = BackEnd.compute_modeled_coupling_from_diameters(
        particle_diameters_nm=np.array([125.0, 147.0, 203.0, 296.0]),
        wavelength_nm=405.0,
        source_numerical_aperture=0.1,
        optical_power_watt=1.0,
        detector_numerical_aperture=1.3,
        detector_cache_numerical_aperture=0.0,
        detector_phi_offset_degree=28.8,
        detector_sampling=1000,
        detector_angular_weights=weights,
        medium_refractive_index=medium_index,
        particle_refractive_index=1.6108759204782248,
    )
    # PyMieSim 6.3.7 regression in watts for polystyrene in water.
    np.testing.assert_allclose(
        result.expected_coupling_values,
        [2.0048222e-5, 4.8409479e-5, 2.5188667e-4, 1.1578209e-3],
        rtol=1e-4,
        atol=0,
    )
