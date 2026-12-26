# Gate 2: Validated pipeline

Result: passed on 2026-12-25. Every restriction that was missed silently is listed below with its notice number.

This is a research demo and not an operational aviation tool. All scores use the 1,000 test notices, which were scored once. The prompt, the identifier checks and the confidence rule were committed before the run. reports/gate2.json is frozen, and the code refuses to score the test split again.

## Main comparison
The labels hold 1,183 restrictions. A restriction is a closure or a limit, because the dataset does not separate the two.

| Method | Caught | Sent to a person | Missed silently | Share missed silently | 95% interval | False restrictions | Cost per 1,000 notices |
|---|---|---|---|---|---|---|---|
| Keyword rules | 997 (84.3%) | 0 (0.0%) | 186 | 15.7% | 11.2% to 20.8% | 86 | $0 |
| One prompt, Claude Haiku 4.5 | 1,125 (95.1%) | 0 (0.0%) | 58 | 4.9% | 2.8% to 7.4% | 51 | $2.64 |
| Full pipeline | 837 (70.8%) | 322 (27.2%) | 24 | 2.0% | 0.8% to 4.0% | 0 | $2.64 |

The pipeline does not catch more restrictions by itself. It catches fewer than one prompt does, because it sends 172 of 1,000 notices (17.2%) to a person. The benefit depends on that person reading each notice correctly, and this gate did not test that.

## Strict score, added after review on 2026-12-25
The original score counts a restriction as caught when its status is right. The strict score also needs exactly the right affected operations, which are takeoffs, landings or both. A taxiway label names no operation, so the strict score changes only runways and airports. Both scores use the same frozen answers.

| Method | Caught, original | Caught, strict | Wrong operation | Sent to a person | Missed silently, original | Missed silently, strict | 95% interval, strict |
|---|---|---|---|---|---|---|---|
| Keyword rules | 997 | 976 | 21 | 0.0% | 186 (15.7%) | 207 (17.5%) | 13.0% to 22.2% |
| One prompt, Claude Haiku 4.5 | 1,125 | 1,108 | 17 | 0.0% | 58 (4.9%) | 75 (6.3%) | 4.0% to 9.1% |
| Full pipeline | 837 | 820 | 17 | 27.2% | 24 (2.0%) | 41 (3.5%) | 1.8% to 5.5% |

The 17 cases first reported at Gate 3 belong to the full pipeline. The pipeline uses the answers of the single prompt, so the same 17 cases also belong to that method. In each one the answer left out an affected operation. The keyword rules have 21 wrong operations of their own, and 9 of them left out an affected operation. The list of silent misses below follows the original score.

The scores in the frozen file reports/gate2.json are unchanged. The 13 original texts were removed from it on 2026-12-26, before publication. The strict numbers are in reports/gate2_extra.json.

## Three outcomes by notice type
| Method | Type | Restrictions | Caught | Sent to a person | Missed silently | Notices sent to a person |
|---|---|---|---|---|---|---|
| Keyword rules | runway | 433 | 407 | 0 | 26 | 0.0% |
| Keyword rules | taxiway | 539 | 419 | 0 | 120 | 0.0% |
| Keyword rules | airport | 211 | 171 | 0 | 40 | 0.0% |
| One prompt, Claude Haiku 4.5 | runway | 433 | 423 | 0 | 10 | 0.0% |
| One prompt, Claude Haiku 4.5 | taxiway | 539 | 502 | 0 | 37 | 0.0% |
| One prompt, Claude Haiku 4.5 | airport | 211 | 200 | 0 | 11 | 0.0% |
| Full pipeline | runway | 433 | 374 | 53 | 6 | 19.3% |
| Full pipeline | taxiway | 539 | 295 | 235 | 9 | 31.5% |
| Full pipeline | airport | 211 | 168 | 34 | 9 | 10.9% |

Every taxiway label is a restriction, so the taxiway rows show only whether the item was found.

