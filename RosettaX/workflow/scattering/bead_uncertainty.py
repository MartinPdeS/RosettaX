"""Propagate bead and detector uncertainties with measured signals held fixed."""

import numpy as np
from collections.abc import Callable
from RosettaX.workflow import detector
from RosettaX.workflow.detector.loader import DETECTOR_FIELDS, preset_uncertainties
from RosettaX.workflow.scattering.model import estimated_bead_inputs
from typing import Any


def _log_shift(*, changed, coupling, signals, independent=False):
    """Refit the inverse gain at fixed measured signals for one or all rows."""
    changed = np.asarray(changed, dtype=float).reshape(-1)
    if changed.shape != coupling.shape or not np.isfinite(changed).all() or np.any(changed <= 0):
        raise ValueError("Perturbed coupling must stay positive and finite.")
    nominal = (coupling @ coupling) / (coupling @ signals)
    if independent:
        numerator = (coupling @ coupling) + (changed - coupling) * (changed + coupling)
        denominator = (coupling @ signals) + (changed - coupling) * signals
    else:
        numerator, denominator = changed @ changed, changed @ signals
    return np.log(numerator / denominator / nominal)


def _summary(*, inputs, shifts):
    """Combine independent log-slope sensitivities and flag unreliable bands."""
    if not shifts:
        return None
    contributions = {}
    curvature = []
    for key, (lower, upper) in shifts.items():
        contributions[key] = float(np.linalg.norm((upper - lower) / 2))
        curvature.append(float(np.linalg.norm((upper + lower) / 2)))
    combined = float(np.linalg.norm(list(contributions.values())))
    # Evaluate curvature against the entire source. A nearly insensitive row
    # can have a large ratio locally while barely shifting the fitted gain.
    nonlinear = bool(np.linalg.norm(curvature) > 0.2 * combined + 1e-12)
    if not np.isfinite(combined) or combined > 1:
        raise ValueError("Uncertainties are too large for a local uncertainty estimate.")
    return {
        "method": "First-order log inverse slope, symmetric one-standard-deviation refits",
        "standard_uncertainties": inputs,
        "log_slope_components": contributions,
        "log_slope_sd": combined,
        "coupling_factors_95": np.exp([-1.96 * combined, 1.96 * combined]).tolist(),
        "nonlinear": nonlinear,
    }


def _deviation(*, value, label):
    """Read an optional standard uncertainty in its displayed units."""
    try:
        deviation = float(str(value or "").strip() or 0)
    except (ValueError, TypeError):
        deviation = np.nan
    if not np.isfinite(deviation) or deviation < 0:
        raise ValueError(f"{label} uncertainty must be a finite, nonnegative number.")
    return deviation


def build_uncertainty_budget(*, detector_error: dict | None, bead_error: dict | None) -> dict[str, float | None]:
    """Group independent relative 1σ contributions at fixed signal, excluding missing inputs."""
    budget = {"detector": None, "bead_size": None, "bead_refractive_index": None, "combined": None}
    if detector_error and not detector_error["nonlinear"]:
        budget["detector"] = detector_error["log_slope_sd"]
    if bead_error and not bead_error["nonlinear"]:
        for name, value in bead_error["log_slope_components"].items():
            group = "bead_refractive_index" if "refractive_index" in name else "bead_size"
            budget[group] = float(np.hypot(budget[group] or 0, value))
    available = [value for value in budget.values() if value is not None]
    if available and not any(error and error["nonlinear"] for error in (detector_error, bead_error)):
        budget["combined"] = float(np.linalg.norm(available))
    return budget


