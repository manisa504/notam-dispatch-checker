# Data: NOTAM Dispatch Checker

## Knots labeled NOTAM dataset
Source: https://github.com/Estrellajer/Knots

I counted 10,746 labeled notices in its ten main files. 10,278 of them contain no Chinese text. Labels cover runways, taxiways, stands, lights, airspace and more.

Terms and limits: The README claims Apache 2.0, but the repository has no license file. Link to it and do not republish it.

Downloaded on 2026-12-25 from commit `8935617c3cec30fd05534d4aa53e8acf6048ab78`.

```
git clone https://github.com/Estrellajer/Knots data/raw/knots
git -C data/raw/knots checkout 8935617c3cec30fd05534d4aa53e8acf6048ab78
```

| File | SHA 256 |
|---|---|
| knots/airport.json | `fbfd7c68aa918e8e8d5e128e217a6ffc7184df7362f1ee953c47117853351a7a` |
| knots/airway.json | `d206ed435bb492aaff40e4ce18ab2f2dedf817d64e9ba94c96a69f6b7250ca03` |
| knots/area.json | `dd1569eb7117237703218c399180221738f291484fe46302af6663cd6f3728a7` |
| knots/light.json | `0c3349e7840a1fadc4abe7eb775c10adcd6d3dfaf4e5cbf03c144a9f74d8bda1` |
| knots/navigation.json | `23c5a944976bc7b6f34bdb2874f589bb1755f39c288047ec1fbe168d24bce0db` |
| knots/procedure.json | `2f18bd22d18239e358d97bb8040f627385c64c22fb7f7986c4d935afe349a40f` |
| knots/runway.json | `5d2e53cc8781ef661eb6f48ea72cfede44396332678e927bbd2099c154652421` |
| knots/stand.json | `e262e3d9b133447b2e78934e94f084b9380072114676a4aa773ab623302557e1` |
| knots/standard.json | `f96f1e8a77619a18990820cf9d59c1aca710639ded5690b7c51adaee2da83b22` |
| knots/taxiway.json | `4672c26d1d1143e22458beac5bcb86253b52d7362dc9c30e372d5eab2d450c62` |

The project uses the runway, taxiway and airport files. Together they hold 1,869 notices without Chinese text and 2,998 labeled items. Runway and airport labels are "ltd", "open" and "tips". None of them means closed.

The three files hold 1,922 notices. The 53 notices with Chinese text (37 runway, 16 airport) are the only labeled notices of these types that no split uses.

## Knots paper
Source: https://arxiv.org/abs/2511.12630

Explains the label fields. It reports 12,347 notices, which is more than the public files contain.

Terms and limits: Use it for field definitions.

The paper was not downloaded at Gate 0, so no checksum exists.

## OurAirports
Source: https://ourairports.com/data/

Airport and runway identifiers for checking extracted values.

Terms and limits: Released to the public domain.

Downloaded on 2026-12-25. The site updates these files often, so a later download will have a different checksum.

```
curl -sSfL -o data/raw/airports.csv https://davidmegginson.github.io/ourairports-data/airports.csv
curl -sSfL -o data/raw/runways.csv https://davidmegginson.github.io/ourairports-data/runways.csv
```

| File | SHA 256 |
|---|---|
| airports.csv | `6580b6598505f8965c96f48dd2409a5891d18250860ab2b519ca6466d7b2dc5b` |
| runways.csv | `1c3d2d12f96784f2efd2b749d8134af9f2a4142c908f68bf28ccc9bb9a3e2e7f` |

Some airports are out of date. Runway numbers may lack the leading zero.

## Main limit
The dataset has no start or end field. A rough text search finds dates or hours inside 441 of the 1,869 messages. Flight scenarios therefore use invented times, and the README says so.

Put downloads in data/raw. Git ignores that folder.
