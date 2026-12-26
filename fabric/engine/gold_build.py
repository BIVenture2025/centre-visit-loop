"""gold_build.py - bronze (Dataverse copies + outcome file) to gold tables, in plain Python so it replays offline before the tenant run.

build(bronze, outcomes, asof) -> (tables, spec)
  bronze:   {"srv_centre": [row, ...], ...} rows keyed by Dataverse logical names (lookups as GUID strings)
  outcomes: rows of outcomes.csv (strings)
  asof:     datetime.date; dates after it are the future (plans), statuses are read as they stand in Dataverse
  tables:   {"dim_centre": [dict, ...], ...}; spec: {"dim_centre": [(column, spark_type), ...]}
The scoring rule is scoring.py (the same file the generator and the app's vectors use).
"""
import datetime as dt
import uuid

import scoring as S

D = dt.timedelta
NS = uuid.UUID("5d7f3c1e-44a0-4b7e-9e2a-5a7a1c0e4444")
TIER_RANK = {"Champion": 3, "Developing": 2, "Critical": 1, "Not rated": 2}
FINDINGS_OF = (("srv_whatdidnt", "Did not work"), ("srv_whatworked", "Worked"), ("srv_activities", "Activity"))
COMP = (("srv_compregistration", "Registration certificate on display"), ("srv_compfiredrill", "Fire drill log up to date"),
        ("srv_compfirstaid", "First-aid kit complete"))


def d10(v):
    if v in (None, ""):
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    return dt.date.fromisoformat(str(v)[:10])


def num(v, f=float):
    return None if v in (None, "") else f(v)


def quarter_of(d):
    return "%d Q%d" % (d.year, (d.month - 1) // 3 + 1)


def quarter_bounds(t):
    y, q = int(t[:4]), int(t[-1])
    start = dt.date(y, 3 * (q - 1) + 1, 1)
    end = (dt.date(y + (q == 4), (3 * q) % 12 + 1, 1)) - D(1)
    return start, end


def next_quarter(t):
    y, q = int(t[:4]), int(t[-1])
    return "%d Q%d" % (y + (q == 4), q % 4 + 1)


def month_end(m):
    return dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1) - D(1)


def split_items(s):
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def centre_score_id(code):
    return str(uuid.uuid5(NS, "srv_centrescore|" + code))


