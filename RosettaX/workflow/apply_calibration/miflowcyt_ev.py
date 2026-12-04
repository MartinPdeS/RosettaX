"""Generate an editable draft keyed to the 2020 MIFlowCyt-EV framework."""

import re
from .fluorescence import FluorescenceCalibration
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# Numbering follows Table 1 of Welsh et al. (2020). The short labels are for lookup.
_CHECKLIST_ROWS = (
    ("1.1", "Preanalytical variables"),
    ("1.2", "Experimental design"),
    ("2.1", "Staining"),
    ("2.2", "Washing"),
    ("2.3", "Dilution"),
    ("3.1", "Buffer-only control"),
    ("3.2", "Buffer and reagent control"),
    ("3.3", "Unstained control"),
    ("3.4", "Isotype control"),
    ("3.5", "Single-stained control"),
    ("3.6", "Procedural control"),
    ("3.7", "Serial dilution"),
    ("3.8", "Detergent treatment"),
    ("4.1", "Acquisition trigger and threshold"),
    ("4.2", "Flow rate or volume"),
    ("4.3", "Fluorescence calibration"),
    ("4.4", "Scatter calibration"),
    ("5.1", "EV dimensions"),
    ("5.2", "EV refractive index"),
    ("5.3", "EV epitope number"),
    ("6.1", "MIFlowCyt checklist"),
    ("6.2", "Detection range"),
    ("6.3", "EV counts and concentration"),
    ("6.4", "EV brightness"),
    ("7.1", "Data sharing"),
)

_REFRACTIVE_INDEX_FIELDS = {
    "medium_refractive_index": "Medium refractive index",
    "particle_refractive_index": "Particle refractive index",
    "core_refractive_index": "Core refractive index",
    "shell_refractive_index": "Shell refractive index",
}
_INVALID_XML_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _recorded_fields(*, source: dict[str, Any], labels: dict[str, str]) -> list[str]:
    """Format the provided scalar values without introducing placeholders."""
    return [f"{label}: {value}" for key, label in labels.items() if (value := source.get(key)) is not None and value != ""]


def _build_answers(*, report_payload: dict[str, Any]) -> dict[str, list[str]]:
    """Collect calibration evidence and per-channel target models from a completed run."""
    answers: dict[str, list[str]] = {"4.3": [], "4.4": [], "5.1": []}
    details_list = report_payload["calibration_details_list"]
    saved_payloads = report_payload["saved_calibration_payloads"]
    output_channels = report_payload["result"]["output_channels"]
    target_by_channel = {application["source_channel"]: application["target_model"] for application in report_payload["request_signature"]["selected_calibrations"]}

    for index, (details, saved_payload) in enumerate(zip(details_list, saved_payloads, strict=True)):
        source_channel = details.get("source_channel")
        channel_line = f"Source channel: {source_channel}"
        # The apply service appends one resolved output name per calibration in request order.
        if len(output_channels) == len(details_list):
            channel_line += f". Exported channel: {output_channels[index]}"

        if details["calibration_type"] == "fluorescence":
            calibration = FluorescenceCalibration.from_payload(payload=saved_payload)
            if calibration.prefactor is None:
                fit = f"calibrated intensity = {calibration.slope:g} × measured intensity + ({calibration.intercept:g})"
            else:
                fit = f"calibrated intensity = {calibration.prefactor:g} × measured intensity ^ {calibration.slope:g}"
            fields = [
                channel_line,
                f"Fit: {fit}",
                *_recorded_fields(source=details, labels={"source_file": "Reference FCS"}),
                *_recorded_fields(source=details["fit_metrics"], labels={"r_squared": "R²", "point_count": "Fit points"}),
            ]
            references = [str(point["reference_value"]) for point in details["reference_points"] if point["reference_value"] is not None]
            if references:
                fields.append(f"Saved reference values: {', '.join(references)}")
            answers["4.3"].append(". ".join(fields))

        if details["calibration_type"] == "scattering" and (details["version"] or 0) >= 2:
            metadata = saved_payload.get("metadata") or {}
            standard_parameters = {**metadata, **(metadata.get("calibration_standard_parameters") or {})}
            fields = [
                channel_line,
                "Measured scatter signal was fitted to modeled detector coupling (W)",
                *_recorded_fields(
                    source=standard_parameters,
                    labels={
                        "mie_model": "Standard model",
                        "detector_configuration_preset_name": "Detector preset",
                        "wavelength_nm": "Wavelength (nm)",
                        "detector_numerical_aperture": "Detector numerical aperture",
                        "polarization_angle_degree": "Polarization angle (degrees)",
                        **_REFRACTIVE_INDEX_FIELDS,
                    },
                ),
                *_recorded_fields(
                    source=details["instrument_response"],
                    labels={
                        "model_name": "Instrument response model",
                        "slope": "Slope",
                        "intercept": "Intercept",
                        "r_squared": "R²",
                    },
                ),
            ]
            diameters = [str(diameter) for row in details["reference_table"] if (diameter := row.get("particle_diameter_nm", row.get("outer_diameter_nm"))) not in (None, "")]
            if diameters:
                fields.append(f"Standard diameters (nm): {', '.join(diameters)}")
            answers["4.4"].append(". ".join(fields))

            if target := target_by_channel.get(source_channel):
                model_fields = _recorded_fields(
                    source=target,
                    labels={
                        "mie_model": "Target model",
                        **_REFRACTIVE_INDEX_FIELDS,
                        "shell_thickness_nm": "Shell thickness (nm)",
                    },
                )
                answers["5.1"].append(
                    ". ".join(
                        [
                            channel_line,
                            "RosettaX converted estimated detector coupling to Mie-equivalent diameter (nm) using the target Mie relation",
                            *model_fields,
                        ]
                    )
                )

    return answers