## Restriction recall and field scores
Restriction recall counts only what a method caught by itself. The pipeline uses the same model answers as the single prompt, so its field scores are identical.

| Method | Restriction recall | 95% interval | Identifier recall | Identifier precision | Status | Restriction | Exact match | Notices fully correct |
|---|---|---|---|---|---|---|---|---|
| Keyword rules | 84.3% | 79.2% to 88.8% | 91.7% | 93.7% | 94.5% | 93.8% | 81.2% | 79.9% |
| One prompt, Claude Haiku 4.5 | 95.1% | 92.6% to 97.2% | 97.3% | 97.6% | 96.7% | 93.7% | 88.1% | 86.4% |
| Full pipeline | 70.8% | 63.2% to 78.0% | 97.3% | 97.6% | 96.7% | 93.7% | 88.1% | 86.4% |

## The confidence rule
The rule was chosen on the 349 validation notices. It sends a notice to a person when an identifier check fails or when the keyword rules disagree with the model.

| Signals added to the identifier checks | Missed silently | Notices sent to a person |
|---|---|---|
| none | 9 | 2.6% |
| repeated answers disagree | 5 | 4.3% |
| repeated answers disagree in detail | 5 | 6.9% |
| keyword rules disagree (chosen) | 2 | 17.2% |
| repeated answers disagree, repeated answers disagree in detail | 5 | 6.9% |
| repeated answers disagree, keyword rules disagree | 2 | 18.1% |
| repeated answers disagree in detail, keyword rules disagree | 2 | 19.2% |
| repeated answers disagree, repeated answers disagree in detail, keyword rules disagree | 2 | 19.2% |

On the test notices, 158 notices were sent because the keyword rules disagreed and 21 because an identifier check failed. Some notices had both reasons. Of the 172 notices sent to a person, 99 (57.6%) already had a fully correct answer, so that part of the review work was not needed.

## Every restriction missed silently
There are 24 items in 13 notices. The original texts are not copied here, because the Knots dataset has no license file. The number finds each notice in the dataset. The comments on the cause are Claude's reading of the text. Manisha has not checked them yet.

1. KZOA_A0420/24, runway. Missed: 35R, 17L.
   Returned: 17R restricted, 35L restricted.
   Comment: The label is probably wrong. The missed items are labeled for KRNO, and the text never mentions KRNO. The pipeline returned both KSMF runways that the text closes.

2. KZSE_A0182/24, runway. Missed: 14, 32.
   Returned: 14 information, 32 information.
   Comment: The text reports work in progress on part of the runway. The label calls it a limit, and the model read it as information.

3. KZSE_A0218/24, runway. Missed: 14, 32.
   Returned: 14 information, 32 information.
   Comment: This is nearly the same wording as KZSE_A0182/24, with the same result.

4. RJJJ_H0887/24, taxiway. Missed: E6, E7, E8, E9, E10, A6, A7, A8, A9.
   Returned: E2 restricted, E4 restricted, E5 restricted, A4 restricted, A5 restricted, W1 restricted, W3 restricted, W4 restricted, W5 restricted, B restricted.
   Comment: This is a real failure. The model and the keyword rules returned only the start of the ranges E5 THRU E10 and A5 THRU A9.

5. VYYF_A0070/24, airport. Missed: VYMD.
   Returned: VYMD information.
   Comment: A lower fire fighting category limits which aircraft may use the airport. The model read it as information.

6. VYYF_B0071/24, airport. Missed: VYMD.
   Returned: VYMD information.
   Comment: This is the same text as VYYF_A0070/24.

7. UUWV_A1772/24, airport. Missed: UUBW.
   Returned: UUBW open.
   Comment: This is a real failure. The closure periods stand inside a long list of opening hours, and the model returned open.

8. UNNT_A1576/24, airport. Missed: UNWW.
   Returned: UNWW information.
   Comment: The airport does not accept two aircraft types. The model read this limit as information.

