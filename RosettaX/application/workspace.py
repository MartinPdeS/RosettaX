"""Numerical adapters for the browser workspace. Files are resolved by the HTTP layer."""

import json
import logging
import math
import numpy as np
from pathlib import Path
from RosettaX.application.recording_validation import resolve_optical_settings
from RosettaX.pages.p02_fluorescence.sections.s04_calibration.services import (
    build_calibration_payload,
    build_reference_points,
)
from RosettaX.pages.p03_scattering.sections.s05_calibration.services import (
    run_scattering_calibration,
)
from RosettaX.utils.reader import FCSFile
from RosettaX.utils.service import build_calibration_record
from RosettaX.workflow.apply_calibration import (
    ApplyCalibrationRequest,
    CalibrationApplication,
    apply_calibration_to_fcs_files,
)
from RosettaX.workflow.apply_calibration.payload import decode_calibration_record
from RosettaX.workflow.apply_calibration.report import (
    build_apply_report_payload,
    build_apply_report_pdf_bytes,
)
from RosettaX.workflow.apply_calibration.scattering.models import (
    CoreShellSphereTargetModel,
    ScatteringTargetModelParameters,
    SolidSphereTargetModel,
)
from RosettaX.workflow.calibration.fluorescence import fit_log10_calibration
from RosettaX.workflow.cross_calibration import services as cross
from RosettaX.workflow.detector.configuration import (
    build_detector_preset_options,
    resolve_detector_configuration_values,
    resolve_detector_preset_wavelength_nm,
)
from RosettaX.workflow.fit_intervals import fitted_response_limits
from RosettaX.workflow.peak.adapters.fluorescence import BackEnd
from RosettaX.workflow.peak.core.detectors import (
    populate_peak_script_detector_dropdowns,
)
from RosettaX.workflow.peak.registry import get_cached_script_map
from RosettaX.workflow.peak.scripts.automatic_1d_peaks import Automatic1DPeaksProcess
from RosettaX.workflow.peak.scripts.base import filter_edge_artifact_values

logger = logging.getLogger(__name__)


def number(value, *, minimum=0, maximum=1e100):
    """Return a finite input in the permitted interval."""
    if type(value) not in (int, float) or not minimum <= value <= maximum or not math.isfinite(value):
        raise ValueError(f"Enter a number between {minimum:g} and {maximum:g}.")
    return float(value)


def detector_options(*, name: str) -> dict:
    """Resolve the geometry associated with a known instrument preset."""
    if name not in {option["value"] for option in build_detector_preset_options()}:
        raise ValueError("Select an available detector preset.")
    keys = (
        "detector_numerical_aperture",
        "detector_cache_numerical_aperture",
        "blocker_bar_numerical_aperture",
        "detector_sampling",
        "detector_phi_angle_degree",
        "detector_gamma_angle_degree",
    )
    values = resolve_detector_configuration_values(preset_name=name, **{"current_" + key: None for key in keys})
    return dict(
        zip(keys, values, strict=True), wavelength_nm=resolve_detector_preset_wavelength_nm(preset_name=name)
    )


def describe_recording(*, path: Path) -> dict:
    """Read detector labels and acquisition metadata without copying event data."""
    _, defaults = populate_peak_script_detector_dropdowns(
        uploaded_fcs_path=str(path),
        detector_dropdown_ids=[
            {"process": "Rosetta Script V1", "channel": "scattering"},
            {"process": "Rosetta Script V1", "channel": "green_fluorescence"},
        ],
        current_detector_values=[None, None],
        auto_select_rosetta_v1=True,
        logger=logger,
    )
    with FCSFile(path) as reader:
        info = reader.text["Keywords"]
        return dict(
            defaults=defaults,
            channels=reader.get_column_names(),
            events=int(info["$TOT"]),
            instrument=info.get("$CYT", ""),
            version=reader.header["FCS version"],
            keywords=info,
            detectors=reader.text["Detectors"],
        )


