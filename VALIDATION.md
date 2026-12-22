# Cross-device FCS validation

Scatter and fluorescence are the FCS channels used for bead sizing. R² measures the fit of detector signal against modeled coupling for the assigned bead sizes.

| Status | Recording | Model | Scatter | Fluorescence | Sizes&nbsp;(nm) | R² | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PASS | apogee_a50_micro_metves_19s1.fcs | Apogee&nbsp;A50&nbsp;Micro | 405-&#8288;LALS(Peak) | 405-&#8288;Grn(Peak) | ?,&nbsp;125,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.933029 |  |
| PASS | apogee_a60_micro_cal003_2022-&#8288;01-&#8288;31.fcs | Apogee&nbsp;A60&nbsp;Micro | 405LALS(Peak) | 405Grn(Peak) | ?,&nbsp;100,&nbsp;125,&nbsp;147,&nbsp;203,&nbsp;296 | 0.997456 |  |
| PASS | apogee_a60_micro_metves_22v1.fcs | Apogee&nbsp;A60&nbsp;Micro | 405LALS(Peak) | 405Grn(Peak) | ?,&nbsp;100,&nbsp;125,&nbsp;147,&nbsp;203,&nbsp;296 | 0.997362 |  |
| PASS | apogee_microplus_metves_04d1.fcs | Apogee&nbsp;MicroPLUS | LALS(Peak) | 405-&#8288;Grn(Peak) | ?,&nbsp;400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.937241 |  |
| FAIL | apogee_microplus_metves_06f2.fcs | Apogee&nbsp;MicroPLUS | LALS(Peak) | 405-&#8288;Grn(Peak) | ?,&nbsp;?,&nbsp;?,&nbsp;? | — | Scatter&nbsp;peaks&nbsp;found/&#8288;expected:&nbsp;2/&#8288;3&nbsp;between&nbsp;the&nbsp;140&nbsp;nm&nbsp;and&nbsp;380&nbsp;nm&nbsp;markers,&nbsp;2/&#8288;4&nbsp;above&nbsp;the&nbsp;380&nbsp;nm&nbsp;marker. |
| FAIL | apogee_microplus_metves_07g1.fcs | Apogee&nbsp;MicroPLUS | 405-&#8288;LALS(Peak) | 488-&#8288;Grn(Peak) | ?,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;? | — | Both&nbsp;acquisition&nbsp;halves&nbsp;support&nbsp;a&nbsp;peak&nbsp;at&nbsp;18370&nbsp;a.u.&nbsp;across&nbsp;the&nbsp;fit&nbsp;window.&nbsp;Possible&nbsp;sizes&nbsp;between&nbsp;the&nbsp;140&nbsp;nm&nbsp;and&nbsp;380&nbsp;nm&nbsp;markers&nbsp;in&nbsp;order&nbsp;are&nbsp;147,&nbsp;203,&nbsp;296&nbsp;nm.&nbsp;Select&nbsp;Validate&nbsp;bead&nbsp;assignments&nbsp;to&nbsp;check&nbsp;them. |
| FAIL | apogee_microplus_metves_07g2.fcs | Apogee&nbsp;MicroPLUS | LALS(Peak) | 488Grn(Peak) | ?,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;? | — | A&nbsp;second&nbsp;marker&nbsp;was&nbsp;recovered&nbsp;from&nbsp;the&nbsp;presumed&nbsp;fluorescence&nbsp;baseline.&nbsp;Both&nbsp;marker&nbsp;bands&nbsp;show&nbsp;distinct&nbsp;scatter&nbsp;populations&nbsp;in&nbsp;both&nbsp;acquisition&nbsp;halves.&nbsp;Select&nbsp;Validate&nbsp;bead&nbsp;assignments&nbsp;before&nbsp;using&nbsp;the&nbsp;proposed&nbsp;sizes. |
| FAIL | bd_facscalibur_cal003_2023-&#8288;02-&#8288;08.fcs | BD&nbsp;FACSCalibur | SSC-&#8288;H | FL1-&#8288;H | none | — | 0&nbsp;fluorescent&nbsp;markers&nbsp;remained&nbsp;after&nbsp;baseline&nbsp;removal;&nbsp;1&nbsp;or&nbsp;2&nbsp;required&nbsp;for&nbsp;sizing. |
| PASS | bd_facscelesta_sorp_metves_09i1.fcs | BD&nbsp;FACSCelesta&nbsp;SORP | SSC-&#8288;H | B530/&#8288;30-&#8288;A | 400,&nbsp;600,&nbsp;799,&nbsp;994 | — | no&nbsp;optical&nbsp;preset |
| FAIL | bd_facslyric_metves_20t1.fcs | BD&nbsp;FACSLyric | SSC-&#8288;H | FITC-&#8288;H | ?,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;?,&nbsp;? | — | 1&nbsp;usable&nbsp;marker&nbsp;at&nbsp;4.428e+04&nbsp;a.u.;&nbsp;3&nbsp;scatter&nbsp;peaks&nbsp;above&nbsp;it,&nbsp;4&nbsp;required&nbsp;for&nbsp;400,&nbsp;600,&nbsp;799,&nbsp;994&nbsp;nm. |
| PASS | bd_facsymphony_a1_cal003_2022-&#8288;02-&#8288;11.fcs | BD&nbsp;FACSymphony&nbsp;A1 | SSC-&#8288;H | B530/&#8288;30-&#8288;A | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.989026 |  |
| PASS | bd_facsymphony_a1_cal003_2022-&#8288;02-&#8288;18.fcs | BD&nbsp;FACSymphony&nbsp;A1 | SSC-&#8288;H | B530/&#8288;30-&#8288;A | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.989289 |  |
| PASS | bd_facsymphony_a1_cal003_2022-&#8288;11-&#8288;16.fcs | BD&nbsp;FACSymphony&nbsp;A1 | SSC-&#8288;H | BB515-&#8288;H | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.985989 |  |
| PASS | bd_facsymphony_a1_metves_25y1.fcs | BD&nbsp;FACSymphony&nbsp;A1 | SSC-&#8288;H | BB515-&#8288;H | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.981953 |  |
| PASS | bd_facsymphony_a1_metves_25y2.fcs | BD&nbsp;FACSymphony&nbsp;A1 | SSC-&#8288;H | BB515-&#8288;H | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.985989 |  |
| PASS | bd_facsymphony_a5_metves_08h1.fcs | BD&nbsp;FACSymphony&nbsp;A5 | SSC-&#8288;H | BB515-&#8288;H | 125,&nbsp;147,&nbsp;203,&nbsp;296,&nbsp;400,&nbsp;600,&nbsp;799 | 0.971209 |  |
| PASS | beckman_coulter_cytoflex_lx_metves_05e1.fcs | Beckman&nbsp;Coulter&nbsp;CytoFLEX&nbsp;LX | FL12-&#8288;H | FL1-&#8288;H | 125,&nbsp;147,&nbsp;203,&nbsp;296,&nbsp;400,&nbsp;600,&nbsp;799,&nbsp;994 | — | no&nbsp;optical&nbsp;preset |
| FAIL | beckman_coulter_cytoflex_lx_metves_14n1.fcs | Beckman&nbsp;Coulter&nbsp;CytoFLEX&nbsp;LX | SSC_1-&#8288;H | FL1-&#8288;H | ?,&nbsp;?,&nbsp;? | — | 1&nbsp;usable&nbsp;marker&nbsp;at&nbsp;6.456e+04&nbsp;a.u.;&nbsp;2&nbsp;scatter&nbsp;peaks&nbsp;above&nbsp;it,&nbsp;4&nbsp;required&nbsp;for&nbsp;400,&nbsp;600,&nbsp;799,&nbsp;994&nbsp;nm. |
| PASS | beckman_coulter_cytoflex_lx_metves_16p2.fcs | Beckman&nbsp;Coulter&nbsp;CytoFLEX&nbsp;LX | SSC_1-&#8288;H | FL1-&#8288;H | 147,&nbsp;203,&nbsp;296,&nbsp;400,&nbsp;600,&nbsp;799,&nbsp;994 | — | no&nbsp;optical&nbsp;preset |
| PASS | beckman_coulter_cytoflex_s_cal003_2023-&#8288;01-&#8288;05.fcs | Beckman&nbsp;Coulter&nbsp;CytoFLEX&nbsp;S | SSC_1-&#8288;H | FL1-&#8288;H | ?,&nbsp;125,&nbsp;147,&nbsp;203,&nbsp;296,&nbsp;400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.978122 |  |
| PASS | beckman_coulter_cytoflex_s_metves_05e2.fcs | Beckman&nbsp;Coulter&nbsp;CytoFLEX&nbsp;S | SSC_1-&#8288;H | FL5-&#8288;H | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.952010 |  |
| PASS | beckman_coulter_cytoflex_s_metves_06f1.fcs | Beckman&nbsp;Coulter&nbsp;CytoFLEX&nbsp;S | SSC_1-&#8288;H | FL1-&#8288;H | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.953701 |  |
| PASS | beckman_coulter_cytoflex_s_metves_16p1.fcs | Beckman&nbsp;Coulter&nbsp;CytoFLEX&nbsp;S | SSC_1-&#8288;H | FL1-&#8288;H | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.961428 |  |
| PASS | beckman_coulter_cytoflex_s_metves_23w1.fcs | Beckman&nbsp;Coulter&nbsp;CytoFLEX&nbsp;S | SSC_1-&#8288;H | FL1-&#8288;H | ?,&nbsp;147,&nbsp;203,&nbsp;296,&nbsp;?,&nbsp;? | 0.999641 |  |
| PASS | beckman_coulter_moflo_astrios_metves_21u1.fcs | Beckman&nbsp;Coulter&nbsp;MoFlo&nbsp;Astrios | SSC1-&#8288;Height | FL12-&#8288;Height | 400,&nbsp;600,&nbsp;799,&nbsp;994 | — | no&nbsp;optical&nbsp;preset |
| PASS | cytek_aurora_metves_11k2.fcs | Cytek&nbsp;Aurora | SSC-&#8288;H | B2-&#8288;H | 100,&nbsp;125,&nbsp;147,&nbsp;203,&nbsp;296 | 0.983024 |  |
| PASS | cytek_aurora_metves_12l1.fcs | Cytek&nbsp;Aurora | SSC-&#8288;H | B2-&#8288;H | 100,&nbsp;125,&nbsp;147,&nbsp;203 | 0.999245 |  |
| PASS | cytek_aurora_metves_18r1.fcs | Cytek&nbsp;Aurora | SSC-&#8288;H | B2-&#8288;A | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.988909 |  |
| PASS | cytek_aurora_metves_23w2.fcs | Cytek&nbsp;Aurora | SSC-&#8288;H | B2-&#8288;H | 100,&nbsp;125,&nbsp;147,&nbsp;203,&nbsp;296 | 0.992060 |  |
| PASS | cytek_northern_lights_metves_22v2.fcs | Cytek&nbsp;Northern&nbsp;Lights | SSC-&#8288;H | B2-&#8288;H | 100,&nbsp;125,&nbsp;147,&nbsp;203 | 0.999684 |  |
| PASS | miltenyi_macsquant_cal003_2022-&#8288;05-&#8288;13.fcs | Miltenyi&nbsp;Biotec&nbsp;MACSQuant&nbsp;Analyzer&nbsp;16 | SSC-&#8288;H | FL6-&#8288;H | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.989745 |  |
| PASS | sony_id7000_experiment_1_beads.fcs | Sony&nbsp;ID7000 | SSC-&#8288;H | FITC-&#8288;H | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.979967 |  |
| PASS | sony_id7000_experiment_2_beads.fcs | Sony&nbsp;ID7000 | SSC-&#8288;H | FITC-&#8288;H | 400,&nbsp;600,&nbsp;799,&nbsp;994 | 0.978866 |  |

? = detected peak with no assigned diameter

27/33 recordings passed (66 checks).