def build(bronze, outcomes, asof):
    T = {}
    team = {r["srv_teammemberid"]: r for r in bronze["srv_teammember"]}
    tcode = {k: r["srv_code"] for k, r in team.items()}
    cen = {r["srv_centreid"]: r for r in bronze["srv_centre"]}
    ccode = {k: r["srv_code"] for k, r in cen.items()}
    rules = {r["srv_actionruleid"]: r["srv_code"] for r in bronze["srv_actionrule"]}
    plan_key = {r["srv_visitplanid"]: r["srv_name"] for r in bronze["srv_visitplan"]}
    visit_ref = {r["srv_visitid"]: r["srv_name"] for r in bronze["srv_visit"]}

    T["dim_team"] = sorted(({"TeamCode": r["srv_code"], "TeamName": r["srv_name"], "Role": r["srv_role"], "Region": r["srv_region"]}
                            for r in team.values()), key=lambda x: x["TeamCode"])
    T["dim_centre"] = sorted(({"CentreCode": r["srv_code"], "CentreName": r["srv_name"], "Region": r["srv_region"], "State": r["srv_state"],
                               "Area": r["srv_area"], "Ownership": r["srv_ownership"], "HasTaska": r["srv_hastaska"],
                               "CapacityTadika": num(r["srv_capacitytadika"], int), "CapacityTaska": num(r["srv_capacitytaska"], int),
                               "OpenedOn": d10(r["srv_openedon"]), "CoachCode": tcode.get(r.get("srv_coach")),
                               "CoachName": team[r["srv_coach"]]["srv_name"] if r.get("srv_coach") in team else None,
                               "Principal": r["srv_principal"], "Latitude": num(r["srv_latitude"]), "Longitude": num(r["srv_longitude"]),
                               "CentreId": r["srv_centreid"]} for r in cen.values()), key=lambda x: x["CentreCode"])
    coach_of = {c["CentreCode"]: c["CoachCode"] for c in T["dim_centre"]}

    # dates
    first, last = dt.date(2025, 1, 1), dt.date(2027, 3, 31)
    T["dim_date"] = []
    d = first
    while d <= last:
        ms = d.replace(day=1)
        t = quarter_of(d)
        T["dim_date"].append({"Date": d, "Year": d.year, "MonthStart": ms, "Month": d.strftime("%b %Y"), "MonthKey": d.year * 100 + d.month,
                              "Quarter": t, "QuarterKey": int(t[:4]) * 10 + int(t[-1]), "WeekStart": d - D(d.weekday()), "IsPast": 1 if d <= asof else 0})
        d += D(1)

    # visits and findings
    fv, ff, mism = [], [], 0
    for r in bronze["srv_visit"]:
        if (r.get("srv_status") or "Submitted") != "Submitted":
            continue
        vd = d10(r["srv_visitdate"])
        if vd is None or vd > asof:
            continue
        rd, cp, env, pas = num(r["srv_readiness"], int), num(r["srv_capability"], int), r["srv_environment"], num(r["srv_passes"], int)
        score = S.visit_score(rd, cp, env, pas)
        app = num(r.get("srv_visitscore"))
        same = 1 if app is not None and abs(app - score) < 0.005 else 0
        mism += 1 - same
        code = ccode.get(r["srv_centre"])
        fv.append({"VisitRef": r["srv_name"], "CentreCode": code, "CoachCode": tcode.get(r.get("srv_coach")), "VisitDate": vd,
                   "PlanKey": plan_key.get(r.get("srv_plan")), "IsPlanned": 1 if r.get("srv_plan") else 0, "Objective": r["srv_objective"], "Objective2": r.get("srv_objective2"),
                   "Relationship": r["srv_relationship"], "Readiness": rd, "Capability": cp, "Environment": env, "Passes": pas,
                   "VisitScore": score, "AppScore": app, "ScoreMatches": same, "Quarter": quarter_of(vd)})
        base = {"VisitRef": r["srv_name"], "CentreCode": code, "VisitDate": vd}
        for col, kind in FINDINGS_OF:
            for it in split_items(r.get(col)):
                ff.append(dict(base, Kind=kind, Item=it))
        for col, kind in (("srv_helprank1", "Would help most"), ("srv_helprank2", "Would help next")):
            if r.get(col):
                ff.append(dict(base, Kind=kind, Item=r[col]))
        if env in ("Needs work", "Poor"):
            ff.append(dict(base, Kind="Environment", Item="Environment: " + env))
        for col, label in COMP:
            if (r.get(col) or "Yes") == "No":
                ff.append(dict(base, Kind="Compliance failed", Item=label))
    T["fact_visit"] = sorted(fv, key=lambda x: (x["VisitDate"], x["VisitRef"]))
    T["fact_finding"] = ff

    T["fact_plan"] = sorted(({"PlanKey": r["srv_name"], "CentreCode": ccode.get(r["srv_centre"]), "CoachCode": tcode.get(r.get("srv_coach")),
                              "PlannedFor": d10(r["srv_plannedfor"]), "Status": r["srv_status"], "TierAtPlan": r["srv_tieratplan"],
                              "Objective": r["srv_objective"], "Approval": r.get("srv_approval"), "IsDue": 1 if d10(r["srv_plannedfor"]) <= asof else 0, "VisitRef": r.get("srv_visitref")}
                             for r in bronze["srv_visitplan"]), key=lambda x: (x["PlannedFor"], x["PlanKey"]))

    # actions
    acts = []
    for r in bronze["srv_action"]:
        raised, due, done, closed = d10(r["srv_raisedon"]), d10(r["srv_dueon"]), d10(r.get("srv_doneon")), d10(r.get("srv_closedon"))
        st = r["srv_status"]
        is_open = 1 if st == "Open" else 0
        acts.append({"ActionRef": r["srv_name"], "CentreCode": ccode.get(r["srv_centre"]), "CoachCode": tcode.get(r.get("srv_coach")),
                     "RuleCode": rules.get(r.get("srv_rule")), "Finding": r["srv_finding"], "Category": r["srv_category"], "OwnerRole": r["srv_ownerrole"],
                     "RaisedOn": raised, "DueOn": due, "DoneOn": done, "ClosedOn": closed, "Status": st, "Escalated": r.get("srv_escalated") or "No",
                     "EscalatedFlag": 1 if r.get("srv_escalated") == "Yes" else 0, "EscalatedOn": d10(r.get("srv_escalatedon")),
                     "VerifyCount": num(r.get("srv_verifycount"), int) or 0, "RaisedVisitRef": visit_ref.get(r.get("srv_visit")),
                     "DaysToClose": (closed - raised).days if st == "Fixed" and closed else None, "DaysToDone": (done - raised).days if done else None,
                     "AssignedTo": tcode.get(r.get("srv_assignedto")), "EscalatedTo": r.get("srv_escalatedto"),
                     "DaysOpen": (asof - raised).days if st != "Fixed" else None, "IsOpen": is_open,
                     "IsOverdue": 1 if is_open and due < asof else 0})
    by_cf = {}
    for a in acts:
        by_cf.setdefault((a["CentreCode"], a["Finding"]), []).append(a["RaisedOn"])
    for a in acts:
        if a["Status"] == "Fixed" and a["ClosedOn"]:
            if a["ClosedOn"] > asof - D(90):
                a["FixHeld"] = "Too recent"
            else:
                again = any(a["ClosedOn"] < x <= a["ClosedOn"] + D(90) for x in by_cf[(a["CentreCode"], a["Finding"])])
                a["FixHeld"] = "Not held" if again else "Held"
        else:
            a["FixHeld"] = None
        if a["Status"] == "Fixed":
            a["AgeBand"], a["AgeBandOrder"] = None, None
        else:
            n = a["DaysOpen"]
            a["AgeBandOrder"] = 1 if n <= 7 else (2 if n <= 30 else (3 if n <= 60 else 4))
            a["AgeBand"] = ["0-7 days", "8-30 days", "31-60 days", "Over 60 days"][a["AgeBandOrder"] - 1]
    T["fact_action"] = sorted(acts, key=lambda x: (x["RaisedOn"], x["ActionRef"]))

    # per-centre history used by the month and quarter snapshots
    vis_by = {}
    for v in T["fact_visit"]:
        vis_by.setdefault(v["CentreCode"], []).append((v["VisitDate"], v["VisitScore"]))
    out_by = {}
    for o in outcomes:
        out_by.setdefault(o["centre_code"], {})[d10(o["month"])] = o
    last_out = max(d10(o["month"]) for o in outcomes)

    def hi_at(code, day):
        sc = [s for (vd, s) in reversed(vis_by.get(code, [])) if vd <= day]
        return S.health_index(sc)

    def last_visit(code, day):
        v = [vd for (vd, _s) in vis_by.get(code, []) if vd <= day]
        return max(v) if v else None

    def open_at(code, day, overdue=False):
        n = 0
        for a in acts_by.get(code, []):
            if a["RaisedOn"] <= day and (a["ClosedOn"] is None or a["ClosedOn"] > day):
                if not overdue or (a["DueOn"] < day and (a["DoneOn"] is None or a["DoneOn"] > day)):
                    n += 1
        return n

    acts_by = {}
    for a in acts:
        acts_by.setdefault(a["CentreCode"], []).append(a)
    plans_by = {}
    for p in T["fact_plan"]:
        plans_by.setdefault(p["CentreCode"], []).append(p)

    months, m = [], dt.date(2025, 1, 1)
    while m <= asof:
        months.append(m)
        m = month_end(m) + D(1)
    cm = []
    for c in T["dim_centre"]:
        code = c["CentreCode"]
        for m in months:
            end = min(month_end(m), asof)
            hi = hi_at(code, end)
            pl = [p for p in plans_by.get(code, []) if m <= p["PlannedFor"] <= end]
            o = out_by.get(code, {}).get(m)
            cm.append({"CentreCode": code, "CoachCode": coach_of[code], "MonthStart": m, "SnapshotDate": end, "HealthIndex": hi, "Tier": S.tier(hi),
                       "VisitsInMonth": sum(1 for (vd, _s) in vis_by.get(code, []) if m <= vd <= end),
                       "PlansDue": len(pl), "PlansDone": sum(p["Status"] == "Done" for p in pl), "PlansMissed": sum(p["Status"] == "Missed" for p in pl),
                       "OpenActionsEnd": open_at(code, end), "OverdueActionsEnd": open_at(code, end, True),
                       "Enrolled": num(o["enrolled_tadika"], int) if o else None, "EnrolledTaska": num(o["enrolled_taska"], int) if o else None,
                       "CapacityTadika": num(o["capacity_tadika"], int) if o else None, "NewEnrolments": num(o["new_enrolments"], int) if o else None,
                       "Withdrawals": num(o["withdrawals"], int) if o else None, "AttendanceRate": num(o["attendance_rate"]) if o else None,
                       "ParentPulse": num(o["parent_pulse"]) if o else None, "PulseResponses": num(o["pulse_responses"], int) if o else None,
                       "FeeCollectionRate": num(o["fee_collection_rate"]) if o else None})
    T["fact_centre_month"] = cm

    # quarter features and labels for the risk model
    terms, t = [], "2025 Q1"
    while quarter_bounds(t)[0] <= asof:
        terms.append(t)
        t = next_quarter(t)

    def enrol_end(code, t_):
        s, e = quarter_bounds(t_)
        ms = [k for k in out_by.get(code, {}) if s <= k <= min(e, last_out)]
        return num(out_by[code][max(ms)]["enrolled_tadika"], int) if ms else None

    ft = []
    for c in T["dim_centre"]:
        code = c["CentreCode"]
        prev = None
        for t_ in terms:
            s, e = quarter_bounds(t_)
            end = min(e, asof)
            hi_e, hi_s = hi_at(code, end), hi_at(code, s - D(1))
            pl = [p for p in plans_by.get(code, []) if s <= p["PlannedFor"] <= end]
            done, missed = sum(p["Status"] == "Done" for p in pl), sum(p["Status"] == "Missed" for p in pl)
            mo = [out_by.get(code, {}).get(k) for k in sorted(out_by.get(code, {})) if s <= k <= end]
            mo = [x for x in mo if x]
            en_e = enrol_end(code, t_)
            en_p = enrol_end(code, terms[terms.index(t_) - 1]) if terms.index(t_) else None
            row = {"CentreCode": code, "Quarter": t_, "QuarterEnd": end, "Complete": 1 if e <= asof else 0,
                   "HealthIndexEnd": hi_e, "HealthIndexChange": (hi_e - hi_s) if hi_e is not None and hi_s is not None else 0.0,
                   "TierEnd": S.tier(hi_e), "TierRank": TIER_RANK[S.tier(hi_e)], "VisitsInQuarter": sum(1 for (vd, _s) in vis_by.get(code, []) if s <= vd <= end),
                   "PlansMissedInQuarter": missed, "CoverageInQuarter": (done / (done + missed)) if done + missed else None,
                   "OpenActionsEnd": open_at(code, end), "OverdueActionsEnd": open_at(code, end, True),
                   "ActionsRaisedInQuarter": sum(1 for a in acts_by.get(code, []) if s <= a["RaisedOn"] <= end),
                   "EscalatedInQuarter": sum(1 for a in acts_by.get(code, []) if a["EscalatedOn"] and s <= a["EscalatedOn"] <= end),
                   "EnrolledEnd": en_e, "EnrolChangePct": ((en_e - en_p) / en_p) if en_e and en_p else 0.0,
                   "AttendanceAvg": (sum(float(x["attendance_rate"]) for x in mo) / len(mo)) if mo else None,
                   "PulseAvg": (sum(float(x["parent_pulse"]) for x in mo) / len(mo)) if mo else None,
                   "Franchised": 1 if c["Ownership"] == "Franchised" else 0, "HasTaska": 1 if c["HasTaska"] == "Yes" else 0}
            row["SlippedThisQuarter"] = 1 if prev and (row["TierRank"] < prev["TierRank"] or
                                                    (en_e is not None and prev["EnrolledEnd"] and en_e <= 0.95 * prev["EnrolledEnd"])) else 0
            ft.append(row)
            prev = row
    by_ct = {(r["CentreCode"], r["Quarter"]): r for r in ft}
    for r in ft:
        nx = by_ct.get((r["CentreCode"], next_quarter(r["Quarter"])))
        if nx and nx["Complete"] and nx["EnrolledEnd"] is not None and r["EnrolledEnd"]:
            r["SlippedNext"] = 1 if (nx["TierRank"] < r["TierRank"] or nx["EnrolledEnd"] <= 0.95 * r["EnrolledEnd"]) else 0
        else:
            r["SlippedNext"] = None
    T["fact_centre_quarter"] = ft

    # current state per centre (the risk notebook adds risk, priority and rank)
    cur = []
    for c in T["dim_centre"]:
        code = c["CentreCode"]
        hi = hi_at(code, asof)
        tr = S.tier(hi)
        lv = last_visit(code, asof)
        freq = S.FREQ_WEEKS[tr] * 7
        cur.append({"CentreCode": code, "CentreId": c["CentreId"], "CoachCode": coach_of[code], "HealthIndex": hi, "Tier": tr,
                    "LastVisit": lv, "DaysSinceVisit": (asof - lv).days if lv else None, "FrequencyDays": freq,
                    "NextVisitDue": (lv + D(freq)) if lv else asof, "OverdueActions": open_at(code, asof, True), "OpenActions": open_at(code, asof),
                    "AsOf": asof})
    T["centre_current"] = cur
    T["_meta"] = [{"asof": asof, "visits": len(fv), "score_mismatches": mism, "findings": len(ff), "actions": len(acts), "terms": len(terms),
                   "months": len(months)}]
    return T, SPEC


