# Real-FCS scattering regression cases

Run separately from the stubbed unit suite:

```bash
make test-scattering-fcs
```

The command uses Python 3.13 by default. To use the local virtual environment,
run `make test-scattering-fcs PYTHON=.venv/bin/python`.

The test file can also run directly with its pytest entry point:

```bash
python integration_tests/scattering_fcs_test.py
```

`scattering_fcs_test.py` discovers each JSON case in this directory. It loads
an existing repository FCS file, executes the Rosetta peak process, calls the
same scattering calibration service used by the page, serializes and reloads
the resulting calibration, and applies it to detected peaks and real events.
No reader, fitting, detector geometry, or PyMieSim functions are mocked.
The existing integration CI job collects these tests automatically.
The normal unit suite also runs all these checks in a separate Python process
via `tests/reference/rosetta_real_data_test.py`. This keeps the unit suite's
dependency stubs out of the real-data checks.

## Initial Apogee Rosetta baseline

The input is `RosettaX/assets/sample-files/summer_school/apogee_rosetta_beads_1_min.fcs`.
Its FCS metadata reports Apogee A60-Micro, acquisition date 14-Aug-2023,
original filename `Rosetta_1min_0.fcs`, and 168,447 events. The checksum pins
this exact file; it is referenced in place rather than duplicated.

Detection uses the first 100,000 events, `405LALS(Peak)` scattering,
`488Grn(Peak)` fluorescence, and explicitly recorded Rosetta settings. There
is no random event sampling. The baseline fluorescence gate is 3 sigma;
saturated-event filtering and the 50% saturation guard are enabled. The two
expected positions are the usable non-fluorescent **table peaks**, not every
candidate, fluorescent guide, or saturated population displayed by the graph.

Calibration uses the packaged `Apogee - Side` detector abstraction, 405 nm
illumination, medium index 1.333, particle index 1.59, and 256 angular samples.
The dense standard relation has 128 diameter points. Sampling is deliberately
bounded for CI; effective blocker geometry and angular weights are resolved
by the production detector abstractions.

**The 400 and 799 nm assignments are illustrative trial inputs, not confirmed
identities of these two FCS populations.** Those diameters occur in the
packaged Rosetta Mix standard, but this repository has no verified mapping of
the measured peaks to bead sizes. The test checks the current numerical
behavior of this explicitly chosen configuration. It does not establish
absolute sizing accuracy, and the reference populations are used in fitting,
not held out for independent validation.

| Quantity | First peak | Second peak |
| --- | ---: | ---: |
| Detected raw scattering position | 261,763.2047 | 1,492,769.7195 |
| Trial reference diameter (nm) | 400 | 799 |
| Calibrated coupling position | 0.00173177929 | 0.00987590175 |
| Trial equivalent diameter (nm) | 352.4774 | 808.6775 |
| Calibrated-event histogram mode | 0.001759375 | 0.0101609375 |

With PyMieSim 6.3.7 the zero-intercept response slope is
`6.6158240058e-9` and R² is 0.98270 (absolute tolerance 0.001).
The change from 6.0.4 affects modeled coupling while the measured peaks
remain unchanged. The fitted couplings now fall below and above the 400–799 nm
standard grid. The test checks the warning and both missing diameters, then
uses the same optical parameters on a 300–850 nm target grid with 1 nm steps
to check inversion without extrapolation. These are fixed regression values.

Tolerances are numerical regression allowances: 1% for raw peaks and response
slope, 1.5% for calibrated coupling peaks, and 2 nm for trial equivalent
diameters. These are not experimental uncertainty estimates. The event
histogram windows and 32-bin grids are fixed in the case; modes must stay
within one bin, with a minimum population in each window to reject missing
populations. The histogram estimator operates on actual calibrated FCS events,
separately from the Rosetta fitted-peak output.

## Adding or revising cases

Add a JSON case with its input checksum, explicit detection/calibration inputs,
reference assignments, and fixed expected values. The current runner supports
Rosetta detection and solid-sphere calibration. Use the same quantity, ordering,
and population selection when comparing recorded outputs.

Investigate a failure before changing an expectation. Record the reason for an
intentional algorithm, geometry, configuration, or input-file change in review;
do not automatically refresh baselines to make a failure pass.

When confirmed bead assignments or an independent calibration become available,
replace the trial inputs in a reviewed change. Add a held-out population or
separate reference sample, with tolerances justified by its uncertainty, to
extend numerical regression into scientific validation.
