"""seed.py - load the generated CSVs into Dataverse by upsert on alternate keys ($batch of 100, 4 workers), then read back.

    python seed.py <csv_dir> [table ...]
Upsert means a re-run changes nothing that is already right. Lookups bind by the target's alternate key. The read-back
compares row counts and control sums (visit score, passes, verify count) with the CSVs and writes seed_out.json.
"""
import csv
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dv  # noqa: E402

NAV = json.load(open(os.path.join(HERE, "schema_nav.json"), encoding="utf-8"))
SETS = NAV["sets"]
KEYCOL = {"srv_teammember": "srv_code", "srv_actionrule": "srv_code", "srv_centre": "srv_code", "srv_visitplan": "srv_name",
          "srv_visit": "srv_name", "srv_action": "srv_name"}
ORDER = ["srv_teammember", "srv_actionrule", "srv_centre", "srv_visitplan", "srv_visit", "srv_action"]


def nav(table, attr):
    return NAV["nav"][table][attr]["nav"]


def bind(table, attr, target, key):
    if not key:
        return {}
    k = urllib.parse.quote(str(key).replace("'", "''"), safe="")
    return {nav(table, attr) + "@odata.bind": "/%s(%s='%s')" % (SETS[target], KEYCOL[target], k)}


def n(x, f=float):
    return None if x in ("", None) else f(x)


def s(x):
    return None if x in ("", None) else x


def rows(d):
    rd = lambda name: list(csv.DictReader(open(os.path.join(d, name), encoding="utf-8")))  # noqa: E731
    R = {}
    R["srv_teammember"] = [(r["code"], {"srv_name": r["name"], "srv_code": r["code"], "srv_role": r["role"], "srv_region": r["region"],
                                        "srv_email": r["email"]}) for r in rd("team.csv")]
    R["srv_actionrule"] = [(r["rule_code"], {"srv_name": r["finding"], "srv_code": r["rule_code"], "srv_category": r["category"],
                                             "srv_duedays": int(r["due_days"]), "srv_ownerrole": r["owner_role"]}) for r in rd("action_rules.csv")]
    R["srv_centre"] = [(r["code"], dict({"srv_name": r["name"], "srv_code": r["code"], "srv_region": r["region"], "srv_state": r["state"],
                                         "srv_area": r["area"], "srv_ownership": r["ownership"], "srv_hastaska": r["has_taska"],
                                         "srv_capacitytadika": int(r["capacity_tadika"]), "srv_capacitytaska": int(r["capacity_taska"]),
                                         "srv_openedon": r["opened"], "srv_principal": r["principal"], "srv_principalemail": r["principal_email"],
                                         "srv_latitude": float(r["lat"]), "srv_longitude": float(r["lon"])},
                                        **bind("srv_centre", "srv_coach", "srv_teammember", r["coach_code"]))) for r in rd("centres.csv")]
    R["srv_visitplan"] = [(r["plan_key"], dict({"srv_name": r["plan_key"], "srv_plannedfor": r["planned_for"], "srv_objective": r["objective"],
                                                "srv_source": r["source"], "srv_tieratplan": r["tier_at_plan"], "srv_status": r["status"],
                                                "srv_visitref": s(r["visit_ref"]), "srv_approval": r["approval"]},
                                               **bind("srv_visitplan", "srv_centre", "srv_centre", r["centre_code"]),
                                               **bind("srv_visitplan", "srv_coach", "srv_teammember", r["coach_code"]))) for r in rd("plans.csv")]
    R["srv_visit"] = [(r["visit_ref"], dict({"srv_name": r["visit_ref"], "srv_visitdate": r["visit_date"], "srv_checkin": r["checkin"] + "Z",
                                             "srv_checkout": r["checkout"] + "Z", "srv_latitude": float(r["lat"]), "srv_longitude": float(r["lon"]),
                                             "srv_objective": r["objective"], "srv_objective2": s(r["objective2"]), "srv_relationship": r["relationship"], "srv_readiness": int(r["readiness"]),
                                             "srv_readinessreason": s(r["readiness_reason"]), "srv_capability": int(r["capability"]),
                                             "srv_environment": r["environment"], "srv_compregistration": r["comp_registration"],
                                             "srv_compfiredrill": r["comp_firedrill"], "srv_compfirstaid": r["comp_firstaid"], "srv_passes": int(r["passes"]),
                                             "srv_activities": r["activities"], "srv_whatworked": s(r["what_worked"]), "srv_whatdidnt": s(r["what_didnt"]),
                                             "srv_helprank1": r["help_rank1"], "srv_helprank2": r["help_rank2"], "srv_visitscore": float(r["visit_score"]),
                                             "srv_status": r["status"]},
                                            **bind("srv_visit", "srv_centre", "srv_centre", r["centre_code"]),
                                            **bind("srv_visit", "srv_coach", "srv_teammember", r["coach_code"]),
                                            **bind("srv_visit", "srv_plan", "srv_visitplan", r["plan_key"]))) for r in rd("visits.csv")]
    R["srv_action"] = [(r["action_ref"], dict({"srv_name": r["action_ref"], "srv_finding": r["finding"], "srv_category": r["category"],
                                               "srv_ownerrole": r["owner_role"], "srv_raisedon": r["raised_on"], "srv_dueon": r["due_on"],
                                               "srv_status": r["status"], "srv_doneon": s(r["done_on"]), "srv_closedon": s(r["closed_on"]),
                                               "srv_verifycount": int(r["verify_count"]), "srv_lastverify": s(r["last_verify"]),
                                               "srv_escalated": r["escalated"], "srv_escalatedon": s(r["escalated_on"]),
                                               "srv_escalatedto": s(r["escalated_to"])},
                                              **bind("srv_action", "srv_centre", "srv_centre", r["centre_code"]),
                                              **bind("srv_action", "srv_visit", "srv_visit", r["visit_ref"]),
                                              **bind("srv_action", "srv_coach", "srv_teammember", r["coach_code"]),
                                              **bind("srv_action", "srv_rule", "srv_actionrule", r["rule_code"]),
                                              **bind("srv_action", "srv_verifiedvisit", "srv_visit", r["verified_visit_ref"]),
                                              **bind("srv_action", "srv_assignedto", "srv_teammember", r["assigned_code"]))) for r in rd("actions.csv")]
    return R


