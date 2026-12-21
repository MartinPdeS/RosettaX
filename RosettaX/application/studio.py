"""Browser-native calibration views and their stateless fitting API."""

import numpy as np
from flask import Blueprint, jsonify, render_template, request
from RosettaX.pages.p02_fluorescence.ids import Ids
from RosettaX.utils.upload_limits import format_upload_size, get_file_upload_limit
from RosettaX.workflow.calibration.fluorescence import fit_log10_calibration

studio = Blueprint("studio", __name__, template_folder="templates")


@studio.get("/studio/fluorescence")
def fluorescence_workspace():
    """Serve the standalone editor without loading Dash or Plotly."""
    json_limit = get_file_upload_limit(extension=".json")
    return render_template(
        "fit.html",
        json_limit=json_limit,
        json_limit_label=format_upload_size(json_limit),
        calibration_store=Ids.Calibration.calibration_store,
    )


@studio.post("/api/studio/fluorescence")
def fit_fluorescence():
    """Fit 2–128 positive [signal in a.u., reference intensity] pairs."""
    if request.content_length is None or request.content_length > 16384:
        return jsonify(error="Send at most 16 KiB of paired intensities."), 413
    pairs = request.get_json(silent=True)
    if not isinstance(pairs, list) or not 2 <= len(pairs) <= 128 or any(
        not isinstance(pair, list) or len(pair) != 2
        or any(type(value) not in (int, float) or not 0 < value <= np.finfo(float).max for value in pair)
        for pair in pairs
    ):
        return jsonify(error="Enter 2–128 positive, finite intensity pairs."), 400
    measured, reference = np.asarray(pairs, dtype=float).T
    if np.ptp(np.log10(measured)) < 1e-10 or np.ptp(np.log10(reference)) < 1e-10:
        return jsonify(error="Both columns need distinct values."), 400
    try:
        with np.errstate(over="raise", invalid="raise"):
            fit = fit_log10_calibration(intensity_au=measured, intensity_calibrated_units=reference)
    except (ValueError, ArithmeticError, np.linalg.LinAlgError):
        return jsonify(error="Unable to resolve this fit. Check the intensity range."), 400
    if not np.isfinite([fit.slope, fit.intercept, fit.r_squared, fit.prefactor]).all() or fit.prefactor <= 0:
        return jsonify(error="Fit outside the supported numeric range."), 400
    return jsonify(slope=fit.slope, intercept=fit.intercept, r_squared=fit.r_squared)
