# Centre visit loop: Power Apps, Power Automate, Fabric and Power BI

A programme coach opens a phone app, sees which early-education centres to visit today and why, checks in and files a survey.
Each problem in the survey becomes an action with an owner and a due date. Overdue actions are chased and escalated. The next
visit checks whether the fix held. Every night Fabric scores each centre and writes a visit priority back to the app.

**Sarang Riang Early Years is a fictional Malaysian company and all data is synthetic.** There are no child or parent records:
children appear only as a count per centre. There is no live link; the repository builds every part in your own tenant.

**Rebuild guide:** https://biventure2025.github.io/centre-visit-loop/docs/guide.html

![Four screens of the phone app](docs/img/app_screens.jpg)

![Overview page of the report](docs/img/report_overview.jpg)

## The loop

| Step | Part | What happens |
|---|---|---|
| Plan | Cloud flow, desk app | On the 1st, a flow proposes the visits due this month. The regional lead approves them in the desk app |
| Visit | Phone app | The coach sees the day's visits, highest priority first, and checks in |
| Survey | Phone app | Two short steps. The visit score shows as the answers go in |
| Act | Cloud flow | Each problem found becomes an action, due by rule: compliance 7 days, environment 14, coaching plan 30, others 21 |
| Verify | Phone app | At the next visit the coach marks each earlier action fixed or not fixed. Actions 7 days late go to the regional lead |
| Score | Microsoft Fabric | A nightly pipeline copies the visits in, builds gold tables, ranks the centres and writes the result back to Dataverse |

## Results

- The night ran by itself 13 times out of 13 from 14 to 26 December 2026, and so did the daily reminder flow.
- 29 of 29 headline figures returned by the model equal an independent recount from the raw data.
- One scoring rule: Python and the app give the same answer on every test case, and the nightly run re-checked all 1,231 visits with 0 differences.
- The risk model **did not** earn its place: AUC 0.505 on the held-out quarter, against a floor of 0.60 set beforehand. The visit priority uses a plain rule instead, and the report says so.

## What is in the repository

| Folder | What is in it |
|---|---|
| `data/` | The seeded generator, the scoring rule with its test cases, the oracle and the 29 facts |
| `dataverse/` | Tables, seed load, three cloud flows, the desk app and three security roles, all by the Dataverse Web API |
| `app/` | The phone app as `.pa.yaml`, its generator and the theme |
| `fabric/` | Workspace set-up, Copy jobs, the gold notebook and its engine, the pipeline, and an offline replay |
| `model/` | The Direct Lake model (TMDL) and the 9-page report (PBIR), with the script that writes both |
| `kit/` | Helpers the builders use |
| `docs/` | Rebuild guide, build record and next version |

The solution zip is not here. An exported canvas app carries the address of the environment it came from, so the repository
ships the source and `dataverse/export_solution.py`, which makes the package in your own environment.

## Known limits

The photo and location at check-in are built but **not tested on a real phone yet**. The monthly plan flow has not had its first
scheduled run (1 January 2027). There is no public report link, because Publish to web does not support row-level security.
The full list is in [docs/BUILD_RECORD.md](docs/BUILD_RECORD.md).

## Licence

MIT. Built by Yeong Wai Son, Kuala Lumpur. Contact: waisonyeong@gmail.com