SPEC = {
    "dim_team": [("TeamCode", "string"), ("TeamName", "string"), ("Role", "string"), ("Region", "string")],
    "dim_centre": [("CentreCode", "string"), ("CentreName", "string"), ("Region", "string"), ("State", "string"), ("Area", "string"),
                   ("Ownership", "string"), ("HasTaska", "string"), ("CapacityTadika", "bigint"), ("CapacityTaska", "bigint"), ("OpenedOn", "date"),
                   ("CoachCode", "string"), ("CoachName", "string"), ("Principal", "string"), ("Latitude", "double"), ("Longitude", "double"),
                   ("CentreId", "string")],
    "dim_date": [("Date", "date"), ("Year", "bigint"), ("MonthStart", "date"), ("Month", "string"), ("MonthKey", "bigint"), ("Quarter", "string"),
                 ("QuarterKey", "bigint"), ("WeekStart", "date"), ("IsPast", "bigint")],
    "fact_visit": [("VisitRef", "string"), ("CentreCode", "string"), ("CoachCode", "string"), ("VisitDate", "date"), ("PlanKey", "string"),
                   ("IsPlanned", "bigint"), ("Objective", "string"), ("Objective2", "string"), ("Relationship", "string"), ("Readiness", "bigint"), ("Capability", "bigint"),
                   ("Environment", "string"), ("Passes", "bigint"), ("VisitScore", "double"), ("AppScore", "double"), ("ScoreMatches", "bigint"),
                   ("Quarter", "string")],
    "fact_finding": [("VisitRef", "string"), ("CentreCode", "string"), ("VisitDate", "date"), ("Kind", "string"), ("Item", "string")],
    "fact_plan": [("PlanKey", "string"), ("CentreCode", "string"), ("CoachCode", "string"), ("PlannedFor", "date"), ("Status", "string"),
                  ("TierAtPlan", "string"), ("Objective", "string"), ("Approval", "string"), ("IsDue", "bigint"), ("VisitRef", "string")],
    "fact_action": [("ActionRef", "string"), ("CentreCode", "string"), ("CoachCode", "string"), ("RuleCode", "string"), ("Finding", "string"),
                    ("Category", "string"), ("OwnerRole", "string"), ("RaisedOn", "date"), ("DueOn", "date"), ("DoneOn", "date"), ("ClosedOn", "date"),
                    ("Status", "string"), ("Escalated", "string"), ("EscalatedFlag", "bigint"), ("EscalatedOn", "date"), ("VerifyCount", "bigint"),
                    ("RaisedVisitRef", "string"), ("DaysToClose", "bigint"), ("DaysToDone", "bigint"), ("AssignedTo", "string"), ("EscalatedTo", "string"), ("DaysOpen", "bigint"), ("IsOpen", "bigint"), ("IsOverdue", "bigint"),
                    ("FixHeld", "string"), ("AgeBand", "string"), ("AgeBandOrder", "bigint")],
    "fact_centre_month": [("CentreCode", "string"), ("CoachCode", "string"), ("MonthStart", "date"), ("SnapshotDate", "date"), ("HealthIndex", "double"), ("Tier", "string"),
                          ("VisitsInMonth", "bigint"), ("PlansDue", "bigint"), ("PlansDone", "bigint"), ("PlansMissed", "bigint"),
                          ("OpenActionsEnd", "bigint"), ("OverdueActionsEnd", "bigint"), ("Enrolled", "bigint"), ("EnrolledTaska", "bigint"),
                          ("CapacityTadika", "bigint"), ("NewEnrolments", "bigint"), ("Withdrawals", "bigint"), ("AttendanceRate", "double"),
                          ("ParentPulse", "double"), ("PulseResponses", "bigint"), ("FeeCollectionRate", "double")],
    "fact_centre_quarter": [("CentreCode", "string"), ("Quarter", "string"), ("QuarterEnd", "date"), ("Complete", "bigint"), ("HealthIndexEnd", "double"),
                         ("HealthIndexChange", "double"), ("TierEnd", "string"), ("TierRank", "bigint"), ("VisitsInQuarter", "bigint"),
                         ("PlansMissedInQuarter", "bigint"), ("CoverageInQuarter", "double"), ("OpenActionsEnd", "bigint"), ("OverdueActionsEnd", "bigint"),
                         ("ActionsRaisedInQuarter", "bigint"), ("EscalatedInQuarter", "bigint"), ("EnrolledEnd", "bigint"), ("EnrolChangePct", "double"),
                         ("AttendanceAvg", "double"), ("PulseAvg", "double"), ("Franchised", "bigint"), ("HasTaska", "bigint"),
                         ("SlippedThisQuarter", "bigint"), ("SlippedNext", "bigint")],
}