def propagate_detector_uncertainty(
    *, model, parameters, coupling, signals, optics, deviations, angular_weighting=None,
):
    """Vary each detector setting jointly across all standards and refit at fixed signal.

    Deviations use nm, absolute numerical aperture and degrees. Geometry-dependent
    angular weights are regenerated at each setting. A single uniform input
    uses midpoint quadrature over its full range, including the 2.5% and
    97.5% quantiles. Multiple inputs use the local independent approximation.
    """
    shifts = {}
    inputs = {}
    preset = optics.detector_configuration_preset_name
    settings = {name: getattr(optics, name) for name in DETECTOR_FIELDS}
    entries = {}
    if preset != detector.CUSTOM_DETECTOR_PRESET_NAME:
        entries = preset_uncertainties(preset_name=preset, settings=settings)
        deviations = {key: entry["value"] for key, entry in entries.items()}
    for key, label in DETECTOR_FIELDS.items():
        deviation = _deviation(value=(deviations or {}).get(key), label=label)
        if not deviation:
            continue
        inputs[key] = deviation
        shifts[key] = []
        uniform = len(entries) == 1 and entries[key].get("distribution") == "uniform"
        sampling = optics.detector_sampling
        offsets = (-1., 1.)
        if uniform:
            # Resolve narrow changes in the binary pupil mask. Refit the
            # nominal setting on this same grid to cancel discretization bias.
            sampling = max(sampling, 8000)
            offsets = np.r_[0., np.linspace(-.95, .95, 20) * np.sqrt(3)]
        for offset in offsets:
            values = settings.copy()
            values[key] += offset * deviation
            aperture = values["detector_numerical_aperture"]
            cache = values["detector_cache_numerical_aperture"]
            blocker = values["blocker_bar_numerical_aperture"]
            if (values["wavelength_nm"] <= 0 or not 0 <= cache < aperture <= 1.5
                    or not 0 <= blocker < aperture):
                raise ValueError(f"Check {label} uncertainty. Both ±1σ settings must give a valid detector geometry.")
            weights = detector.resolve_detector_angular_weights(
                preset_name=preset, detector_sampling=sampling,
                current_detector_numerical_aperture=aperture, current_detector_cache_numerical_aperture=cache,
                current_blocker_bar_numerical_aperture=blocker,
                current_detector_phi_angle_degree=values["detector_phi_angle_degree"],
                current_detector_gamma_angle_degree=values["detector_gamma_angle_degree"],
                current_medium_refractive_index=optics.medium_refractive_index,
                current_detector_angular_weighting=angular_weighting, geometry_override={key: values[key]},
            )
            varied = dict(parameters, detector_sampling=sampling, wavelength_nm=values["wavelength_nm"],
                          detector_numerical_aperture=aperture, detector_angular_weights=weights,
                          detector_phi_offset_degree=values["detector_phi_angle_degree"],
                          detector_gamma_offset_degree=values["detector_gamma_angle_degree"])
            if optics.modeling_detector_cache_numerical_aperture:
                varied["detector_cache_numerical_aperture"] = cache
            shifts[key].append(_log_shift(changed=model(**varied).expected_coupling_values,
                                          coupling=coupling, signals=signals))
        if uniform:
            samples = np.asarray(shifts[key][1:]) - shifts[key][0]
            standard_deviation = float(np.std(samples))
            # The sorted midpoint grid spans the central 95% of the input.
            # Interpolate output quantiles to also handle nonmonotone fits.
            limits = np.quantile(samples, [.025, .975], method="hazen")
            return {
                "method": "Uniform input, 20 midpoint refits of log inverse slope",
                "detector_sampling": sampling,
                "standard_uncertainties": inputs,
                "log_slope_components": {key: standard_deviation},
                "log_slope_sd": standard_deviation,
                "coupling_factors_95": np.exp(limits).tolist(),
                "nonlinear": False,
                "preset": preset,
                "sources": entries,
            }
    result = _summary(inputs=inputs, shifts=shifts)
    if result:
        result["preset"] = preset
        result["sources"] = entries or {key: {"source": "user", "value": value} for key, value in inputs.items()}
    return result


