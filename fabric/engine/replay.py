"""replay.py - offline replay of the gold build and risk model on the generated CSVs, shaped as the Copy job lands Dataverse rows.

    python replay.py <csv_dir> <facts.json>
Recomputes every fact that gold alone can answer and compares it with facts.json; prints the risk model's held-out result.
Exit 0 when every comparable fact matches.
"""
import csv
import datetime as dt
import json
import os
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gold_build as GB  # noqa: E402
import risk as RK  # noqa: E402

NS = uuid.UUID("11111111-2222-3333-4444-555555555555")


def gid(kind, key):
    return str(uuid.uuid5(NS, kind + "|" + key)) if key else None


def bronze_from_csv(d):
    rd = lambda n: list(csv.DictReader(open(os.path.join(d, n), encoding="utf-8")))  # noqa: E731
    B = {}
    B["srv_teammember"] = [{"srv_teammemberid": gid("t", r["code"]), "srv_code": r["code"], "srv_name": r["name"], "srv_role": r["role"],
                            "srv_region": r["region"]} for r in rd("team.csv")]
    B["srv_actionrule"] = [{"srv_actionruleid": gid("r", r["rule_code"]), "srv_code": r["rule_code"], "srv_name": r["finding"]} for r in rd("action_rules.csv")]
    B["srv_centre"] = [{"srv_centreid": gid("c", r["code"]), "srv_code": r["code"], "srv_name": r["name"], "srv_region": r["region"],
                        "srv_state": r["state"], "srv_area": r["area"], "srv_ownership": r["ownership"], "srv_hastaska": r["has_taska"],
                        "srv_capacitytadika": r["capacity_tadika"], "srv_capacitytaska": r["capacity_taska"], "srv_openedon": r["opened"] + " 00:00:00",
                        "srv_coach": gid("t", r["coach_code"]), "srv_principal": r["principal"], "srv_latitude": r["lat"], "srv_longitude": r["lon"]}
                       for r in rd("centres.csv")]
    B["srv_visitplan"] = [{"srv_visitplanid": gid("p", r["plan_key"]), "srv_name": r["plan_key"], "srv_centre": gid("c", r["centre_code"]),
                           "srv_coach": gid("t", r["coach_code"]), "srv_plannedfor": r["planned_for"], "srv_status": r["status"],
                           "srv_tieratplan": r["tier_at_plan"], "srv_objective": r["objective"], "srv_visitref": r["visit_ref"] or None, "srv_approval": r["approval"]} for r in rd("plans.csv")]
    B["srv_visit"] = [{"srv_visitid": gid("v", r["visit_ref"]), "srv_name": r["visit_ref"], "srv_centre": gid("c", r["centre_code"]),
                       "srv_coach": gid("t", r["coach_code"]), "srv_plan": gid("p", r["plan_key"]), "srv_visitdate": r["visit_date"],
                       "srv_objective": r["objective"], "srv_objective2": r["objective2"] or None, "srv_relationship": r["relationship"], "srv_readiness": r["readiness"], "srv_capability": r["capability"],
                       "srv_environment": r["environment"], "srv_passes": r["passes"], "srv_compregistration": r["comp_registration"],
                       "srv_compfiredrill": r["comp_firedrill"], "srv_compfirstaid": r["comp_firstaid"], "srv_activities": r["activities"],
                       "srv_whatworked": r["what_worked"], "srv_whatdidnt": r["what_didnt"], "srv_helprank1": r["help_rank1"], "srv_helprank2": r["help_rank2"],
                       "srv_visitscore": r["visit_score"], "srv_status": r["status"]} for r in rd("visits.csv")]
    B["srv_action"] = [{"srv_actionid": gid("a", r["action_ref"]), "srv_name": r["action_ref"], "srv_centre": gid("c", r["centre_code"]),
                        "srv_coach": gid("t", r["coach_code"]), "srv_rule": gid("r", r["rule_code"]), "srv_visit": gid("v", r["visit_ref"]),
                        "srv_finding": r["finding"], "srv_category": r["category"], "srv_ownerrole": r["owner_role"], "srv_raisedon": r["raised_on"],
                        "srv_dueon": r["due_on"], "srv_doneon": r["done_on"] or None, "srv_closedon": r["closed_on"] or None, "srv_status": r["status"],
                        "srv_escalated": r["escalated"], "srv_escalatedon": r["escalated_on"] or None, "srv_verifycount": r["verify_count"],
                        "srv_assignedto": gid("t", r["assigned_code"]), "srv_escalatedto": r["escalated_to"] or None}
                       for r in rd("actions.csv")]
    return B, rd("outcomes.csv")


