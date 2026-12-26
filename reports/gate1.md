# Gate 1: Extraction baseline

Result: passed on 2026-12-25. The keyword rules and one prompt both have field scores and an error list.

All scores use the 349 validation notices. The rules and the prompt were committed before this run. The test split was not used. Run `python -m notam_checker.baseline` to repeat it.

## Main comparison
A restriction is a closure or a limit. The dataset does not separate the two.

| Method | Restriction recall | 95% interval | Missed | False restrictions | Exact match | Cost per 1,000 notices |
|---|---|---|---|---|---|---|
| Keyword rules | 90.0% | 86.2% to 93.4% | 43 of 430 | 41 | 85.2% | $0 |
| Claude Haiku 4.5 | 96.3% | 92.7% to 99.0% | 16 of 430 | 12 | 87.5% | $2.70 |
| Amazon Nova 2 Lite | 93.0% | 89.7% to 96.0% | 30 of 430 | 35 | 86.9% | $0.95 |
| Amazon Nova Micro | 81.2% | 75.8% to 86.4% | 81 of 430 | 73 | 74.7% | $0.07 |

## Restriction recall by notice type
| Method | Runway | Taxiway | Airport |
|---|---|---|---|
| Keyword rules | 95.1% (7 missed) | 89.0% (25 missed) | 81.4% (11 missed) |
| Claude Haiku 4.5 | 97.2% (4 missed) | 95.6% (10 missed) | 96.6% (2 missed) |
| Amazon Nova 2 Lite | 99.3% (1 missed) | 89.5% (24 missed) | 91.5% (5 missed) |
| Amazon Nova Micro | 97.2% (4 missed) | 73.7% (60 missed) | 71.2% (17 missed) |

## Field scores
Status and restriction are scored only on items that the method found.

| Method | Identifier recall | Identifier precision | Status | Restriction | Notices fully correct |
|---|---|---|---|---|---|
| Keyword rules | 95.5% | 93.2% | 96.5% | 91.7% | 82.0% |
| Claude Haiku 4.5 | 98.3% | 97.8% | 96.7% | 92.1% | 84.0% |
| Amazon Nova 2 Lite | 95.8% | 94.2% | 97.7% | 93.0% | 83.4% |
| Amazon Nova Micro | 89.4% | 87.5% | 93.2% | 90.2% | 73.6% |

## Speed
| Method | Median seconds | 95th percentile seconds |
|---|---|---|
| Claude Haiku 4.5 | 2.76 | 26.91 |
| Amazon Nova 2 Lite | 0.71 | 3.13 |
| Amazon Nova Micro | 0.54 | 1.39 |

The times include waiting and retries when Bedrock slowed the requests, so they are not pure model times.

## Ten most common errors: Keyword rules
| Count | Error | Example notices |
|---|---|---|
| 38 | taxiway: item added | WSJC_A0828/24, VECF_A0441/24, ULLL_A1314/24 |
| 29 | taxiway: different section text | WSJC_A0828/24, VTBB_A0759/24, VECF_A0441/24 |
| 25 | taxiway: item not returned | WMFC_A1177/24, VTBB_A0759/24, RJJJ_E1114/24 |
| 12 | runway: wrong operations | OEJD_A0528/24, VOMF_A0655/24, YMMM_H1759/24 |
| 8 | airport: status restricted read as information | LFRR_C0782/24, ESAA_A0420/24, ENOR_A1710/24 |
| 5 | airport: wrong operations | UNNT_A1670/24, UIII_A1952/24, UHMM_A1649/24 |
| 3 | runway: item added | EGTT_A1576/24, OIIX_A0950/24 |
| 3 | runway: status restricted read as information | OEJD_A0528/24, LFMM_A1332/24 |
| 3 | airport: status restricted read as open | UWWW_A1836/24, UEEE_A1336/24, EGTT_C1446/24 |
| 2 | runway: item not returned | EGTT_A1576/24 |

## Ten most common errors: Claude Haiku 4.5
| Count | Error | Example notices |
|---|---|---|
| 33 | taxiway: different section text | VTBB_A0759/24, VECF_A0441/24, ULLL_A1314/24 |
| 10 | taxiway: item not returned | RJJJ_E1315/24, OEJD_A0521/24, LLLL_A0216/24 |
| 10 | airport: status open read as information | WIIF_B0557/24, WAAF_B0554/24, WAAF_B0442/24 |
| 9 | taxiway: item added | WSJC_A0828/24, RJJJ_E1315/24, OEJD_A0521/24 |
| 8 | runway: wrong operations | KZAU_A6332/24, OEJD_A0528/24, NZZC_B1204/24 |
| 4 | runway: status restricted read as information | VTBB_A0516/24, VTBB_A0517/24, YMMM_H1759/24 |
| 4 | runway: item added | YBBB_J1250/24, OIIX_A0950/24 |
| 3 | airport: wrong operations | UNNT_A1670/24, UIII_A1952/24, UHMM_A1649/24 |
| 2 | runway: status open read as information | EPWW_F1490/24 |
| 2 | taxiway: wrong taxiway label | RCAA_A0442/24, EHAA_M0963/24 |

The lists for the two Nova models are in reports/gate1.json.

## What this means
1. Claude Haiku 4.5 goes forward to Gate 2 because it missed the fewest restrictions.
2. Its interval overlaps with the intervals of Nova 2 Lite and the keyword rules. The validation split is too small to call the differences certain.
3. Nova 2 Lite did better than Haiku 4.5 on runways. It missed 1 runway restriction, and Haiku 4.5 missed 4.
4. On airport notices, the keyword rules had a slightly higher exact match than Haiku 4.5, 92.5% against 92.0%. They still missed 11 airport restrictions, and Haiku 4.5 missed 2.
5. Every taxiway label is a restriction, so taxiway recall shows only whether the item was found.

## What failed
1. Claude Haiku 5.5 is cheaper, but AWS answered that it is not available for this account.
2. Nova Micro did worse than the keyword rules.
3. Section text for taxiways often differs in wording from the label. Some of these differences do not change the meaning, but they count as errors.

## Cost
The validation run cost $1.30, from measured tokens and the AWS price list. The 60 notice pilot on development notices cost about $0.22 more.
