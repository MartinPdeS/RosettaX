Apply-calibration workflow
==========================

Use the apply workflow to add calibrated outputs to one or more experimental
FCS files using an existing saved calibration. In **Select calibration**, upload
the calibration JSON and confirm its source channel. In **Input files and
preview**, upload the FCS files. For scattering, choose a **Model preset** above
the histogram, or select **Custom** to edit the particle model and inspect its
Mie relation.


Request validation
------------------

RosettaX does not apply a calibration unless the request is structurally valid.
Before computation begins it checks that:

* at least one FCS file was uploaded
* a calibration was selected
* the selected calibration includes a non-empty payload
* the payload resolves to a source channel

If any of those checks fail, the workflow stops before file export.


Calibration-type specific checks
--------------------------------

Fluorescence apply is comparatively direct because the saved payload already
contains the empirical transformation.

Scattering apply requires additional target-model information. RosettaX checks
that target parameters are present for scattering payloads and validates the
requested target model before inversion is attempted. That includes diameter
range parsing and refractive-index validation for solid-sphere or core/shell
targets.


Monotonicity guardrails for scattering
--------------------------------------

Scattering apply converts measured values to estimated coupling and then to
equivalent diameter through a target Mie relation. That second step only has a
single-valued inverse on monotonic intervals.

RosettaX therefore checks whether the full target relation is strictly
monotonic. If it is not, the workflow automatically selects the left-most
monotonic branch and extends it with a monotonic approximation across the
selected range. It reports this choice and counts events that require linear
extrapolation beyond the resolved coupling range. The export still succeeds, but the report
and result payload make it clear that branch selection happened.


Outputs and provenance
----------------------

Before writing files, RosettaX also normalizes the requested export columns so
the output artifact is consistent. The final export can include calibrated FCS
files, extra selected columns, warnings, and a PDF report. When the export is a
ZIP bundle, the PDF is placed inside that ZIP so the provenance stays attached
to the calibrated files.

RosettaX shows a status below the buttons while it prepares a download. Open
**Export details** to inspect the calibration files, their source and output
channels, and any warnings.

After a successful export, select **Download MIFlowCyt-EV draft** next to
**Download report (PDF)**. The editable Word document uses the numbered
components of the 2020 MIFlowCyt-EV framework. It fills rows 4.3 and 4.4 when
the corresponding calibration was applied and includes the diameter conversion
method in row 5.1 when applicable. Other rows are blank. Use the accompanying
PDF for the calibration plots and run details.
