"""facts_build.py - facts sheet: every number the report states, recounted from the generated CSVs (not from gold), with the DAX
that must return it. Output: data/facts.json in answer_check.py's format.

    python facts_build.py <csv_dir> <facts.json>
As-of date 2026-12-11 (the data anchor). Definitions follow the brief section 7 and the measure contracts in the Design Package.
"""
import csv
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from scoring import health_index, tier  # noqa: E402

ASOF = dt.date(2026, 12, 11)
D = dt.timedelta


def main(src, dst):
    rd = lambda n: list(csv.DictReader(open(os.path.join(src, n), encoding="utf-8")))  # noqa: E731
    centres, plans, visits, actions, outcomes = rd("centres.csv"), rd("plans.csv"), rd("visits.csv"), rd("actions.csv"), rd("outcomes.csv")
    d = lambda s: dt.date.fromisoformat(s) if s else None  # noqa: E731
    due = [p for p in plans if d(p["planned_for"]) <= ASOF]
    done = sum(p["status"] == "Done" for p in due)
    missed = sum(p["status"] == "Missed" for p in due)
    byc = {}
    for v in sorted(visits, key=lambda v: (v["visit_date"], v["checkin"])):
        byc.setdefault(v["centre_code"], []).append(float(v["visit_score"]))
    his = {c["code"]: health_index(list(reversed(byc.get(c["code"], [])))) for c in centres}
    rated = [h for h in his.values() if h is not None]
    tiers = {t: sum(tier(h) == t for h in his.values()) for t in ("Champion", "Developing", "Critical", "Not rated")}
    open_a = [a for a in actions if a["status"] == "Open"]
    fixed = [a for a in actions if a["status"] == "Fixed"]
    days = [(d(a["closed_on"]) - d(a["raised_on"])).days for a in fixed]
    ddone = [(d(a["done_on"]) - d(a["raised_on"])).days for a in actions if a["done_on"]]
    window = [a for a in fixed if d(a["closed_on"]) <= ASOF - D(90)]
    held = [a for a in window if not any(b["centre_code"] == a["centre_code"] and b["finding"] == a["finding"]
                                         and d(a["closed_on"]) < d(b["raised_on"]) <= d(a["closed_on"]) + D(90) for b in actions)]
    didnt = {}
    for v in visits:
        for f in [x for x in v["what_didnt"].split(", ") if x]:
            didnt[f] = didnt.get(f, 0) + 1
    top = max(didnt, key=didnt.get)
    h1 = {}
    for v in visits:
        h1[v["help_rank1"]] = h1.get(v["help_rank1"], 0) + 1
    toph = max(h1, key=h1.get)
    enrol = lambda m: sum(int(o["enrolled_tadika"]) for o in outcomes if o["month"] == m)  # noqa: E731
    cmap = {c["code"]: c for c in centres}
    jf = [his[k] for k, c in cmap.items() if c["region"] == "Johor" and c["ownership"] == "Franchised" and his[k] is not None]
    kv = [p for p in due if p["centre_code"].startswith("SR-KV") and "2025-07-01" <= p["planned_for"] <= "2025-09-30"]
    kv_cov = sum(p["status"] == "Done" for p in kv) / sum(p["status"] in ("Done", "Missed") for p in kv)
    t5 = [a for a in actions if a["coach_code"] == "T05"]
    esc_t05 = sum(a["escalated"] == "Yes" for a in t5) / len(t5)
    esc_all = sum(a["escalated"] == "Yes" for a in actions) / len(actions)
    kp = [v for v in visits if "2026-01-01" <= v["visit_date"] <= "2026-03-31"]
    kp_share = sum(v["objective"] == "Curriculum coaching (KP2026)" for v in kp) / len(kp)

    M = "'Measures'"
    F = []

    def fact(i, dax, value, tol, source):
        F.append({"id": i, "dax": dax, "value": value, "tol": tol, "source": source})

    fact("centres", "[Centres]", len(centres), 0, "centres.csv rows")
    fact("visits", "[Visits]", len(visits), 0, "visits.csv rows")
    fact("unplanned_visits", "[Unplanned Visits]", sum(v["plan_key"] == "" for v in visits), 0, "visits.csv with no plan key")
    fact("plans_due", "[Plans Due]", len(due), 0, "plans.csv planned_for on or before 2026-12-11")
    fact("plans_done", "[Plans Done]", done, 0, "due plans with status Done")
    fact("plans_missed", "[Plans Missed]", missed, 0, "due plans with status Missed")
    fact("coverage", "[Coverage %]", done / (done + missed), 0.0001, "Done / (Done + Missed), due plans")
    fact("health_index", "[Health Index]", sum(rated) / len(rated), 0.01, "mean over rated centres of the average of each centre's last three visit scores")
    for t in ("Champion", "Developing", "Critical"):
        fact("tier_" + t.lower(), "[%s Centres]" % t, tiers[t], 0, "centres by tier from the health index at 2026-12-11")
    fact("actions_raised", "[Actions Raised]", len(actions), 0, "actions.csv rows")
    fact("actions_open", "[Open Actions]", len(open_a), 0, "status Open at 2026-12-11")
    fact("actions_awaiting", "[Awaiting Check]", sum(a["status"] == "Awaiting check" for a in actions), 0, "status Awaiting check")
    fact("actions_overdue", "[Overdue Actions]", sum(d(a["due_on"]) < ASOF for a in open_a), 0, "Open and due before 2026-12-11")
    fact("actions_escalated_open", "[Escalated Open Actions]", sum(a["escalated"] == "Yes" for a in open_a), 0, "Open and escalated")
    fact("actions_fixed", "[Actions Fixed]", len(fixed), 0, "status Fixed")
    fact("days_to_close", "[Avg Days to Close]", sum(days) / len(days), 0.01, "closed_on (checked fixed at a visit) - raised_on over Fixed actions")
    fact("days_to_done", "[Avg Days to Done]", sum(ddone) / len(ddone), 0.01, "done_on (centre marked it done) - raised_on, every action with a done date")
    fact("fix_held", "[Fix Held %]", len(held) / len(window), 0.0001,
         "Fixed actions closed by 2026-09-12 whose finding was not raised again at the centre within 90 days")
    fact("top_didnt_count", "CALCULATE ( [Findings], fact_finding[Kind] = \"Did not work\", fact_finding[Item] = \"%s\" )" % top, didnt[top], 0,
         "most frequent 'what did not work' item: " + top)
    fact("top_help_count", "CALCULATE ( [Findings], fact_finding[Kind] = \"Would help most\", fact_finding[Item] = \"%s\" )" % toph, h1[toph], 0,
         "most frequent rank-1 help item: " + toph)
    fact("enrolled_nov_2026", "CALCULATE ( [Enrolled], dim_date[Date] = DATE ( 2026, 11, 1 ) )", enrol("2026-11-01"), 0, "outcomes.csv November 2026")
    fact("enrolled_nov_2025", "CALCULATE ( [Enrolled], dim_date[Date] = DATE ( 2025, 11, 1 ) )", enrol("2025-11-01"), 0, "outcomes.csv November 2025")
    fact("johor_franchised_hi", "CALCULATE ( [Health Index], dim_centre[Region] = \"Johor\", dim_centre[Ownership] = \"Franchised\" )",
         sum(jf) / len(jf), 0.01, "planted pattern P2")
    fact("kv_q3_2025_coverage", "CALCULATE ( [Coverage %], dim_centre[Region] = \"Klang Valley\", DATESBETWEEN ( dim_date[Date], DATE ( 2025, 7, 1 ), DATE ( 2025, 9, 30 ) ) )",
         kv_cov, 0.0001, "planted pattern P3")
    fact("escalation_share_t05", "CALCULATE ( [Escalation Share], dim_team[TeamCode] = \"T05\" )", esc_t05, 0.0001, "planted pattern P4 (by raising coach)")
    fact("escalation_share_all", "[Escalation Share]", esc_all, 0.0001, "escalated actions / all actions")
    fact("kp2026_share_q1_2026", "CALCULATE ( [KP2026 Visit Share], DATESBETWEEN ( dim_date[Date], DATE ( 2026, 1, 1 ), DATE ( 2026, 3, 31 ) ) )",
         kp_share, 0.0001, "planted pattern P6")
    out = {"about": "facts: recounted from the generated CSVs (data/out) by facts_build.py, as of the data anchor 2026-12-11. "
                    "The model must return each value; answer_check.py compares them at the Build exit.",
           "anchor": ASOF.isoformat(), "facts": F}
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    json.dump(out, open(dst, "w", encoding="utf-8"), indent=1)
    print("[scan] %d fact(s) written from %d visits, %d actions, %d plans" % (len(F), len(visits), len(actions), len(plans)))
    for f in F:
        print("  %-26s %s" % (f["id"], f["value"]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