9. LFEE_A1164/24, airport. Missed: LFST.
   Returned: LFST information.
   Comment: The airport may not be chosen as an alternate. The model read this limit as information.

10. LFFF_A1177/24, airport. Missed: LFQQ.
   Returned: LFQQ information.
   Comment: This is the same kind of alternate limit.

11. LFBB_B1110/24, airport. Missed: LFBT.
   Returned: LFBT information.
   Comment: This is the same kind of alternate limit.

12. EVRR_A0726/24, airport. Missed: EVLA.
   Returned: EVLA open.
   Comment: This is a real failure. The text closes the airport on 1 April inside a notice about opening hours, and the model returned open.

13. EBBU_A0854/24, airport. Missed: EBCI.
   Returned: EBCI information.
   Comment: Larger aircraft need prior notice. The model read this limit as information.

## Ten most common errors of the model before review
| Count | Error | Example notices |
|---|---|---|
| 62 | taxiway: different section text | YMMM_H1649/24, WSJC_A0826/24, WMFC_A1007/24 |
| 37 | taxiway: item not returned | YMMM_H1654/24, YMMM_H1956/24, YMMM_H1865/24 |
| 25 | taxiway: item added | YMMM_H1654/24, YMMM_H1956/24, YMMM_H1865/24 |
| 19 | runway: wrong operations | PAZA_A2277/24, KZMP_A2446/24, KZMP_A2447/24 |
| 13 | runway: item added | VHHK_A0281/24, LIMM_A1881/24, LIMM_A1998/24 |
| 12 | airport: status open read as information | WIIF_A0693/24, VOMF_A0942/24, VOMF_A0884/24 |
| 10 | airport: wrong operations | UNNT_A1576/24, UNNT_A1331/24, UNNT_A1404/24 |
| 9 | airport: status restricted read as information | VYYF_A0070/24, VYYF_B0071/24, UNNT_A1576/24 |
| 9 | airport: status information read as restricted | LFFF_B1157/24, LFFF_C0862/24, LFFF_C0827/24 |
| 8 | taxiway: wrong taxiway label | YMMM_H1654/24, WMFC_A1007/24, LECM_B2106/24 |

## What this means
1. The pipeline left 24 silent misses, one prompt left 58, and the keyword rules left 186. The intervals of the pipeline and one prompt overlap slightly.
2. No false restriction passed without review on the test notices. This is a result on these notices and not a guarantee.
3. The silent misses happen where the model and the keyword rules make the same mistake. A check built from the keyword rules cannot find those cases.
4. The validation split showed 2 silent misses among 430 restrictions. On the test notices the pipeline missed 2.0% silently and sent 27.2% of restrictions to a person. The validation split was too small to predict the silent misses well.

## What failed
1. Repeated extraction did not help. It cost three times as much and removed no silent miss that the keyword rules had not already removed.
2. The test run stopped once because Bedrock limits this account to 50 requests per minute. At that point 947 answers were saved and no score had been computed. The run continued with fewer parallel requests, the same prompt and the same rule.
3. The model did not expand every taxiway range. The code does not check for the word THRU.
4. Some closures inside notices about opening hours were read as open.
5. These failures were found on the test split. A fix cannot be scored on the same 1,000 notices, so this gate does not change the pipeline.

## Probable label errors
KZOA_A0420/24: the text closes KSMF runway 17R/35L. The labels also hold runways 17L and 35R at KRNO, which the text does not mention. The label and the score stay unchanged, so these two items still count as missed.

## Limits
1. Gate 0 found other doubtful labels.
2. The pipeline missed 2.0% of restrictions silently and sent 27.2% of them to a person. The first number holds only if that person reads every notice correctly.
3. The texts come from the public Knots dataset. They are quoted here because the pass rule requires them.

## Cost
The test run cost $2.64, from measured tokens and the AWS price list. Repeated extraction on the validation notices was paid separately before it.
