"""flow_test.py - this project test of 'SRV Raise actions from a visit' (A-test in the Design Package): one Submitted visit written by Web API.

Centre SR-JH09 (Sarang Riang Pasir Gudang), coach T07, visit date today. Findings sent: what did not work 'Admin workload, Facility issue',
environment 'Poor', fire drill 'No'. Expected actions = those findings with no action at the centre that is not Fixed before the test,
each with due = visit date + rule days, assigned to the coach, linked to the visit. Polls 6 minutes. The test rows are named V-TEST-* and
are listed in flow_test_out.json; delete them yourself when you have looked at them.
    python flow_test.py
"""
import datetime
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dv  # noqa: E402
import json  # noqa: E402
import schema as SC  # noqa: E402

NAV = json.load(open(os.path.join(HERE, SC.NAV_FILE)))["nav"]["srv_visit"]

out = {"steps": dv.LOG}
CENTRE, COACH = "SR-JH09", "T07"
FIND = ["Admin workload", "Facility issue", "Environment: Poor", "Compliance: Fire drill log up to date"]
try:
    today = datetime.date.today().isoformat()
    c = dv.first("srv_centres", "srv_code eq '%s'" % CENTRE, "srv_centreid,srv_name")
    rules = {r["srv_name"]: r for r in dv.get_all("srv_actionrules", "srv_name,srv_duedays,srv_ownerrole")}
    before = dv.get_all("srv_actions", "srv_finding,srv_status", "_srv_centre_value eq %s and srv_status ne 'Fixed'" % c["srv_centreid"])
    open_f = {a["srv_finding"] for a in before}
    expect = [f for f in FIND if f not in open_f]
    out["centre"], out["open_before"], out["expected_new"] = c["srv_name"], sorted(open_f), expect
    ref = "V-TEST-" + datetime.datetime.now().strftime("%m%d%H%M%S")
    body = {"srv_name": ref, "srv_visitdate": today, "srv_checkin": today + "T01:00:00Z", "srv_checkout": today + "T02:10:00Z",
            "srv_objective": "Issue resolution", "srv_relationship": "Neutral", "srv_readiness": 2, "srv_readinessreason": "Facility problem",
            "srv_capability": 3, "srv_environment": "Poor", "srv_compregistration": "Yes", "srv_compfiredrill": "No", "srv_compfirstaid": "Yes",
            "srv_passes": 2, "srv_activities": "Lesson observation, Issue resolution", "srv_whatworked": "Teacher coaching",
            "srv_whatdidnt": "Admin workload, Facility issue", "srv_helprank1": "System fix", "srv_helprank2": "Better materials",
            "srv_visitscore": 36.25, "srv_status": "Submitted", "srv_notes": "Flow test (this project). Synthetic.",
            NAV["srv_centre"]["nav"] + "@odata.bind": "/srv_centres(srv_code='%s')" % CENTRE, NAV["srv_coach"]["nav"] + "@odata.bind": "/srv_teammembers(srv_code='%s')" % COACH}
    st, b, h = dv.req("POST", "srv_visits", body)
    dv.ok(st, b, "create test visit")
    vid = dv.entity_id_from(h)
    out["visit"] = {"ref": ref, "id": vid}
    got, t0 = [], time.time()
    while time.time() - t0 < 360:
        time.sleep(20)
        got = dv.get_all("srv_actions", "srv_name,srv_finding,srv_dueon,srv_raisedon,srv_status,_srv_assignedto_value,_srv_rule_value,srv_ownerrole",
                         "_srv_visit_value eq %s" % vid)
        if len(got) >= len(expect):
            break
    out["seconds_waited"] = round(time.time() - t0)
    coach = dv.first("srv_teammembers", "srv_code eq '%s'" % COACH, "srv_teammemberid")["srv_teammemberid"]
    checks = []
    for a in got:
        r = rules.get(a["srv_finding"], {})
        due = (datetime.date.fromisoformat(today) + datetime.timedelta(days=int(r.get("srv_duedays", -999)))).isoformat()
        checks.append({"finding": a["srv_finding"], "due": a["srv_dueon"], "due_ok": (a["srv_dueon"] or "")[:10] == due,
                       "assigned_ok": a.get("_srv_assignedto_value") == coach, "rule_ok": bool(a.get("_srv_rule_value")),
                       "owner_ok": a.get("srv_ownerrole") == r.get("srv_ownerrole"), "status": a["srv_status"], "name": a["srv_name"]})
    out["actions"] = checks
    out["missing"] = sorted(set(expect) - {a["finding"] for a in checks})
    out["unexpected"] = sorted({a["finding"] for a in checks} - set(expect))
    ok = (not out["missing"] and not out["unexpected"] and all(x["due_ok"] and x["assigned_ok"] and x["rule_ok"] and x["owner_ok"] for x in checks))
    out["verdict"] = "FLOW_TEST_OK" if ok else "FLOW_TEST_FAIL"
except Exception as e:  # noqa: BLE001
    out["verdict"] = "FLOW_TEST_FAILED"
    out["error"] = str(e)[:1500]
dv.dump(os.path.join(HERE, "flow_test_out.json"), out)
print("VERDICT", out["verdict"])
sys.exit(0 if out["verdict"].endswith("_OK") else 3)