def send_batch(table, items):
    bid = "batch_" + uuid.uuid4().hex
    parts = []
    for key, body in items:
        k = urllib.parse.quote(str(key).replace("'", "''"), safe="")
        parts.append("--%s\r\nContent-Type: application/http\r\nContent-Transfer-Encoding: binary\r\n\r\n"
                     "PATCH /api/data/v9.2/%s(%s='%s') HTTP/1.1\r\nContent-Type: application/json\r\n\r\n%s\r\n"
                     % (bid, SETS[table], KEYCOL[table], k, json.dumps(body)))
    payload = ("".join(parts) + "--%s--\r\n" % bid).encode("utf-8")
    txt = ""
    for attempt in range(4):
        r = urllib.request.Request(dv.API + "$batch", data=payload, method="POST")
        r.add_header("Authorization", "Bearer " + dv.token())
        r.add_header("Content-Type", "multipart/mixed; boundary=" + bid)
        r.add_header("OData-Version", "4.0")
        r.add_header("OData-MaxVersion", "4.0")
        r.add_header("Prefer", "odata.continue-on-error")
        try:
            with urllib.request.urlopen(r, timeout=300) as resp:
                txt = resp.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                time.sleep(int(e.headers.get("Retry-After", "10")))
                continue
            return 0, ["batch HTTP %s: %s" % (e.code, e.read().decode("utf-8", "replace")[:400])]
        except Exception as e:  # noqa: BLE001  upsert is idempotent, so a retry after a transport error is safe
            if attempt < 3:
                time.sleep(5)
                continue
            return 0, ["batch transport: %s" % e]
    okc = txt.count("HTTP/1.1 204") + txt.count("HTTP/1.1 201") + txt.count("HTTP/1.1 200")
    errs = []
    if okc < len(items):
        for seg in txt.split("HTTP/1.1 ")[1:]:
            if seg[:3] not in ("204", "201", "200"):
                i = seg.find('"message":')
                errs.append(seg[:3] + " " + (seg[i:i + 300] if i >= 0 else seg[:200]))
    return okc, errs


def count(table, sumcols=()):
    """Row count and column sums, read back page by page."""
    url = SETS[table] + "?$select=%s" % ",".join(["srv_name"] + list(sumcols))
    nrows, sums = 0, {c: 0.0 for c in sumcols}
    while url:
        st, b, _ = dv.req("GET", url, headers={"Prefer": "odata.maxpagesize=5000"})
        b = dv.ok(st, b, "count " + table)
        for r in b["value"]:
            nrows += 1
            for c in sumcols:
                sums[c] += float(r.get(c) or 0)
        url = b.get("@odata.nextLink")
    return nrows, {c: round(v, 2) for c, v in sums.items()}


def main():
    d = sys.argv[1]
    only = set(sys.argv[2:]) or set(ORDER)
    R = rows(d)
    stats, t_all = {}, time.time()
    for t in [x for x in ORDER if x in only]:
        items = R[t]
        t0 = time.time()
        chunks = [items[i:i + 100] for i in range(0, len(items), 100)]
        okc, errs = 0, []
        with ThreadPoolExecutor(max_workers=4 if len(chunks) > 1 else 1) as ex:
            for o, e in ex.map(lambda ch: send_batch(t, ch), chunks):
                okc += o
                errs += e
        stats[t] = {"sent": len(items), "ok": okc, "errors": len(errs), "first_errors": errs[:5], "seconds": round(time.time() - t0, 1)}
        dv.log("%-16s sent %5d ok %5d errors %3d in %5.1fs" % (t, len(items), okc, len(errs), time.time() - t0))
    expect = {"srv_visit": ("srv_visitscore", "srv_passes"), "srv_action": ("srv_verifycount",)}
    readback, bad = {}, []
    for t in [x for x in ORDER if x in only]:
        nrow, sums = count(t, expect.get(t, ()))
        want_sums = {c: round(sum(float(b.get(c) or 0) for _, b in R[t]), 2) for c in expect.get(t, ())}
        readback[t] = {"rows": nrow, "expected_rows": len(R[t]), "sums": sums, "expected_sums": want_sums}
        if nrow != len(R[t]) or sums != want_sums:
            bad.append(t)
    verdict = "SEED_OK" if not bad and all(v["errors"] == 0 for v in stats.values()) else "SEED_MISMATCH"
    dv.dump(os.path.join(HERE, "seed_out.json"), {"stats": stats, "readback": readback, "mismatch": bad, "seconds": round(time.time() - t_all),
                                                  "verdict": verdict})
    print(json.dumps(readback, indent=1))
    print("[scan] %d table(s) read back, %d row(s)" % (len(readback), sum(v["rows"] for v in readback.values())))
    print("VERDICT", verdict)
    sys.exit(0 if verdict == "SEED_OK" else 3)


if __name__ == "__main__":
    main()
