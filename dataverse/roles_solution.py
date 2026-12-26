"""roles_solution.py - this project: three security roles and the canvas app in solution SarangRiangVisits (Web API, idempotent).

Roles (root business unit, Global depth on the tables; scoping by region lives in the report's RLS and by coach in the app):
  SRV Coach                     Read all tables; Create and Write Visits; Write Actions and Visit Plans; Append/AppendTo for the lookups
  SRV Regional Lead             Read all; Create, Write, Append, AppendTo on Actions and Visit Plans (reassign, Done on, Approval)
  SRV Head of Programme Quality Read all
Then AddSolutionComponent for each role (type 20) and the canvas app 'Sarang Visits' (type 300).
    python roles_solution.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dv  # noqa: E402
import schema as SC  # noqa: E402

SOL = SC.SOLUTION
TABLES = [t["name"].lower() for t in SC.T]
GLOBAL = "Global"
ROLES = {
    "SRV Coach": {"Read": TABLES, "Create": ["srv_visit"], "Write": ["srv_visit", "srv_action", "srv_visitplan"],
                  "Append": ["srv_visit", "srv_action", "srv_visitplan"], "AppendTo": TABLES},
    "SRV Regional Lead": {"Read": TABLES, "Create": ["srv_action", "srv_visitplan"], "Write": ["srv_action", "srv_visitplan"],
                          "Append": ["srv_action", "srv_visitplan"], "AppendTo": TABLES},
    "SRV Head of Programme Quality": {"Read": TABLES},
}
out = {"steps": dv.LOG}
try:
    bu = dv.first("businessunits", "_parentbusinessunitid_value eq null", "businessunitid")["businessunitid"]
    privs = {}
    for t in TABLES:
        for p in dv.get_all("privileges", "privilegeid,name", "endswith(name,'%s')" % t):
            privs[p["name"].lower()] = p["privilegeid"]
    out["privileges_found"] = len(privs)
    out["roles"] = {}
    for rname, spec in ROLES.items():
        row = dv.first("roles", "name eq '%s' and _businessunitid_value eq %s" % (rname, bu), "roleid")
        if row:
            rid, how = row["roleid"], "have"
        else:
            st, b, h = dv.req("POST", "roles", {"name": rname, "businessunitid@odata.bind": "/businessunits(%s)" % bu,
                                                "description": "Sarang Riang (fictional company, synthetic data)."}, solution=SOL)
            dv.ok(st, b, "create role " + rname)
            rid, how = dv.entity_id_from(h), "made"
        plist, missing = [], []
        for verb, tabs in spec.items():
            for t in tabs:
                nm = ("prv%s%s" % (verb, t)).lower()
                if nm in privs:
                    plist.append({"PrivilegeId": privs[nm], "Depth": GLOBAL, "BusinessUnitId": bu, "PrivilegeName": nm})
                else:
                    missing.append(nm)
        st, b, _ = dv.req("POST", "roles(%s)/Microsoft.Dynamics.CRM.AddPrivilegesRole" % rid, {"Privileges": plist})
        dv.ok(st, b, "privileges " + rname)
        st, b, _ = dv.req("POST", "AddSolutionComponent", {"ComponentId": rid, "ComponentType": 20, "SolutionUniqueName": SOL,
                                                            "AddRequiredComponents": False})
        out["roles"][rname] = {"id": rid, "how": how, "privileges": len(plist), "missing": missing, "in_solution": st in (200, 204)}
    app = dv.first("canvasapps", "displayname eq 'Sarang Visits'", "canvasappid,name,displayname")
    if app:
        st, b, _ = dv.req("POST", "AddSolutionComponent", {"ComponentId": app["canvasappid"], "ComponentType": 300, "SolutionUniqueName": SOL,
                                                            "AddRequiredComponents": False})
        out["canvas_app"] = {"id": app["canvasappid"], "name": app["name"], "in_solution": st in (200, 204), "status": st,
                             "body": b if st not in (200, 204) else None}
    else:
        out["canvas_app"] = {"error": "canvasapps row 'Sarang Visits' not found"}
    comps = dv.get_all("solutioncomponents", "componenttype", "_solutionid_value eq %s" %
                       dv.first("solutions", "uniquename eq '%s'" % SOL, "solutionid")["solutionid"])
    kinds = {}
    for c in comps:
        kinds[c["componenttype"]] = kinds.get(c["componenttype"], 0) + 1
    out["solution_component_types"] = kinds
    ok = all(r["in_solution"] and not r["missing"] for r in out["roles"].values()) and out["canvas_app"].get("in_solution")
    out["verdict"] = "ROLES_SOLUTION_OK" if ok else "ROLES_SOLUTION_PARTIAL"
except Exception as e:  # noqa: BLE001
    out["verdict"] = "ROLES_SOLUTION_FAILED"
    out["error"] = str(e)[:1500]
dv.dump(os.path.join(HERE, "roles_solution_out.json"), out)
print("VERDICT", out["verdict"])
sys.exit(0 if out["verdict"].endswith("_OK") else 3)
