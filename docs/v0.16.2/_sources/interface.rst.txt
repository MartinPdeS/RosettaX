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
    In-app under-the-hood reference for model assumptions, regression logic,
    calibration file structure, and apply guardrails.

Help
    Compact support page focused on getting started, troubleshooting, and
    diagnostics.


How to read the interface
-------------------------

Most RosettaX pages follow the same pattern:

* an upload or selection surface
* a preview surface such as a graph or calibration table
* a fit or compute action
* a save or export surface

Treat this as a review pipeline rather than a sequence of buttons. If a graph,
table, or parameter block looks wrong, stop there and correct it before moving
forward.

Scattering model controls
-------------------------

Start scattering calibration by selecting a detector preset or using
**Auto-detect**. Manual optical geometry, detector sampling, angular settings,
and angular weighting are grouped under **Advanced optical and detector
settings**. Those controls are only needed when a preset does not describe the
instrument or when an expert adjustment is required.

Navigation
----------

The sidebar is organized by task. **Calibrations** contains fluorescence,
scattering, cross-calibration, and apply-calibration workflows. **FCS tools**
contains data visualization and FCS-file slicing. **Manage** contains the
profile and sample files, while **Learn** contains documentation and help.


Saved outputs
-------------

RosettaX produces two documentation-grade outputs:

* a saved calibration JSON that preserves the calibration relation and metadata
* a PDF apply report that summarizes one successful apply-export run

Those outputs are related but not interchangeable. The JSON is the reusable
calibration record. The PDF is the run summary.