def analyze(*, path: Path, inputs: dict) -> dict:
    """Analyze the first requested events in a recording, preserving paired event order.

    Histogram counts and peaks use the same signal gate in arbitrary units.
    The two-dimensional preview is subsampled independently of the fit.
    """
    channel = inputs["channel"]
    other = inputs.get("other")
    limit = int(number(inputs.get("limit", 100000), minimum=1, maximum=1000000))
    with FCSFile(path) as reader:
        signal = reader.column_copy(channel, n=limit)
        paired = reader.column_copy(other, n=limit) if other else None
    positive = signal[np.isfinite(signal) & (signal > 0)]
    if not positive.size or np.ptp(positive) == 0:
        raise ValueError("Select a detector with varying positive signal.")
    bins = int(number(inputs.get("bins", 256), minimum=32, maximum=2000))
    edges = np.geomspace(positive.min(), positive.max(), bins + 1)
    counts, _ = np.histogram(positive, edges)
    centers = np.sqrt(edges[:-1] * edges[1:])
    lower, upper = inputs.get("gate") or [float(edges[0]), float(edges[-1])]
    selected = positive[(positive >= number(lower)) & (positive <= number(upper))]
    if selected.size < 2:
        raise ValueError("Widen the gate to include more events.")
    result = dict(
        counts=counts.tolist(),
        centers=centers.tolist(),
        bounds=[float(edges[0]), float(edges[-1])],
        total=len(signal),
        positive=len(positive),
        selected=len(selected),
        peaks=[],
        references=[],
    )
    if paired is not None:
        mask = np.isfinite(signal) & np.isfinite(paired)
        stride = max(1, math.ceil(mask.sum() / 50000))
        result["cloud"] = np.column_stack((signal[mask][::stride], paired[mask][::stride])).tolist()
    method = inputs.get("method")
    if method not in (None, "manual", "auto"):
        scripts = get_cached_script_map()
        script = scripts.get("Rosetta Script Mixture" if method == "mix" else method)
        if not script or not script.supports_automatic_action or inputs.get("gate"):
            raise ValueError("Select an automatic method or reset the signal interval.")
        roles = script.get_required_detector_channels()
        if len(roles) == 2 and (not other or channel == other):
            raise ValueError("Select two distinct detectors.")
        detection = script.run_automatic_action(
            backend=BackEnd(fcs_file_path=str(path)),
            detector_channels=dict(zip(roles, (channel, other), strict=False)),
            peak_count=10 if method == "mix" else int(number(inputs["count"], minimum=1, maximum=64)),
            max_events_for_analysis=limit,
            process_settings={},
        )
        if detection is None:
            raise ValueError("No peaks detected. Review the detector channels.")
        rows = detection.table_prefill_rows or []
        if rows and "measured_peak_position" in rows[0]:
            result.update(
                peaks=[row["measured_peak_position"] for row in rows],
                references=[row.get("particle_diameter_nm") for row in rows],
            )
        else:
            detected = detection.new_peak_positions or []
            result["peaks"] = [float(peak["x"] if isinstance(peak, dict) else peak) for peak in detected]
        provisional = (detection.peak_lines_payload or {}).get("rosetta_sizing", {}).get("needs_confirmation")
        if detection.warning or provisional:
            result["warning"] = detection.status
    elif inputs.get("method") == "auto":
        detector = Automatic1DPeaksProcess()
        settings = detector.resolve_settings(
            process_settings=None, peak_count=int(number(inputs["count"], minimum=1, maximum=64))
        )
        values = filter_edge_artifact_values(values=selected, remove_min=True, remove_max=True)
        peaks, _ = detector.estimate_peak_positions(values=values, settings=settings)
        result["peaks"] = [float(peak) for peak in peaks]
    if inputs.get("scattering"):
        try:
            preset = resolve_optical_settings(path=path, scatter=channel) or {}
        except ValueError:
            preset = {}
        result["optics"] = {key: value for key, value in preset.items() if key != "logger"}
    return result