def _paragraph(*, text: str, bold: bool = False) -> str:
    """Encode an editable Word paragraph, escaping text from calibration records."""
    value = escape(_INVALID_XML_CHARS.sub("", text))
    style = "<w:rPr><w:b/></w:rPr>" if bold else ""
    return f'<w:p><w:r>{style}<w:t xml:space="preserve">{value}</w:t></w:r></w:p>'


def build_draft_docx(*, report_payload: dict[str, Any], pdf_filename: str) -> bytes:
    """Return a Word checklist with answers drawn from a completed export.

    Parameters
    ----------
    report_payload : dict
        Snapshot produced by the apply report builder.
    pdf_filename : str
        Name of the supporting RosettaX PDF report.

    Returns
    -------
    bytes
        Editable Word document. Rows without recorded evidence have empty cells.
    """
    answers = _build_answers(report_payload=report_payload)
    table_rows = [f"<w:tr><w:trPr><w:tblHeader/></w:trPr><w:tc>{_paragraph(text='MIFlowCyt-EV item', bold=True)}</w:tc><w:tc>{_paragraph(text='Reporting details', bold=True)}</w:tc></w:tr>"]
    for number, label in _CHECKLIST_ROWS:
        response = "".join(_paragraph(text=line) for line in answers.get(number, [])) or "<w:p/>"
        table_rows.append(f"<w:tr><w:tc>{_paragraph(text=f'{number} {label}')}</w:tc><w:tc>{response}</w:tc></w:tr>")

    document = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        f"{_paragraph(text='MIFlowCyt-EV draft', bold=True)}"
        f"{_paragraph(text='Framework: Welsh et al. (2020), https://doi.org/10.1080/20013078.2020.1713526')}"
        f"{_paragraph(text=f'Supporting calibration report: {pdf_filename}')}"
        "<w:tbl><w:tblPr><w:tblBorders>"
        '<w:top w:val="single"/><w:left w:val="single"/><w:bottom w:val="single"/>'
        '<w:right w:val="single"/><w:insideH w:val="single"/><w:insideV w:val="single"/>'
        '</w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr>'
        '<w:tblGrid><w:gridCol w:w="2900"/><w:gridCol w:w="6100"/></w:tblGrid>'
        f"{''.join(table_rows)}</w:tbl>"
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/>'
        "</w:sectPr></w:body></w:document>"
    )

    output = BytesIO()
    with ZipFile(output, mode="w", compression=ZIP_DEFLATED) as package:
        package.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        package.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        )
        package.writestr("word/document.xml", document)

    return output.getvalue()
