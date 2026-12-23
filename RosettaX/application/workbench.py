"""Flask routes for native RosettaX workspaces."""

import json
import logging
from flask import Blueprint, current_app, jsonify, redirect, render_template, request
from pathlib import Path
from RosettaX import __version__
from RosettaX.application import gating, workspace
from RosettaX.application.access import can_edit_settings
from RosettaX.application.callbacks import record_request_page_visit
from RosettaX.pages.p00_sidebar.main import NAVIGATION_ICONS
from RosettaX.pages.p07_documentation.guides import GUIDES
from RosettaX.pages.p07_documentation.validation import recording_rows
from RosettaX.pages.p21_fcs_slicer.services import (
    build_sliced_export_filename,
    build_sliced_fcs_bytes,
)
from RosettaX.pages.p24_fcs_merge.services import (
    build_merged_export_filename,
    build_merged_fcs_bytes,
)
from RosettaX.utils import usage_metrics
from RosettaX.utils.browser_profiles import BrowserProfileLibrary
from RosettaX.utils.calibrated_downloads import stage_calibrated_download
from RosettaX.utils.streamed_uploads import (
    DEFAULT_STREAMED_UPLOAD_DIRECTORY,
    resolve_streamed_upload,
)
from RosettaX.utils.upload_limits import format_upload_size, get_file_upload_limit
from RosettaX.workflow.detector.configuration import build_detector_preset_options
from RosettaX.workflow.validation_recordings import (
    SAMPLE_CATEGORIES,
    SAMPLE_DIRECTORY,
    SAMPLE_FILES_BASE_URL,
    sample_groups,
    load_sample_metadata,
    validation_case_slug,
)
from tempfile import TemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile
from urllib.parse import urlencode

logger = logging.getLogger(__name__)
workbench = Blueprint("workbench", __name__, template_folder="templates")
GROUPS = {
    "Calibration": {
        "fluorescence": "Fluorescence",
        "scattering": "Scattering",
        "cross-calibration": "Cross-calibration",
        "calibrate": "Apply calibration",
    },
    "FCS tools": {
        "fcs-inspector": "FCS Inspector",
        "visualization": "Visualize data",
        "fcs-gating": "Gating",
        "fcs-slicer": "Slice FCS files",
        "fcs-merge": "Merge FCS files",
    },
    "Learn": {
        "sample-files": "Sample files",
        "tutorials": "Tutorials",
        "documentation": "Documentation",
        "help": "Help",
    },
}
TITLES = {key: title for group in GROUPS.values() for key, title in group.items()}
TITLES.update(
    {
        "": "Home",
        "settings": "Settings",
        "fluorescence": "Fluorescence calibration",
        "scattering": "Scattering calibration",
        "citation": "Cite RosettaX",
    }
)
SAMPLES = load_sample_metadata()
LADDERS = [
    json.loads(path.read_text(encoding="utf-8"))
    for path in sorted((SAMPLE_DIRECTORY.parent / "fluorescence_reference_presets").glob("*.json"))
]


@workbench.before_app_request
def show_workspace():
    """Keep calibration and profile editing in the full card-based workflows."""
    page = request.path[1:]
    if page in GROUPS["Calibration"] or page == "settings":
        if request.method == "GET" and ("advanced" in request.args or "recent" in request.args):
            query = urlencode([(key, value) for key, value in request.args.items(multi=True) if key not in {"advanced", "recent"}])
            return redirect(request.path + ("?" + query if query else ""))
        return None
    guide = GUIDES.get(page.removeprefix("documentation/")) if page.startswith("documentation/") else None
    validation = (
        page.removeprefix("documentation/validation/") if page.startswith("documentation/validation/") else None
    )
    if validation not in ("scattering", "fluorescence"):
        validation = None
    if (
        request.method != "GET"
        or (page not in TITLES and not guide and not validation)
        or "advanced" in request.args
    ):
        return None
    record_request_page_visit(request.path)
    visits = None
    if not page:
        try:
            visits = f"{usage_metrics.record_home_page_visit().home_page_visit_count:,}"
        except OSError:
            logger.warning("Home metrics unavailable.")
    title = guide.title if guide else f"{validation.title()} validation" if validation else TITLES[page]
    rows = recording_rows(workflow=validation) if validation else []
    json_limit = get_file_upload_limit(extension=".json")
    return render_template(
        "workbench.html",
        json_limit=json_limit,
        json_limit_label=format_upload_size(json_limit),
        page=page,
        title=title,
        guide=guide,
        guides=GUIDES,
        rows=rows,
        validation=validation,
        slug=validation_case_slug,
        presets=build_detector_preset_options() if page == "scattering" else [],
        version=__version__,
        visits=visits,
        groups=GROUPS,
        icons=NAVIGATION_ICONS,
        settings=can_edit_settings(),
        ladders=LADDERS,
        profiles=BrowserProfileLibrary.from_seed_data().to_dict(),
        sample_categories=SAMPLE_CATEGORIES,
        sample_groups=sample_groups(metadata=SAMPLES) if page == "sample-files" else {},
        samples=SAMPLES,
        sample_directory=SAMPLE_DIRECTORY,
        sample_base_url=SAMPLE_FILES_BASE_URL,
        format_size=format_upload_size,
    )