def calibrate(*, path: Path, inputs: dict) -> dict:
    """Fit approved signal/reference pairs and serialize a reusable RosettaX record."""
    pairs = inputs["pairs"]
    channel = inputs["channel"]
    if channel not in describe_recording(path=path)["channels"]:
        raise ValueError("Choose a detector from the recording.")
    if not isinstance(pairs, list) or not 2 <= len(pairs) <= 128:
        raise ValueError("Include between 2 and 128 bead populations.")
    signal, reference = np.array([[number(x, minimum=1e-100), number(y, minimum=1e-100)] for x, y in pairs]).T
    if len(set(signal)) != len(signal):
        raise ValueError("Each population needs a distinct measured signal.")
    kind = inputs["kind"]
    if kind == "fluorescence":
        fit = fit_log10_calibration(intensity_au=signal, intensity_calibrated_units=reference)
        payload = build_calibration_payload(
            bead_file_path=str(path),
            detector_column=channel,
            scattering_detector_column=None,
            scattering_threshold=None,
            reference_points=build_reference_points(intensity_au=signal, intensity_calibrated_units=reference),
            fit_result=fit,
        )
    elif kind == "scattering":
        geometry = inputs["optics"]
        limits = {
            "wavelength_nm": (100, 2000),
            "medium_refractive_index": (1, 3),
            "particle_refractive_index": (1, 5),
            "detector_numerical_aperture": (0.001, 2),
            "detector_cache_numerical_aperture": (0, 2),
            "blocker_bar_numerical_aperture": (0, 2),
            "detector_phi_angle_degree": (-360, 360),
            "detector_gamma_angle_degree": (-360, 360),
            "detector_sampling": (10, 5000),
        }
        core_shell = inputs.get("model") == "shell"
        if core_shell:
            del limits["particle_refractive_index"]
        options = {key: number(geometry[key], minimum=low, maximum=high) for key, (low, high) in limits.items()}
        options["detector_sampling"] = int(options["detector_sampling"])
        rows = [
            dict(measured_peak_position=float(x), particle_diameter_nm=number(float(y), minimum=1, maximum=10000))
            for x, y in zip(signal, reference, strict=True)
        ]
        name = inputs.get("preset") or "Generic detector"
        if name != "Generic detector":
            geometry_settings = detector_options(name=name)
            if any(value is not None and options[key] != value for key, value in geometry_settings.items()):
                raise ValueError("Use the generic detector to edit the preset geometry.")
        if core_shell:
            options["particle_refractive_index"] = None
            thickness = number(geometry["thickness"], maximum=1000)
            for row in rows:
                row["core_diameter_nm"] = row.pop("particle_diameter_nm") - 2 * thickness
                if row["core_diameter_nm"] <= 0:
                    raise ValueError("The outer diameter must exceed twice the shell thickness.")
                row["shell_thickness_nm"] = thickness
        calculation = run_scattering_calibration(
            uploaded_fcs_path=str(path),
            detector_column=channel,
            bead_table_data=rows,
            detector_configuration_preset=name,
            mie_model="Core/Shell Sphere" if core_shell else "Solid Sphere",
            core_refractive_index=number(geometry["core"], minimum=1, maximum=5) if core_shell else None,
            shell_refractive_index=number(geometry["shell"], minimum=1, maximum=5) if core_shell else None,
            simulated_curve_point_count=100,
            force_zero_intercept=bool(inputs.get("zero", True)),
            logger=logger,
            **options,
        )
        payload = calculation.calibration_store
        if not isinstance(payload, dict):
            raise ValueError("Scattering fit failed. Check diameters, refractive indices and detector geometry.")
    else:
        raise ValueError("Choose fluorescence or scattering.")
    payload["applied_output_channel_name"] = str(inputs["output"]).strip()
    if not payload["applied_output_channel_name"]:
        raise ValueError("Enter an output channel name.")
    if inputs.get("gate"):
        lower, upper = inputs["gate"]
        if not number(lower) <= min(signal) <= max(signal) <= number(upper):
            raise ValueError("Measured signals must be inside the reviewed interval.")
    payload["peak_review"] = dict(
        signal_interval_au=inputs.get("gate"),
        method=inputs.get("method"),
        event_limit=inputs.get("limit"),
        excluded_pairs=inputs.get("excluded", []),
    )
    return build_calibration_record(name=str(inputs["name"]), payload=payload, calibration_kind=kind)


def read_records(*, records: list) -> list:
    """Validate downloaded calibration envelopes before transfer or application."""
    if not isinstance(records, list) or not 1 <= len(records) <= 64:
        raise ValueError("Choose calibration JSON files.")
    return [
        dict(
            filename=Path(item["filename"]).name,
            payload=decode_calibration_record(
                content=json.dumps(item["record"], allow_nan=False),
                require_schema=True,
            ),
        )
        for item in records
    ]


def transfer(*, records: list, name: str) -> dict:
    """Pair primary and routine bead calibrations using the established transfer model."""
    primary, secondary = [
        cross.build_calibration_summary(filename=item["filename"], calibration_payload=item["payload"])
        for item in read_records(records=records)
    ]
    result = cross.build_cross_calibration_result(primary_summary=primary, secondary_summary=secondary)
    return cross.build_export_payload(result=result.to_dict(), export_name=name)


