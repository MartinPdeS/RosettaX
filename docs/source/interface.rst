Interface guide
===============

RosettaX keeps its workflows separated by page so calibration building and
calibration reuse remain easy to reason about.


Application map
---------------

Home
    Entry page with workflow selection, project links, and high-level context.

Fluorescence
    Build fluorescence calibrations from bead populations and known reference values.

Scattering
    Build scattering calibrations from measured peaks and optical-model assumptions.

Cross-calibration
    Compare or combine calibration information across compatible workflows.

Apply calibration
    Apply a saved calibration to one or more FCS files and export calibrated artifacts.

FCS Inspector
    Check channel names and acquisition metadata before selecting a detector.

Visualize data
    Inspect FCS data visually before or alongside calibration workflows.

Slice FCS files
    Select detector columns and download a ZIP with one FCS file per acquisition.
    Measurements keep their storage types and original detector order. If a removed
    detector appears in the spillover matrix, keep that detector or explicitly
    select **Omit spillover metadata from all sliced files**.

Merge FCS files
    Upload at least two acquisitions of the same FCS revision. RosettaX compares
    detector names, recorded settings, marker labels, instrument identity and
    spillover. Compatible detectors can appear in different column orders.
    Events are appended in upload order using the first file's detector order.
    Per-run times, event-loss counts, volume and source filename are omitted from the merge.
    Both tools write acquisition keywords supported by FCSBridge for the output revision.

Settings
    In a local installation, choose a browser profile to edit and open a
    settings category. Use **Save changes** to keep your edits or
    **Discard changes** to restore the saved values. **Manage profiles**
    lets you copy or delete a profile.

    On the hosted app, the sidebar offers **Default**, **Diagnostic**, and
    **Minimal**. The Minimal profile hides
    graphs and lowers the analysis event limit.
    Select a profile to read its description, then click **Load** to apply it.
    The Settings editor on the hosted app requires administrator sign-in.

Documentation
    Search guide titles and descriptions, open a calibration walkthrough,
    or inspect the 3D detector viewer under **Instruments and optics**.

Help
    Compact support page focused on getting started, troubleshooting, and
    diagnostics.


Scattering model controls
-------------------------

In **Compute coupling → Setup**, verify the brand, model and detector.
Use **Auto-detect** after selecting the scatter channel. Check the bead
standards and select **Compute coupling**. Open **Results** to compare
modeled coupling with measured peak positions.

To rotate or zoom a detector, open **Documentation → Supported cytometers
& 3D geometry** and select a model with a 3D view. Exploring the model
leaves the calibration unchanged.

Navigation
----------

The sidebar groups the calibration workflows under **Calibration**.
Use **FCS data tools** to inspect, visualize, slice or merge recordings.
**Guides & examples** contains sample files, tutorials, documentation and help.

Saved outputs
-------------

Keep the calibration JSON for reuse. The :doc:`PDF report <reports>`
records the settings, warnings and results of a specific export.
