Scattering workflow
===================

Use the scattering workflow when the calibration depends on an optical model
rather than only on assigned reference intensities.


What is modeled
---------------

RosettaX models scattering standards with PyMieSim using a Gaussian source and a
photodiode detector configuration. The core optical inputs are:

* wavelength
* medium refractive index
* particle refractive index, or core/shell refractive indices
* detector numerical aperture
* detector cache numerical aperture
* blocker-bar numerical aperture
* detector phi angle
* detector gamma angle
* detector sampling

Detector presets can also contribute angular weights and effective geometry
corrections before the coupling values are computed.


Supported cytometer presets
---------------------------

See :doc:`systems` for the cytometers covered by Rosetta validation and their
available geometry previews.

The **Upload bead FCS** card shows the cytometer identified from the recording.
A match fills in **Brand** and **Model** in **Compute coupling**, where you can
review or change them. If the card says **System not recognized**, select a
preset manually in **Compute coupling**.

Choose the **Detector** or select **Auto-detect** after choosing a scatter
channel in **Detect peaks**.
To inspect the optics, open **Documentation → Supported cytometers & 3D geometry**
and select your model. Choose a preset under **3D detector geometry**.
Drag to rotate and scroll to zoom. This selection leaves your calibration settings unchanged.

If your company would like RosettaX to support another cytometer, contact the
maintainer with an example FCS file, the detector naming you want recognized,
and any public optical-geometry documentation that should inform the preset.




How the calibration-standard relation is built
----------------------------------------------

RosettaX parses the calibration-standard table, keeps only rows with finite
diameter and measured-peak values, computes modeled coupling for those standard
particles, and then fits the measured peaks against those theoretical coupling
values.

The scattering workflow fixes the intercept at zero and fits the gain
:math:`g` in detector units per watt.

.. math::

    \mathrm{measured\ peak} = g \cdot \mathrm{modeled\ coupling}

RosettaX stores the inverse gain, zero intercept and signal :math:`R^2`
in the ``instrument_response`` block.


Material refractive indices
---------------------------

Material presets such as water, PBS, polystyrene, silica, PMMA, and lipid-like
media are resolved through the packaged Sellmeier bank at the selected
wavelength. Numeric presets remain numeric. This means the refractive indices
used for the fit can change with wavelength and are not treated as hard-coded
constants.


Saved payload
-------------

The scattering payload preserves both the fit and the modeled standard context:

* source channel and output quantity
* instrument-response fit parameters
* the calibration-standard Mie relation
* the reference table used for fitting
* metadata needed to reconstruct the optical assumptions later

That payload is what allows RosettaX to apply a scatter calibration later by
first converting measured peak to estimated coupling and then converting that
coupling onto a target Mie relation.

See :ref:`scattering-validation-results` for the measured peak counts and calibration fits.
