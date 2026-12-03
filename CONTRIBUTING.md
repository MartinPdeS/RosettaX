# Contributing to RosettaX

Contributions are welcome.

Useful contributions include:

* bug reports
* workflow suggestions
* documentation improvements
* test cases
* calibration examples
* user interface improvements
* support for additional calibration workflows

For substantial changes, please open an issue first so that the intended
direction can be discussed before implementation.

RosettaX contributions should keep fluorescence and scattering calibration
workflows clearly separated. Add behaviour-first tests for changes, preserve
packaged resource loading, and document physical assumptions and units.

Install development dependencies with `pip install -e .[testing,dev]`, then
use `make editable` and the focused tests described in `AGENTS.md`. Do not
commit generated documentation or build output. The release helper maintains
the tracked `RosettaX/_version.py`.

Before a pull request, run the relevant tests and `make quality`. Release
commands use semantic versioning: `make release patch`, `make release minor`,
or `make release major` creates and pushes the release commit and exact tag.
Use `make tag VERSION=vX.Y.Z` for a local-only release tag.

## Updating the README

Edit `readme.yml` for scientific prose, links and extra sections. The summary
comes from `[project].description` in `pyproject.toml`. The quick-start guide and its worked examples live
under `docs/`. Install the pinned generator with
pip 25.1 or later in your development environment:

```sh
python -m pip install --group readme
make readme PYTHON=python
git diff -- README.rst
mps-maintenance readme --check
```

Commit the inputs and generated `README.rst` together. The FCS inventory
registration and refresh commands also use this generator.

## Checking calibration recordings

From a checkout with the test dependencies installed, run:

```sh
python tools/scan_fcs.py check path/to/recording.fcs
python tools/scan_fcs.py check-all --markdown VALIDATION.md
python tools/scan_fcs.py audit --check
```

Review the assigned diameters and fit before registering a recording with
`python tools/scan_fcs.py add path/to/recording.fcs --title "Sony ID7000 bead run"`.
Registration requires at least two assigned peaks and refreshes the supported
cytometer table. The audit checks fingerprints and table consistency without
rerunning sizing.

## Release compatibility policy

RosettaX supports the Python versions and operating systems covered by the
unit-test matrix in [`.github/workflows/unit-tests.yml`](.github/workflows/unit-tests.yml).
Published desktop bundles are built and smoke-tested on macOS, Windows, and
Linux from their release tag.

Saved calibration records use the `rosettax_calibration_v1` wrapper. Changes
that make an existing calibration file or runtime profile unreadable require a
documented migration path and a major release. Backward-compatible fields and
new optional payload fields may be released in a minor version; fixes that
preserve those file contracts belong in patch releases.

Before creating a release, verify the relevant workflow tests, the package
entry-point smoke test, and the platform bundle smoke tests. Release notes
must call out user-visible workflow changes, supported-platform changes, and
any required calibration or profile migration.

## Shared release versioning

Versions are explicit in `[project].version`; builds never derive versions from
Git. Install the pinned release tool in the interpreter used by Make:

```sh
python -m pip install "martinpdes-maintenance==0.2.4"
make release-check PYTHON=python
```

The `release` extra declares the same tool. The Makefile calls the installed module directly, and
`[tool.mps-maintenance]` declares the package's release files. Use
`python -m martinpdes_maintenance.cli tag vX.Y.Z --dry-run` to preview changes from a clean,
full checkout. The tool aligns configured metadata, commits, and creates an
annotated tag; it never pushes. Existing Makefile publishing shortcuts retain
their push behavior. Fetch remote tags first. With no release tags, `next` uses
the explicit project version as its starting point.

## Fluorescence recording validation

Run the complete fluorescence validation or check one fluorescence recording from the source checkout.

```bash
python tools/scan_fcs.py check-all --workflow fluorescence --markdown FLUORESCENCE_VALIDATION.md
python tools/scan_fcs.py check --workflow fluorescence "RosettaX/assets/sample-files/fluorescence/BD Canto_FITC_MESF_01.fcs"
python -m pytest integration_tests/fluorescence_fcs_test.py -o addopts=''
```

The CLI returns a nonzero status if any channel fails the peak or calibration checks or requires review.
The integration tests also track observed Automatic 1D output, including peak positions and fitted R².
When adding a recording, include its SHA-256 and each detector's independent Data-sheet
reference in `integration_tests/fixtures/fluorescence/mesf.json`. Record the workbook row,
visible populations, and any stated exclusions. Review changes to the measured regression
baseline separately from changes to the workbook reference.

After updating either validation report, run `python docs/validation_figures.py` with the documentation dependencies installed to refresh the plots and tables bundled with the local app.
Run `python tools/validation_detail_plots.py` from the source checkout to regenerate the individual recording plots from the FCS files and refreshed tables.
