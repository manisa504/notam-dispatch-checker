# Gate 0: Data audit

Result: passed on 2026-12-25. No linked pair of near duplicates crosses any split at the 0.8 threshold.

Run `python -m notam_checker.audit` to repeat it. Full numbers, including missing values for each field, are in reports/gate0.json.

## Counts
| File | Notices | Without Chinese text | Labeled items |
|---|---|---|---|
| airport | 1,015 | 999 | 1,015 |
| airway | 325 | 248 | 2,978 |
| area | 5,660 | 5,580 | 9,385 |
| light | 1,450 | 1,429 | 1,450 |
| navigation | 442 | 380 | 442 |
| procedure | 195 | 95 | 1,005 |
| runway | 538 | 501 | 1,047 |
| stand | 432 | 432 | 1,387 |
| standard | 320 | 245 | 1,034 |
| taxiway | 369 | 369 | 1,024 |

The ten files hold 10,746 notices, and 10,278 contain no Chinese text. Both numbers match the specification.

## Split
| Split | Notices | Runway | Taxiway | Airport | Restricted runway items | Restricted taxiway items | Restricted airport items |
|---|---|---|---|---|---|---|---|
| development | 520 | 139 | 103 | 278 | 219 | 257 | 108 |
| validation | 349 | 93 | 69 | 187 | 143 | 228 | 59 |
| test | 1,000 | 269 | 197 | 534 | 433 | 539 | 211 |

## Near duplicates
Two notices are linked when their four character sequences have a Jaccard similarity of 0.8 or more. The check runs on the full text and again with the airport and digits hidden.

| Threshold | Groups | Notices that share a group | Largest group |
|---|---|---|---|
| 0.7 | 1,143 | 1,019 | 72 |
| 0.8 | 1,295 | 829 | 40 |
| 0.9 | 1,491 | 586 | 17 |

## Problems found
1. The labels do not separate closures from limits. The headline measure is therefore restriction recall.
2. 173 of 790 runway and airport notices labeled "ltd" contain no closure word.
3. 10 notices labeled "ltd" contain a cancellation word. Claude read all of them. Two announce that a scheduled closure is cancelled or suspended, so "ltd" looks wrong: RCAA_A0398/24 and WSJC_A0805/24. Another notice with nearly the same wording as RCAA_A0398/24 is labeled "open". The other eight labels look right. No label was changed.
4. 48 runway items at 18 airports have no match in OurAirports. Three airport codes have no match either. These will go to a person.
5. The dataset has no start or end field.
6. 239 pairs that are similar only at the looser 0.7 threshold do cross splits. The test may therefore look slightly easier than new notices would.
7. The test takes 1,000 of 1,869 notices. Only 869 remain for development and validation.

## Not done
1. Apart from the ten notices in problem 3, labels were not checked by hand.
2. Bedrock access was not checked, because the AWS sign in had expired.