def propagate_bead_uncertainty(
    *,
    model: Callable,
    parameters: dict[str, Any],
    coupling: np.ndarray,
    signals: np.ndarray,
    rows: list[dict] | None = None,
    diameter_percent: float | None = None,
    diameter_nm: float | None = None,
    index_sd: float | None = None,
    shell_index_sd: float | None = None,
) -> dict[str, Any] | None:
    """Estimate the standard uncertainty of log coupling at fixed signal.

    Parameters
    ----------
    model, parameters
        Nominal Mie solver and arguments, including the detector geometry.
    coupling, signals
        Paired positive arrays of shape (n,) in W and a.u.
    rows
        Fitted standards in model order with optional independent per-row errors.
    diameter_percent
        Independent relative standard uncertainty of each population mean.
        For layered beads both dimensions scale together.
    diameter_nm
        Alternative absolute uncertainty of each outer diameter in nm.
    index_sd, shell_index_sd
        Absolute standard uncertainties shared across populations for each
        material. Core and shell errors are independent.

    Returns
    -------
    dict or None
        First-order log-scale uncertainty and approximate 95% multipliers.
        Blank or zero inputs skip all additional solver calls.
    """
    layered = "core_diameters_nm" in parameters
    index_key = "core_refractive_index" if layered else "particle_refractive_index"
    raw = {"diameter_percent": diameter_percent, index_key: index_sd}
    if diameter_nm is not None:
        raw["diameter_nm"] = diameter_nm
    if layered:
        raw["shell_refractive_index"] = shell_index_sd
    try:
        inputs = {key: float(str(value or "").strip() or 0) for key, value in raw.items()}
    except (TypeError, ValueError) as error:
        raise ValueError("Enter bead uncertainties as numbers without units or percent signs.") from error
    row_shifts = {}
    row_inputs = []
    dimensions = ({"core_diameter_nm": "core_diameters_nm", "shell_thickness_nm": "shell_thicknesses_nm"}
                  if layered else {"particle_diameter_nm": "particle_diameters_nm"})
    fields = {**dimensions, index_key: index_key}
    if layered:
        fields["shell_refractive_index"] = "shell_refractive_index"
    for index, row in enumerate(rows or []):
        row_inputs.append({})
        for column, key in fields.items():
            deviation = _deviation(value=row.get(column + "_sd"), label=f"Bead {index + 1} {column}")
            if not deviation:
                continue
            row_inputs[-1][column] = deviation
            component = f"row_{index + 1}.{column}"
            row_shifts[component] = []
            reference = parameters[key][index] if column in dimensions else parameters[key]
            if deviation >= reference:
                raise ValueError(f"Bead {index + 1} uncertainty must be smaller than its {column}.")
            for sign in (-1, 1):
                varied = parameters.copy()
                for dimension in dimensions.values():
                    varied[dimension] = np.asarray(parameters[dimension][index:index + 1], dtype=float)
                varied[key] = varied[key] + sign * deviation
                changed = np.array(coupling, dtype=float)
                changed[index] = np.asarray(model(**varied).expected_coupling_values).item()
                row_shifts[component].append(_log_shift(changed=changed, coupling=coupling, signals=signals))
    if row_shifts:
        if any(inputs.values()):
            raise ValueError("Use row uncertainties or shared bead uncertainties separately.")
        result = _summary(inputs={"rows": row_inputs}, shifts=row_shifts)
        result["independent_rows"] = True
        estimates = {
            f"row_{index}.{key}": preset
            for index, row in enumerate(rows, start=1)
            for key, preset in estimated_bead_inputs(row=row).items()
            if f"row_{index}.{key}" in row_shifts
        }
        if estimates:
            result["estimated_inputs"] = estimates
        return result
    if not any(inputs.values()):
        return None
    if any(not np.isfinite(value) or value < 0 for value in inputs.values()):
        raise ValueError("Enter finite, nonnegative bead uncertainties.")

    if inputs["diameter_percent"] and inputs.get("diameter_nm"):
        raise ValueError("Choose either nm or percent for diameter uncertainty.")

    # For signal = gain * coupling, the inverse slope is (C.C)/(C.signal).
    # All rows can be perturbed in two solver calls per input. For diameter,
    # refit one row at a time because population means vary independently.
    shared_shifts = {}
    for key, deviation in inputs.items():
        if not deviation:
            continue
        size = key in ("diameter_percent", "diameter_nm")
        if key == "diameter_nm":
            reference = (
                parameters["core_diameters_nm"] + 2 * parameters["shell_thicknesses_nm"]
                if layered else parameters["particle_diameters_nm"]
            )
        else:
            reference = 100.0 if size else parameters[key]
        if np.any(deviation >= reference):
            raise ValueError("Bead uncertainty must be smaller than the nominal diameter or refractive index.")
        shifts = []
        for sign in (-1, 1):
            varied = parameters.copy()
            if size:
                dimensions = ("core_diameters_nm", "shell_thicknesses_nm") if layered else ("particle_diameters_nm",)
                for dimension in dimensions:
                    varied[dimension] = parameters[dimension] * (1 + sign * deviation / reference)
            else:
                varied[key] = reference + sign * deviation
            shifts.append(_log_shift(changed=model(**varied).expected_coupling_values,
                                     coupling=coupling, signals=signals, independent=size))
        shared_shifts[key] = shifts
    result = _summary(inputs=inputs, shifts=shared_shifts)
    result.update(independent_population_sizes=True, shared_index_per_material=True)
    return result
