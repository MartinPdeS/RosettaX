"""Propagate bead standard uncertainties through the zero-offset response fit."""

import numpy as np
from collections.abc import Callable
from typing import Any


def propagate_bead_uncertainty(
    *,
    model: Callable,
    parameters: dict[str, Any],
    coupling: np.ndarray,
    signals: np.ndarray,
    diameter_percent: float | None = None,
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
    diameter_percent
        Independent relative standard uncertainty of each population mean.
        For layered beads both dimensions scale together.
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
    if layered:
        raw["shell_refractive_index"] = shell_index_sd
    try:
        inputs = {key: float(str(value or "").strip() or 0) for key, value in raw.items()}
    except (TypeError, ValueError) as error:
        raise ValueError("Enter bead uncertainties as numbers without units or percent signs.") from error
    if not any(inputs.values()):
        return None
    if any(not np.isfinite(value) or value < 0 for value in inputs.values()):
        raise ValueError("Enter finite, nonnegative bead uncertainties.")

    # For signal = gain * coupling, the inverse slope is (C.C)/(C.signal).
    # All rows can be perturbed in two solver calls per input. For diameter,
    # refit one row at a time because population means vary independently.
    nominal = (coupling @ coupling) / (coupling @ signals)
    contributions = {}
    nonlinear = False
    for key, deviation in inputs.items():
        if not deviation:
            continue
        size = key == "diameter_percent"
        reference = 100.0 if size else parameters[key]
        if deviation >= reference:
            raise ValueError("Bead uncertainty must be smaller than the nominal diameter or refractive index.")
        shifts = []
        for sign in (-1, 1):
            varied = parameters.copy()
            if size:
                dimensions = ("core_diameters_nm", "shell_thicknesses_nm") if layered else ("particle_diameters_nm",)
                for dimension in dimensions:
                    varied[dimension] = parameters[dimension] * (1 + sign * deviation / 100)
            else:
                varied[key] = reference + sign * deviation
            changed = np.asarray(model(**varied).expected_coupling_values, dtype=float).reshape(-1)
            if changed.shape != coupling.shape or not np.isfinite(changed).all() or np.any(changed <= 0):
                raise ValueError("Check bead uncertainties. Perturbed coupling must stay positive and finite.")
            if size:
                numerator = (coupling @ coupling) + (changed - coupling) * (changed + coupling)
                denominator = (coupling @ signals) + (changed - coupling) * signals
            else:
                numerator, denominator = changed @ changed, changed @ signals
            shifts.append(np.log(numerator / denominator / nominal))
        lower, upper = shifts
        sensitivity = (upper - lower) / 2
        contributions[key] = float(np.linalg.norm(sensitivity))
        # A large even component signals curvature that a linear estimate misses.
        nonlinear |= bool(np.linalg.norm(upper + lower) > 0.2 * np.linalg.norm(upper - lower) + 1e-12)

    combined = float(np.linalg.norm(list(contributions.values())))
    if not np.isfinite(combined) or combined > 1:
        raise ValueError("The bead uncertainties are too large for a local uncertainty estimate.")
    return {
        "method": "First-order log inverse slope, symmetric one-standard-deviation refits",
        "standard_uncertainties": inputs,
        "independent_population_sizes": True,
        "shared_index_per_material": True,
        "log_slope_components": contributions,
        "log_slope_sd": combined,
        "coupling_factors_95": np.exp([-1.96 * combined, 1.96 * combined]).tolist(),
        "nonlinear": nonlinear,
    }
