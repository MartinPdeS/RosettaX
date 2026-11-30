Calibration validation
======================

How many bead populations did RosettaX find, and how well did their assigned
values fit the calibration curve? The tables below give the outcome for each
recording and detector. Each documentation build reads the published validation
reports and uses their measured results to draw the figures.

.. _fluorescence-validation-results:

Fluorescence calibration
------------------------

Automatic 1D searches up to 100,000 events and uses the workbook's expected
visible peak count as its upper limit. **Found / expected** counts detected
populations before workbook exclusions. **Peaks fitted** counts the populations
actually used to fit MESF against fluorescence signal in log space.

A high fitted R² can accompany a wrong peak assignment. RosettaX also compares
the fitted line with the independent MESF workbook over the reference range.
The provisional limits are 0.10 log10(MESF) in line difference and 0.02 in R²
difference. Repeated workbook brightness values leave the assignment under review.

The circles show fitted bead populations. The solid teal line shows the
RosettaX fit reconstructed from the reported peak positions, and the dashed
orange line shows the workbook regression expressed in the same direction.
Both axes are logarithmic. The table gives the R² from the original fit, before
rounding the peak positions for publication.

.. figure:: _generated/validation/fluorescence-apogee.png
   :alt: Apogee measured peaks and workbook calibration lines by recording and fluorescence detector.

   Apogee A-60. The APC MESF 01 and 02 recordings illustrate how recovering
   the same number of peaks can yield different agreement with the workbook.

.. figure:: _generated/validation/fluorescence-bd.png
   :alt: BD FACSCanto fluorescence calibration curves for APC, FITC and PE.

   BD FACSCanto. Each panel shows a different bead recording and detector.

.. figure:: _generated/validation/fluorescence-cytek.png
   :alt: Cytek Northern Lights fluorescence calibration curves and channels awaiting reference review.

   Cytek Northern Lights. Panels marked for review retain the peak count
   even when the workbook leaves the reference assignment unresolved.

.. csv-table:: Fluorescence results by recording and detector
   :file: _generated/validation/fluorescence.csv
   :header-rows: 1
   :class: validation-results

.. _scattering-validation-results:

Scattering calibration
----------------------

The Rosetta bead workflow detects scatter peaks and assigns reference
diameters in nanometres. A question mark in the table denotes a detected
population with no assigned diameter. R² describes the scattering calibration
fit for the assigned sizes. The notes distinguish an unresolved assignment
from a recording without an optical preset.

.. figure:: _generated/validation/scattering.png
   :alt: Counts of detected and assigned scatter peaks alongside calibration R-squared for each recording.

   The full bar gives the detected peak count. Its dark segment counts
   assigned diameters. Each dot shows one fitted R². Recordings without a fit
   retain their own row.

.. csv-table:: Scattering results by recording
   :file: _generated/validation/scattering.csv
   :header-rows: 1
   :class: validation-results

Reproduce the results
---------------------

From a RosettaX source checkout with the test dependencies installed, run::

    python tools/scan_fcs.py check-all --workflow fluorescence --markdown FLUORESCENCE_VALIDATION.md
    python tools/scan_fcs.py check-all --markdown VALIDATION.md

Each command writes its report even when a scientific comparison fails.
The repository also provides the
`fluorescence report <https://github.com/MartinPdeS/RosettaX/blob/master/FLUORESCENCE_VALIDATION.md>`_
and `scattering report <https://github.com/MartinPdeS/RosettaX/blob/master/VALIDATION.md>`_.