def gold_facts(T, asof):
    """The facts.json measures, computed from gold rows the way the DAX measures will."""
    plans_due = [p for p in T["fact_plan"] if p["IsDue"]]
    done = sum(p["Status"] == "Done" for p in plans_due)
    missed = sum(p["Status"] == "Missed" for p in plans_due)
    last = max(r["MonthStart"] for r in T["fact_centre_month"])
    cur = [r for r in T["fact_centre_month"] if r["MonthStart"] == last]
    rated = [r["HealthIndex"] for r in cur if r["HealthIndex"] is not None]
    A = T["fact_action"]
    fixed = [a for a in A if a["Status"] == "Fixed"]
    held = [a for a in A if a["FixHeld"] in ("Held", "Not held")]
    cen = {c["CentreCode"]: c for c in T["dim_centre"]}
    f = {"centres": len(T["dim_centre"]), "visits": len(T["fact_visit"]), "unplanned_visits": sum(1 - v["IsPlanned"] for v in T["fact_visit"]),
         "plans_due": len(plans_due), "plans_done": done, "plans_missed": missed, "coverage": done / (done + missed),
         "health_index": sum(rated) / len(rated), "tier_champion": sum(r["Tier"] == "Champion" for r in cur),
         "tier_developing": sum(r["Tier"] == "Developing" for r in cur), "tier_critical": sum(r["Tier"] == "Critical" for r in cur),
         "actions_raised": len(A), "actions_open": sum(a["Status"] == "Open" for a in A), "actions_awaiting": sum(a["Status"] == "Awaiting check" for a in A),
         "actions_overdue": sum(a["IsOverdue"] for a in A), "actions_escalated_open": sum(a["IsOpen"] and a["EscalatedFlag"] for a in A),
         "actions_fixed": len(fixed), "days_to_close": sum(a["DaysToClose"] for a in fixed) / len(fixed),
         "days_to_done": sum(a["DaysToDone"] for a in A if a["DaysToDone"] is not None) / sum(1 for a in A if a["DaysToDone"] is not None),
         "fix_held": sum(a["FixHeld"] == "Held" for a in held) / len(held),
         "enrolled_nov_2026": sum(r["Enrolled"] or 0 for r in T["fact_centre_month"] if r["MonthStart"] == dt.date(2026, 11, 1)),
         "enrolled_nov_2025": sum(r["Enrolled"] or 0 for r in T["fact_centre_month"] if r["MonthStart"] == dt.date(2025, 11, 1)),
         "escalation_share_all": sum(a["EscalatedFlag"] for a in A) / len(A),
         "escalation_share_t05": sum(a["EscalatedFlag"] for a in A if a["CoachCode"] == "T05") / sum(1 for a in A if a["CoachCode"] == "T05")}
    jf = [r["HealthIndex"] for r in cur if cen[r["CentreCode"]]["Region"] == "Johor" and cen[r["CentreCode"]]["Ownership"] == "Franchised"
          and r["HealthIndex"] is not None]
    f["johor_franchised_hi"] = sum(jf) / len(jf)
    kv = [p for p in plans_due if p["CentreCode"].startswith("SR-KV") and dt.date(2025, 7, 1) <= p["PlannedFor"] <= dt.date(2025, 9, 30)]
    f["kv_q3_2025_coverage"] = sum(p["Status"] == "Done" for p in kv) / sum(p["Status"] in ("Done", "Missed") for p in kv)
    q1 = [v for v in T["fact_visit"] if dt.date(2026, 1, 1) <= v["VisitDate"] <= dt.date(2026, 3, 31)]
    f["kp2026_share_q1_2026"] = sum(v["Objective"] == "Curriculum coaching (KP2026)" for v in q1) / len(q1)
    dn = {}
    for x in T["fact_finding"]:
        if x["Kind"] == "Did not work":
            dn[x["Item"]] = dn.get(x["Item"], 0) + 1
    f["top_didnt_count"] = max(dn.values())
    h1 = {}
    for x in T["fact_finding"]:
        if x["Kind"] == "Would help most":
            h1[x["Item"]] = h1.get(x["Item"], 0) + 1
    f["top_help_count"] = max(h1.values())
    return f


def main(src, facts_path):
    asof = dt.date(2026, 12, 11)
    B, outc = bronze_from_csv(src)
    T, spec = GB.build(B, outc, asof)
    print("meta", T["_meta"][0])
    for k in spec:
        cols = {c for c, _ in spec[k]}
        extra = [c for c in (T[k][0].keys() if T[k] else []) if c not in cols]
        missing = [c for c in cols if T[k] and c not in T[k][0]]
        if extra or missing:
            print("SPEC MISMATCH", k, "extra", extra, "missing", missing)
    g = gold_facts(T, asof)
    facts = json.load(open(facts_path, encoding="utf-8"))["facts"]
    bad, n = 0, 0
    for fa in facts:
        if fa["id"] not in g:
            print("  [skip] %s (no gold-only recount)" % fa["id"])
            continue
        n += 1
        okk = abs(g[fa["id"]] - fa["value"]) <= max(fa["tol"], 1e-9)
        bad += 0 if okk else 1
        print("  [%s] %-24s gold %s  facts %s" % ("ok" if okk else "MISMATCH", fa["id"], round(g[fa["id"]], 6), round(fa["value"], 6)))
    res = RK.fit_eval(T["fact_centre_quarter"])
    print(json.dumps(res["metrics"], indent=1))
    scores = sorted(res["scores"].items(), key=lambda kv: -kv[1])[:8]
    print("top risk now:", [(k, round(v, 3)) for k, v in scores])
    print("[scan] %d fact(s) compared, %d mismatch(es); %d quarter rows, %d month rows" % (n, bad, len(T["fact_centre_quarter"]), len(T["fact_centre_month"])))
    print("VERDICT", "REPLAY_OK" if bad == 0 and n > 0 and T["_meta"][0]["score_mismatches"] == 0 else "REPLAY_FAIL")
    return T, res


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
