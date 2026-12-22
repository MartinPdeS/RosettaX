# Fluorescence calibration validation

Reference: Test_files_meta_data_MESF.xlsx, Data sheet. Automatic 1D uses up to 100,000 events and requests at most the workbook's expected number of visible peaks. No scatter gate threshold was supplied. Peaks are paired in ascending order, with the workbook's stated exclusions. Repeated MESF values require review.

PASS requires the expected ordered peaks and a calibration fit using all assigned peaks after exclusions. Fitted R² is reported without a minimum cutoff.

| Recording | Detector | Found / expected | Peaks fitted | Fitted R² | Peak positions (a.u.) | Status | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| apogee_a60_apc_mesf_01.fcs | 638DRed(Peak) | 4 / 4 | 4 | 0.9976 | 51276, 2.4697e+05, 5.627e+05, 1.3144e+06 | PASS |  |
| apogee_a60_apc_mesf_02.fcs | 638DRed(Peak) | 4 / 4 | 4 | 0.9676 | 425.79, 70924, 2.0228e+05, 6.7009e+05 | PASS |  |
| apogee_a60_bv421_mesf_01.fcs | 405Blu(Peak) | 5 / 5 | 5 | 0.9086 | 431.82, 41469, 83397, 2.0207e+05, 6.4747e+05 | PASS |  |
| apogee_a60_fitc_mesf_01.fcs | 488Grn(Peak) | 4 / 4 | 3 | 0.9594 | 1810.3, 76438, 3.6817e+05, 1.8181e+06 | PASS | First peak excluded from fit |
| apogee_a60_fitc_mesf_02.fcs | 488Grn(Peak) | 4 / 4 | 3 | 0.9987 | 1112.7, 51329, 1.2887e+05, 1.3032e+06 | PASS | First peak excluded from fit |
| apogee_a60_pe_mesf_01.fcs | 488Org(Peak) | 3 / 3 | 3 | 0.9379 | 751.04, 19821, 44474 | PASS |  |
| apogee_a60_pe_mesf_02.fcs | 488Org(Peak) | 3 / 3 | 3 | 0.9458 | 527.23, 11079, 25421 | PASS |  |
| apogee_a60_pe_mesf_03.fcs | 488Org(Peak) | 3 / 3 | 3 | 0.9419 | 453.97, 12765, 30337 | PASS |  |
| apogee_a60_rainbow_aq04_0.fcs | 638DRed(Peak) | 5 / 5 | 5 | 1.0000 | 39842, 1.194e+05, 3.8562e+05, 1.0459e+06, 2.7668e+06 | PASS |  |
| apogee_a60_rainbow_aq04_0.fcs | 488Grn(Peak) | 5 / 5 | 5 | 0.9999 | 42052, 96417, 2.6872e+05, 7.4897e+05, 1.988e+06 | PASS |  |
| apogee_a60_rainbow_aq04_0.fcs | 488Org(Peak) | 5 / 5 | 5 | 0.9996 | 27478, 80348, 2.3495e+05, 6.8701e+05, 1.7732e+06 | PASS |  |
| apogee_a60_rainbow_eap01.fcs | 638DRed(Peak) | 6 / 6 | 6 | 0.9299 | 588.93, 30360, 93318, 2.7977e+05, 9.5018e+05, 2.9206e+06 | PASS |  |
| apogee_a60_rainbow_eap01.fcs | 488Grn(Peak) | 6 / 6 | 6 | 0.8616 | 1393.1, 50952, 99595, 2.3744e+05, 7.0778e+05, 2.0076e+06 | PASS |  |
| apogee_a60_rainbow_eap01.fcs | 488Org(Peak) | 6 / 6 | 6 | 0.9003 | 545.42, 31001, 84068, 2.7831e+05, 8.5492e+05, 2.3183e+06 | PASS |  |
| cytek_northern_lights_apc_mesf_01.fcs | R1-H | 3 / 3 | 3 | 0.8932 | 332.67, 1.5714e+05, 4.8542e+05 | PASS |  |
| cytek_northern_lights_fitc_mesf_01.fcs | B2-H | 4 / 4 | 3 | 0.9626 | 441.19, 18962, 1.0031e+05, 5.7238e+05 | PASS | First peak excluded from fit |
| cytek_northern_lights_pe_mesf_01.fcs | B4-H | 3 / 3 | 3 | 0.9357 | 366.52, 10739, 24156 | PASS |  |
| cytek_northern_lights_af647_mesf_01.fcs | R2-H | 3 / 3 | 3 | 0.9599 | 353.7, 8.1568e+05, 3.5239e+06 | PASS | Only peak 1-3 are visible |
| cytek_northern_lights_rainbow_aq04.fcs | R1-H | 6 / 7 | 0 | — | 4577, 35285, 96489, 2.8044e+05, 8.4032e+05, 4.1008e+06 | REVIEW | Repeated assigned MESF values |
| cytek_northern_lights_rainbow_aq04.fcs | B2-H | 7 / 7 | 7 | 0.9998 | 10412, 30260, 87937, 2.5555e+05, 7.4266e+05, 1.9696e+06, 4.0934e+06 | PASS |  |
| cytek_northern_lights_rainbow_aq04.fcs | B4-H | 7 / 7 | 0 | — | 9210.4, 26764, 80179, 2.3299e+05, 6.7702e+05, 1.9083e+06, 4.0883e+06 | REVIEW | Repeated assigned MESF values |
| cytek_northern_lights_rainbow_aq04.fcs | R2-H | 7 / 7 | 7 | 1.0000 | 3931.6, 25246, 66967, 1.9465e+05, 5.6577e+05, 1.6445e+06, 4.1041e+06 | PASS |  |
| cytek_northern_lights_rainbow_ar01.fcs | R1-H | 7 / 7 | 0 | — | 4623, 36944, 1.0018e+05, 2.8716e+05, 8.4621e+05, 2.4936e+06, 4.1064e+06 | REVIEW | Repeated assigned MESF values |
| cytek_northern_lights_rainbow_ar01.fcs | B2-H | 7 / 7 | 7 | 0.9992 | 5958.6, 17454, 51128, 1.4559e+05, 4.2648e+05, 1.1476e+06, 2.6062e+06 | PASS |  |
| cytek_northern_lights_rainbow_ar01.fcs | B4-H | 7 / 7 | 0 | — | 6389.3, 18566, 55621, 1.6163e+05, 4.6966e+05, 1.2841e+06, 3.2039e+06 | REVIEW | Repeated assigned MESF values |
| cytek_northern_lights_rainbow_eap01.fcs | R1-H | 6 / 6 | 6 | 1.0000 | 19773, 49345, 1.3494e+05, 4.5677e+05, 1.4998e+06, 4.1012e+06 | PASS |  |
| cytek_northern_lights_rainbow_eap01.fcs | B2-H | 7 / 7 | 7 | 1.0000 | 10221, 21154, 49183, 1.4858e+05, 4.3598e+05, 1.3171e+06, 2.9744e+06 | PASS |  |
| cytek_northern_lights_rainbow_eap01.fcs | B4-H | 7 / 7 | 7 | 0.9999 | 10309, 28736, 77910, 2.4943e+05, 7.7675e+05, 2.3527e+06, 4.0947e+06 | PASS |  |
| bd_facscanto_apc_mesf_01.fcs | APC-A | 4 / 4 | 4 | 0.9920 | 113.37, 733.94, 2082.8, 7907.4 | PASS |  |
| bd_facscanto_fitc_mesf_01.fcs | FITC-A | 5 / 5 | 5 | 0.9984 | 741.75, 1905.8, 8752.1, 30800, 66806 | PASS |  |
| bd_facscanto_pe_mesf_01.fcs | PE-A | 4 / 4 | 4 | 0.8784 | 129.87, 10361, 33095, 1.0319e+05 | PASS |  |

20 recordings, 31 detector checks. 30/31 matched the expected peak count. 27/31 yielded a calibration fit. 27 passed, 0 failed, 4 require reference review.
