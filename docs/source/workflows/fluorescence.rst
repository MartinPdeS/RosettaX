Fluorescence workflow
=====================

Use the fluorescence workflow when you have a bead or reference sample with
known fluorescence values and want to map one exported detector column onto that
reference scale.

The **Upload bead FCS** card shows the cytometer identified from the file metadata.
If the card says **System not recognized**, choose the fluorescence channel
manually in **Detect peaks**.


What enters the fit
-------------------

RosettaX builds fluorescence calibration points from a table of paired values:

* measured detector intensity in arbitrary units
* assigned calibrated reference intensity for the matching bead population

Those pairs usually come from histogram peak review plus manual verification of
the reference table. The important point is that RosettaX fits the pairs you
approve. Peak selection and reference assignment are therefore part of the model
definition, not just UI preparation.


Regression model
----------------

The implemented fluorescence regression is a log-log linear fit:

.. math::

	\log_{10}(y) = m \log_{10}(x) + b

which RosettaX also stores in its equivalent power-law form:

.. math::

	y = 10^b x^m

Before fitting, RosettaX removes any pair where the measured intensity or the
reference intensity is missing, non-finite, or not strictly positive. The fit
itself uses ``numpy.polyfit`` on the log10-transformed arrays.


Fit diagnostics
---------------

RosettaX stores:

* slope
* intercept
* prefactor
* ``R^2``
* point count

These values are saved directly into the calibration payload so the fit can be
reviewed without reopening the original session.


Explore a fit
-------------

After creating a calibration, select **Explore fit and residuals** in the same
tab. You can also choose **Explore a fluorescence fit** on the home page to
start with illustrative MESF values. **Open JSON** reads a saved fluorescence
calibration up to 2 MB. The editor sends only the selected intensity pairs to
the fitting service.

Enter 2 to 128 positive pairs in **Review bead intensities**, then select
**Review calibration curve**. Each numbered card opens independently and
retains your edits when closed. Uncheck a row to see how excluding it changes
the fit. Each residual is the observed log₁₀ reference minus the fitted value
at that signal. A two-point fit cannot reveal curvature. Select a plotted point
to focus its row, or open **Export plot** to download the curve and residuals together as SVG.

Exploratory edits leave the saved calibration and the FCS workflow unchanged.
To use revised assignments, update the reference table in **Fluorescence**,
create the calibration again and save the new JSON.


Saved payload
-------------

The fluorescence payload preserves the full interpretation context needed by the
apply workflow:

* source file name
* source channel
* optional gating channel
* optional gating threshold
* fit model string
* fit metrics
* fit parameters
* reference points
* a compact compatibility payload used downstream during apply

In practice, this means the saved JSON preserves both the calibration equation
and the table of bead-reference pairs that justified it.

See :ref:`fluorescence-validation-results` for the measured peak counts and calibration fits.
