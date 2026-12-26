"""setup.py - create (or find) workspace SarangRiang-Dev on the trial capacity and lakehouse LH_SarangRiang; write ids.json.

    python setup.py
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fab  # noqa: E402

CAPACITY = "<your-capacity-id>"      # a trial or F capacity in your tenant
WS_NAME, LH_NAME = "SarangRiang-Dev", "LH_SarangRiang"
out = {}
st, b, _ = fab.call("GET", fab.FAB + "workspaces")
ws = next((w["id"] for w in b.get("value", []) if w["displayName"] == WS_NAME), None)
if not ws:
    st, b, _ = fab.call("POST", fab.FAB + "workspaces", {"displayName": WS_NAME, "capacityId": CAPACITY,
                        "description": "Centre Visit Loop (Sarang Riang Early Years, fictional; synthetic data). Combined Solution: Copy job "
                                       "from Dataverse, gold notebook, centre risk model, write-back, Direct Lake model and report."})
    out["workspace_create"] = st
    ws = b.get("id") if isinstance(b, dict) else None
fab.IDS["workspace"] = ws
out["workspace"] = ws
if ws:
    lh = fab.item(LH_NAME, "Lakehouse", ws)
    if not lh:
        st, b = fab.lro(*fab.call("POST", fab.FAB + "workspaces/%s/lakehouses" % ws, {"displayName": LH_NAME,
                                  "description": "bronze (Dataverse copy, outcome files), silver and gold."}))
        out["lakehouse_create"] = st
        time.sleep(5)
        lh = (b.get("id") if isinstance(b, dict) else None) or fab.item(LH_NAME, "Lakehouse", ws)
    fab.IDS["lakehouse"] = lh
    out["lakehouse"] = lh
    st, b, _ = fab.call("GET", fab.FAB + "workspaces/%s/lakehouses/%s" % (ws, lh))
    props = b.get("properties", {}) if isinstance(b, dict) else {}
    fab.IDS["sql_endpoint"] = (props.get("sqlEndpointProperties") or {}).get("id")
    fab.IDS["sql_conn"] = (props.get("sqlEndpointProperties") or {}).get("connectionString")
    st, b, _ = fab.call("GET", fab.FAB + "workspaces/%s/items" % ws)
    out["items_listed"] = [(i["displayName"], i["type"]) for i in b.get("value", [])] if isinstance(b, dict) else b
    fab.save_ids()
ok = bool(fab.IDS.get("workspace") and fab.IDS.get("lakehouse")) and any(t == "Lakehouse" for _, t in out.get("items_listed", []))
out["ids"] = fab.IDS
json.dump(out, open(os.path.join(HERE, "setup_out.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
print("VERDICT", "SETUP_OK" if ok else "SETUP_FAIL")
sys.exit(0 if ok else 3)