def apply_records(*, paths: list[Path], inputs: dict) -> tuple:
    """Return the existing FCS or ZIP export and its corresponding PDF report."""
    applications = []
    summaries = []
    for item in read_records(records=inputs["records"]):
        payload = item["payload"]
        target = None
        if payload["calibration_type"] == "scattering":
            model = inputs["target"]
            lower = number(model["min"], minimum=1, maximum=10000)
            upper = number(model["max"], minimum=lower, maximum=10000)
            if upper <= lower:
                raise ValueError("Increase the maximum diameter.")
            medium = number(model["medium"], minimum=1, maximum=3)
            if model.get("model") == "shell":
                thickness = number(model["thickness"], maximum=1000)
                if lower <= 2 * thickness:
                    raise ValueError("The minimum outer diameter must exceed twice the shell thickness.")
                particle = CoreShellSphereTargetModel(
                    medium_refractive_index=medium,
                    core_refractive_index=number(model["core"], minimum=1, maximum=5),
                    shell_refractive_index=number(model["shell"], minimum=1, maximum=5),
                    shell_thickness_nm=thickness,
                    core_diameter_min_nm=lower - 2 * thickness,
                    core_diameter_max_nm=upper - 2 * thickness,
                    core_diameter_count=200,
                )
            else:
                particle = SolidSphereTargetModel(
                    medium_refractive_index=medium,
                    particle_refractive_index=number(model["particle"], minimum=1, maximum=5),
                    particle_diameter_min_nm=lower,
                    particle_diameter_max_nm=upper,
                    particle_diameter_count=200,
                )
            target = ScatteringTargetModelParameters(target_model=particle)
        elif payload["calibration_type"] != "fluorescence":
            raise ValueError("Choose a fluorescence or scattering calibration.")
        applications.append(
            CalibrationApplication(
                selected_calibration=item["filename"],
                calibration_payload=payload,
                scattering_target_model_parameters=target,
            )
        )
        summaries.append(cross.build_calibration_summary(filename=item["filename"], calibration_payload=payload))
    application = ApplyCalibrationRequest(
        uploaded_fcs_paths=[str(path) for path in paths],
        export_columns=inputs["columns"],
        calibrations=applications,
    )
    result = apply_calibration_to_fcs_files(request=application)
    try:
        report = build_apply_report_payload(request=application, result=result, calibration_summary=summaries)
        pdf = build_apply_report_pdf_bytes(report_payload=report)
    except Exception:
        logger.exception("Could not produce the calibration report")
        pdf = None
    return result, pdf


def diagnostics(*, record: dict) -> dict:
    """Return observed points, residuals and mean-response limits in regression coordinates.

    Fluorescence and transfer use log10 coordinates. The scattering response
    is fitted in signal space against modeled coupling, then inverted for use.
    """
    payload = record["payload"]
    kind = payload["calibration_type"]
    constrained = False
    if kind == "scattering":
        response = payload["instrument_response"]
        slope = 1 / response["slope"]
        intercept = -response["intercept"] / response["slope"]
        constrained = response["force_zero_intercept"]
        points = np.array(
            [[row["expected_coupling"], row["measured_peak_position"]] for row in payload["reference_table"]],
            dtype=float,
        )
        score = response["r_squared"]
        labels = ["Optical coupling (W)", "Detector signal (a.u.)"]
    elif kind == "fluorescence":
        points = np.log10([[row["measured_value"], row["reference_value"]] for row in payload["reference_points"]])
        slope, intercept = payload["parameters"]["slope"], payload["parameters"]["intercept"]
        score = payload["fit_metrics"]["r_squared"]
        labels = ["log₁₀ signal (a.u.)", "log₁₀ reference (MESF)"]
    else:
        points = np.log10([[row["x_value"], row["y_value"]] for row in payload["points"]])
        slope, intercept, score = payload["slope"], payload["intercept"], payload["r_squared"]
        labels = ["log₁₀ " + payload["x_axis_label"], "log₁₀ " + payload["y_axis_label"]]
    measured, targets = points.T
    residuals = targets - (slope * measured + intercept)
    intervals = None
    try:
        _, lower, upper = fitted_response_limits(
            measured=measured,
            targets=targets,
            query=measured,
            slope=slope,
            intercept=intercept,
            constrained=constrained,
        )
        if np.isfinite([lower, upper]).all():
            intervals = np.column_stack((lower, upper)).tolist()
    except (ValueError, ArithmeticError):
        pass
    return dict(
        record=record,
        points=points.tolist(),
        labels=labels,
        slope=slope,
        intercept=intercept,
        score=score,
        residuals=residuals.tolist(),
        intervals=intervals,
    )
