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

The calibration graph shows the fitted curve, standards and the bead
uncertainty range (approximately 95%) when available. Select **Bead uncertainty**
in the legend to hide or restore the shading. Open **Graph settings and fit
details** to see the signal range, largest deviation and uncertainty breakdown.

Under **Documentation → Supported cytometers**, select a model and open
**Detector uncertainty** beside its 3D preview to review preset values and
sources. Use **Generic detector uncertainty** on the catalog page to enter
custom values for the browser tab. The saved calibration includes available
detector contributions in its combined uncertainty. The graph and breakdown
on the calibration page show only bead contributions.

Use **Show uncertainties** for independent values per row. Enter size
uncertainties in nm and refractive index uncertainties in absolute units.
Clear a value to remove it. Hiding the columns keeps the values active.

The Rosetta Mix preset and Rosetta peak scripts supply illustrative standard
uncertainties of 1.5% of each bead diameter and 0.003 in refractive index.
For a 600 nm bead the diameter entry is 9 nm. These assumptions are independent
between rows and do not represent certified values or bead population widths.
Replace them with lot-specific standard uncertainties when available, or
clear them to exclude them. The calibration records which estimates were used.

The Apogee blocker bar estimate assumes a uniform width-to-diameter ratio
from 0.04 to 0.14, based on the range recorded in the instrument catalog.
At a numerical aperture of 1.3, the standard uncertainty in projected
blocker NA is 1.3 × (0.14 − 0.04) / √12 ≈ 0.0375. This is a modeling
estimate. The calibration metadata records its source and assumption.
For a single uniform detector input, RosettaX refits at the midpoints of
20 equal intervals using at least 8,000 detector samples. It reports the
standard deviation of the log inverse slope and uses the estimated 2.5th
and 97.5th percentiles for the saved detector interval. Other inputs use local ±1σ refits.

For a zero-intercept fit, RosettaX varies each detector parameter across all
standards together, holding measured peaks fixed. It combines independent
relative contributions in quadrature, using only available inputs. The result
excludes measurement scatter. If the response is too nonlinear for the
local approximation, RosettaX withholds the affected band and the combined value.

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
