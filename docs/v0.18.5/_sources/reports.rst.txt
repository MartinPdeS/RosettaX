Reports and export provenance
=============================

RosettaX now treats the PDF report as part of the export artifact rather than a
separate convenience feature. The report is generated from the apply workflow
and records what happened during that specific export run.


What the PDF is for
-------------------

The report answers a different question than the saved calibration JSON.

The JSON answers: what calibration relation was saved?

The PDF answers: what happened when that calibration was applied to this set of
files?


What is included in the report
------------------------------

The apply report can include:

* the selected calibration name and calibration type
* uploaded source file names
* output channels and extra exported columns
* warnings emitted during apply
* a calibration evidence summary with recorded peak counts, measured reference
  ranges, and saved R-squared values
* selected metadata copied from the saved calibration payload
* tables that summarize calibration context and apply choices
* plots or thumbnails from the calibration/apply result when available

This makes the PDF a provenance surface, not just a screenshot replacement.

Warnings appear before the run details. A completed export does not establish
scientific acceptance: the evidence summary describes the saved fit without
inferring validity or output uncertainty. Scattering charts show the fitted
instrument response when expected coupling values are recorded; otherwise they
show standard observations without a fitted line.

Changing saved calibration contents or an individual target model invalidates
the previous report in the apply workflow.


Generate an example
-------------------

From an installed repository checkout, generate a synthetic fluorescence report:

.. code-block:: console

   python tools/generate_example_report.py --output example_report.pdf

The example uses the production PDF composer and is explicitly labelled as
synthetic. It includes a fitted calibration chart, reference table, evidence
summary, and export context; no experimental FCS files are processed.


How ZIP exports are handled
---------------------------

When RosettaX exports multiple calibrated FCS files as a ZIP bundle, the PDF is
embedded into that ZIP alongside the calibrated files. This keeps the report and
the generated artifacts together.

That bundling matters because apply warnings, selected output columns, and the
identity of the calibration are all part of the interpretation of the export.


How to read the JSON and PDF together
-------------------------------------

Use the calibration JSON when you need to inspect the underlying fitted model.

Use the PDF when you need to audit one export run or understand what was
produced for a collaborator.

If the JSON and PDF tell inconsistent stories, treat that as a documentation
problem and review the calibration before relying on the export.

Event coverage and fit uncertainty
----------------------------------

For each file and output, the PDF counts original detector signals below,
within and above the paired standards. Both endpoints count as within.
Nonfinite signals are separate. An unknown range is shown as n/a.
Unassigned populations cannot extend the range. Coverage alone cannot
verify a peak assignment or rule out saturation.

The fitted response table compares the fitted mean with each standard.
The pointwise 95% Student t limits describe the geometric mean for log
fluorescence at fixed signal or the mean signal for new scattering fits
at fixed coupling. Both models assume independent Gaussian residuals
with equal variance in fit space.
They exclude individual event noise, reference uncertainty, optical model
uncertainty and systematic bias. They are conditional on the assigned peaks.
A perfect fit cannot establish zero measurement uncertainty.

To evaluate the same limits at individual detector signals, use the inner
calibration payload and a NumPy array of signals in detector units.

.. code-block:: python

    from RosettaX.workflow.apply_calibration.quality import response_interval, diameter_interval

    fitted, lower, upper = response_interval(payload=payload, signals=signals)

    # For scattering, supply the original target MieRelation.
    diameter_nm, low_nm, high_nm = diameter_interval(
        payload=scattering_payload, signals=signals, target=target_relation,
    )

The functions return NaN outside the paired range. Diameter limits require
both coupling limits to lie on the original strictly monotonic target curve.
A missing or inconsistent fit, unresolved residual variance, or ambiguous
target raises ValueError. These checks leave the exported FCS values unchanged.

Reading error bars
------------------

New scattering calibrations fit measured signal against fixed modeled coupling.
Horizontal bars and the shaded band show pointwise 95% Student t confidence
limits for the mean signal, assuming independent normal signal errors with
constant variance. These limits exclude peak-specific measurement uncertainty
and optical input tolerances. The PDF shows horizontal bars at the standards.
The saved slope and intercept convert signal back to watts. Signal R² measures
fit quality before inversion. Diameter limits use the inverted confidence
band when bounded and supported by the target relation. Older calibrations
retain their original coupling regression and vertical PDF intervals.

Vertical bars on fluorescence and cross-calibration
plots show the pointwise 95% confidence interval for the fitted response
at each standard. Hover to read both endpoints. The PDF uses the same
limits for saved calibration fits. Fluorescence fit coordinates are in
log10 units. Cross-calibration converts each endpoint back to the original
units, so the two arms can differ in length. On logarithmic signal axes,
switch to linear scale to inspect intervals that reach or cross zero.
Missing bars can indicate insufficient standards or unresolved residual
scatter. The bars exclude individual event variability.
