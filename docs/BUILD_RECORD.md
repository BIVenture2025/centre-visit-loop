# P44 Centre Visit Loop (Sarang Riang): build record

Combined Solution, sample data, portfolio. Sarang Riang Early Years is a fictional company and all data is synthetic. There are no child or parent records: children appear only as a count per centre.
Built 12 and 13 December 2026; phone layout fixed and published 26 December 2026. Each line names the check that proves it.

## Components (26 in the brief)

| # | Component | Built? | Proof |
|---|---|---|---|
| 1 | Design package, mock-ups, measure contracts | Built | Second-agent audit: 15 findings, all fixed before the build |
| 2 | Data generator and oracle | Built | Regenerates the same totals; 29 facts recounted from the raw CSVs |
| 3 | Dataverse solution, 7 tables | Built | 13 lookups, 6 alternate keys. The Visit Finding table of the first design is not built: findings are split from the survey text in gold |
| 4 | Lesson Observation table | Not built | Nice-to-have, moved to the next version |
| 5 | Seed load | Built | 4,434 rows; row counts and control sums equal the CSVs |
| 6 | One scoring rule for app, data and gold | Built | 17 test vectors pass in Python; the 10 visit-score vectors also pass in the app on its self-test screen; 0 score mismatches on 1,231 visits in gold |
| 7 | Phone app, Sarang Visits | Built | Compiles with 0 errors; every screen walked through at desktop width (13 Dec) and at phone size in the Studio preview (26 Dec) |
| 8 | Desk app, Visit Desk | Built | ValidateApp success; opened in the browser |
| 9 | Security roles, three | Built | 21, 20 and 7 privileges read back |
| 10 | Flow: raise actions from a visit | Built | Live test: the 3 expected actions, right due date, owner and rule; none unexpected |
| 11 | Flow: remind and escalate, daily | Built | 13 of 13 scheduled runs succeeded, 14 to 26 December |
| 12 | Flow: monthly visit plan | Built | Flow checker 0 errors; first scheduled run is 1 January 2027, so it has not run on its schedule yet |
| 13 | Flow: weekly digest | Not built | Nice-to-have, moved to the next version |
| 14 | Fabric workspace and Lakehouse | Built | Created and listed by REST |
| 15 | Copy job, Dataverse to bronze | Built | 7 tables, row counts equal Dataverse. Full overwrite each night, not incremental |
| 16 | Monthly outcome file in bronze | Built | 1,472 centre-months read |
| 17 | Gold tables, replayed offline first | Built | 13 gold tables written and counted back |
| 18 | Centre health index and tier | Built | Equal to the independent recount |
| 19 | Centre risk model beside a baseline | Built, not used | Held-out AUC 0.505 against 0.480 for the baseline, under the 0.60 floor set before the test. The priority uses the stated rule instead |
| 20 | Visit priority and write-back | Built | 64 of 64 centre scores written back to Dataverse |
| 21 | Nightly pipeline | Built | 13 of 13 scheduled runs completed, 14 to 26 December, each in under 7 minutes |
| 22 | Direct Lake model with row-level security | Built | 13 tables, 17 relationships, 58 measures and 3 reusable functions; 29 of 29 facts returned by the model. Tidied on 26 December from 112 measures: 260,522 values compared before and after, none different |
| 23 | Report, 9 pages | Built | 81 visuals; validator and official CLI 0 errors; all 9 pages captured and looked at |
| 24 | Solution package | Built, not published | Validator 0 errors. The zip carries the address of the environment it came from, so the repository ships the source and the export script |
| 25 | Publish | Built | This repository, the rebuild guide and the portfolio card |
| 26 | Close | See the closure file | Kept with the project, not in the repository |

Built: 24 of 26. The two not built were marked nice-to-have in the brief.

## The loop, run once end to end (13 December)
Plan for Sarang Riang centre SR-JH05 on 14 December, check-in and survey in the app (score 61.25), plan set to Done, 2 actions raised by the flow, an earlier action checked as fixed, then the nightly run copied the visit into Fabric, scored the centres and wrote the scores back.

## Known limits
- The photo and location at check-in are built and save correctly when empty. They have **not been tested on a real phone**.
- The app was checked in the Power Apps preview at phone size, not in the phone app.
- No public report link: Publish to web does not support a model with row-level security.
- The risk model does not beat its floor on this data. It is logged and reported, and does not drive the priority.
- Principals have no app. They get one email per visit, and in this demo every email goes to one inbox.
- The company, centres and people are invented. The compliance checklist is the fictional company's own, not a legal checklist.
- The captures in the guide show the data as at 11 December 2026. The live demo keeps moving: actions become overdue as days pass.
- The model's AI access setting is left at its default, On, because the data is synthetic.

## Defects found by checking, and fixed
1. **Phone text at half size.** The app was made as a phone app, where one unit is half a screen pixel, so 14 px text showed at 7 px and buttons were too small to tap. Found in the phone-size preview. All sizes are now multiplied once in the generator.
2. Two score test vectors had wrong hand values.
3. A report subtitle read the wrong table, so every page subtitle failed; found in the first capture.
4. Age bands sorted A to Z instead of by age.
5. A tap on the tier label did not open the centre.
6. Tiles too short for their caption at phone size.
