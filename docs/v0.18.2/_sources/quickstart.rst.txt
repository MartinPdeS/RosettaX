Quick start
===========

Open RosettaX or follow :doc:`installation` to run a local copy. To practice,
open **Sample files** and download a bead recording for your workflow.

Using the workspace
-------------------

Open **Tutorials** for a guided example. Select a numbered card to inspect
or revise a step. For scattering, open **Compute coupling** and use **Setup**
to choose the brand, model and detector. Verify any automatically detected
settings and review the bead table before computing coupling. Open **Results**
to inspect the relationship between diameter, coupling and measured signal.

Choose the right workflow
-------------------------

* **Known fluorescence values** — :doc:`workflows/fluorescence` maps detector
  intensity to the scale on the bead lot sheet, such as MESF.
* **Known bead sizes** — :doc:`workflows/scattering` fits instrument response
  to modeled light collection for a specific detector.
* **Saved calibration JSON** — go directly to :doc:`workflows/apply` to convert
  experimental FCS files.

Recommended order of work
-------------------------

#. Upload the bead FCS file. Check the detected instrument and choose the
   channel used for your samples.
#. :doc:`Inspect the peak assignments <workflows/peak_identification>`.
   Confirm that each measured peak represents the intended bead population.
#. For fluorescence, pair each peak with its reference value. For scattering,
   check the :doc:`detector preset <workflows/systems>`, bead diameters and
   refractive indices. Select **Compute coupling**, then open **Results**.
#. Create the calibration. Review the fit and investigate any outlying
   standards before saving the JSON. A high fit score alone cannot verify
   the assignments.
#. Apply the saved calibration to a sample. Inspect the new channels and
   keep the :doc:`export report <reports>` with the calibrated files.

If a population is missing or a result looks unexpected, see
:doc:`troubleshooting`. For the location of file tools, see :doc:`interface`.

Worked examples
---------------

The application is the normal place to create and save a calibration. The
examples below are deliberately small, reproducible views of the calculations
behind the two fits. They use the same fitting functions as the application, so
their displayed coefficients follow the same rules as RosettaX:

* :doc:`gallery/fluorescence_calibration` shows a log-log fluorescence fit and
  the equivalent power-law relation.
* :doc:`gallery/scattering_instrument_response` shows a zero-intercept
  scattering instrument-response fit against modeled coupling values.

Use the numbers in an example to understand the fit; do not copy them into a
calibration record. Your saved calibration must be based on your bead file,
detector channel, and approved reference table.


What to inspect before saving
-----------------------------

Before saving a calibration, confirm all of the following:

* the source channel is the detector you actually intend to calibrate
* the measured peaks correspond to the expected bead populations
* the calibration table pairs the right measured values with the right references
* the fitted relation is scientifically plausible, not just numerically tidy
* the metadata is specific enough that another person could interpret the JSON later
* the save checklist reports that the calibration, name, and output channel are ready

RosettaX keeps the workflow progress visible at the top of the calibration page.
It marks completed steps, identifies the current step, and shows later steps as
blocked until their prerequisites are complete.


What to inspect before applying
-------------------------------

Before exporting calibrated files, confirm all of the following:

* the selected calibration matches the intended detector and quantity
* the uploaded experimental files belong to the same interpretation context as the saved calibration
* any scattering target-model settings are still appropriate
* the exported channels and extra columns are intentional

Deployment
----------

See :doc:`installation` for local releases, Docker and hosted deployments.