@workbench.post("/api/workspace/<action>")
def execute(action: str):
    """Run a bounded analysis or file operation on staged FCS tokens."""
    if request.content_length is None or request.content_length > 8_000_000:
        return jsonify(error="The combined calibration data exceed 8 MB."), 413
    inputs = request.get_json(silent=True)
    if not isinstance(inputs, dict):
        return jsonify(error="Expected a workspace request."), 400
    try:
        if action == "preset":
            return jsonify(workspace.detector_options(name=inputs["name"]))
        if action == "transfer":
            return jsonify(
                workspace.diagnostics(record=workspace.transfer(records=inputs["records"], name=inputs["name"]))
            )
        tokens = inputs["tokens"]
        if not isinstance(tokens, list) or not 1 <= len(tokens) <= 100:
            raise ValueError("Choose between 1 and 100 recordings.")
        paths = []
        for token in tokens:
            uploaded = resolve_streamed_upload(
                token,
                staging_directory=Path(
                    current_app.config.get("ROSETTAX_STREAMED_UPLOAD_DIRECTORY", DEFAULT_STREAMED_UPLOAD_DIRECTORY)
                ),
            )
            if uploaded.file_path.suffix.lower() != ".fcs":
                raise ValueError("Choose an FCS recording.")
            paths.append(uploaded.file_path)
        path = paths[0]
        if action == "inspect":
            return jsonify(workspace.describe_recording(path=path))
        if action == "analyze":
            return jsonify(workspace.analyze(path=path, inputs=inputs))
        if action == "fit":
            return jsonify(workspace.diagnostics(record=workspace.calibrate(path=path, inputs=inputs)))
        files = []
        warnings = []
        if action == "gate-inspect":
            return jsonify(gating.describe_batch(paths=paths))
        if action == "gate-archive":
            name = "gated-recordings.zip"
            with TemporaryFile() as output:
                gating.write_gate_archive(paths=paths, gate=inputs["gate"], output=output)
                identifier = stage_calibrated_download(payload=output, filename=name)
            return jsonify(downloads=[dict(name=name, href=f"/api/calibrated-downloads/{identifier}")])
        if action in ("gate", "gate-count", "gate-export"):
            if len(paths) != 1:
                raise ValueError("Choose one FCS recording.")
            if action != "gate-export":
                return jsonify(gating.gate_recording(path=path, gate=inputs["gate"], counts_only=action == "gate-count"))
            payload = gating.gate_recording(path=path, gate=inputs["gate"], export=True)
            files.append((f"{path.stem}-gated.fcs", payload))
        elif action == "slice":
            used_names = set()
            for item in paths:
                payload = build_sliced_fcs_bytes(
                    input_path=item, selected_channels=inputs["columns"], drop_spillover=bool(inputs.get("drop"))
                )
                original = Path(build_sliced_export_filename(item.name))
                name = original.name
                suffix = 2
                while name.casefold() in used_names:
                    name = f"{original.stem}_{suffix}{original.suffix}"
                    suffix += 1
                used_names.add(name.casefold())
                files.append((name, payload))
        elif action == "merge":
            files.append((build_merged_export_filename(path.name), build_merged_fcs_bytes(file_paths=paths)))
        elif action == "apply":
            result, pdf = workspace.apply_records(paths=paths, inputs=inputs)
            files.append((result.download_filename, result.payload_bytes))
            try:
                usage_metrics.record_apply_button_click()
                usage_metrics.record_calibrated_files(file_count=result.file_count)
            except Exception:
                logger.warning("Could not update usage counters.")
            warnings.extend(result.warnings)
            if pdf:
                files.append(("calibration-report.pdf", pdf))
            else:
                warnings.append("Report generation failed. The calibrated data are still available.")
        else:
            return jsonify(error="Unknown workspace operation."), 404
        downloads = []
        if action == "slice" and len(files) > 1:
            name = "rosettax_sliced_fcs_files.zip"
            with TemporaryFile() as output:
                with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
                    for member, payload in files:
                        archive.writestr(member, payload)
                output.seek(0)
                identifier = stage_calibrated_download(payload=output, filename=name)
            downloads.append(dict(name=name, href=f"/api/calibrated-downloads/{identifier}"))
        for name, payload in files:
            identifier = stage_calibrated_download(payload=payload, filename=name)
            downloads.append(dict(name=name, href=f"/api/calibrated-downloads/{identifier}"))
        return jsonify(downloads=downloads, warnings=warnings)
    except ValueError as error:
        message = str(error)
        if str(Path.home()) in message or "Traceback" in message:
            message = "Check your files and calibration parameters."
        return jsonify(error=message[:480]), 400
    except (TypeError, KeyError, IndexError, ArithmeticError, AttributeError):
        return jsonify(error="Check the channels, file format and numeric fields."), 400
    except Exception:
        logger.exception("Workspace operation failed: %s", action)
        return jsonify(error="Could not process this recording. Check its format and the chosen detectors."), 422
