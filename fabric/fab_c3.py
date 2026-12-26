"""fab_c3.py - Fabric build by REST (uses your own `az login`).

    python fab_c3.py upload copyjobs notebook run pipeline [schedule]
upload    Files/engine (gold_build, risk, scoring + MANIFEST.json, sha1 read back) and Files/outcomes/outcomes.csv
copyjobs  CJ_Sarang_In (Dataverse -> dv_srv_*) and CJ_Sarang_Out (gold_centrescore_feed -> srv_centrescore), created or updated
notebook  NB_Sarang_Gold from items/NB_Sarang_Gold.Notebook with the workspace and lakehouse ids filled in
run       run the notebook with asof=2026-12-11 (the data anchor), read Files/runs/gold_latest.json, count srv_centrescore in Dataverse
pipeline  PL_Sarang_Nightly: one notebook activity (copy in, gold, copy out happen inside the notebook; InvokeCopyJob needs a portal connection)
schedule  nightly 01:17 Malaysia time (Cron, Singapore Standard Time), enabled
Writes fab_c3_out.json.
"""
import base64
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "items"))
sys.path.insert(0, os.path.join(HERE, "..", "dataverse"))
import fab  # noqa: E402
import copyjobs  # noqa: E402

WS, LH = fab.IDS["workspace"], fab.IDS["lakehouse"]
ENG = os.path.join(HERE, "engine")
OUTC = os.path.join(HERE, "..", "data", "out", "outcomes.csv")
ASOF = "2026-12-11"
out = {}


def b64(obj):
    return base64.b64encode(json.dumps(obj, indent=1).encode()).decode()


def step_upload():
    files = ["gold_build.py", "risk.py", "scoring.py"]
    man = {"sha1": {f: hashlib.sha1(open(os.path.join(ENG, f), "rb").read()).hexdigest() for f in files}}
    r = [fab.put_file(os.path.join(ENG, f), "Files/engine/" + f) for f in files]
    r.append(fab.put_file(json.dumps(man, indent=1).encode(), "Files/engine/MANIFEST.json"))
    r.append(fab.put_file(OUTC, "Files/outcomes/outcomes.csv"))
    return {"files": r, "ok": all(x["ok"] for x in r)}


def step_copyjobs():
    res = {}
    for name, content, desc in (("CJ_Sarang_In", copyjobs.cj_in(WS, LH), "Dataverse SarangRiangVisits tables -> dv_srv_* (overwrite)"),
                                ("CJ_Sarang_Out", copyjobs.cj_out(WS, LH), "gold_centrescore_feed -> Dataverse srv_centrescore (upsert on GUID)")):
        parts = [{"path": "copyjob-content.json", "payload": b64(content), "payloadType": "InlineBase64"}]
        iid, how, st, b, n = fab.upsert(name, "CopyJob", parts=parts, desc=desc)
        res[name] = {"id": iid, "how": how, "http": st, "error": None if st in (200, 201) else str(b)[:800]}
    res["ok"] = all(v["id"] and v["http"] in (200, 201) for v in res.values() if isinstance(v, dict))
    return res


def step_notebook():
    folder = os.path.join(HERE, "items", "NB_Sarang_Gold.Notebook")
    src = open(os.path.join(folder, "notebook-content.py"), encoding="utf-8").read().replace("__WS__", WS).replace("__LH__", LH)
    parts = [{"path": "notebook-content.py", "payload": base64.b64encode(src.encode()).decode(), "payloadType": "InlineBase64"}]
    iid, how, st, b, n = fab.upsert("NB_Sarang_Gold", "Notebook", parts=parts, fmt="fabricGitSource",
                                    desc="gold: copy in, gold tables, centre risk model (MLflow), visit priority, write-back. Thin driver over Files/engine.")
    fab.IDS["notebook"] = iid
    fab.save_ids()
    return {"id": iid, "how": how, "http": st, "error": None if st in (200, 201) else str(b)[:800], "ok": bool(iid) and st in (200, 201)}


def step_run(gold_only=False):
    iid = fab.IDS.get("notebook") or fab.item("NB_Sarang_Gold", "Notebook")
    params = {"asof": {"value": ASOF, "type": "string"}}
    if gold_only:   # rebuild gold from the bronze already in the lakehouse: no copy in, no write-back, no new model version
        params.update({k: {"value": "0", "type": "string"} for k in ("copy_in", "copy_out", "register")})
    run = fab.run_job(iid, "RunNotebook", 3600, params=params)
    s, raw = fab.get_file("Files/runs/gold_latest.json")
    nb = json.loads(raw.decode("utf-8-sig")) if s == 200 else {"http": s}
    import dv
    rows = dv.get_all("srv_centrescores", "srv_name,srv_priority,srv_riskband,_srv_centre_value", None, 500)
    linked = sum(1 for r in rows if r.get("_srv_centre_value"))
    return {"run": run, "notebook": {k: nb.get(k) for k in ("verdict", "asof", "seconds", "bronze", "meta", "checks", "registry", "error", "steps")},
            "model": nb.get("model"), "dataverse_centrescores": len(rows), "linked_to_centre": linked,
            "ok": run.get("status") == "Completed" and nb.get("verdict") == "GOLD_OK" and len(rows) == 64 and linked == 64}


def step_pipeline():
    iid = fab.IDS.get("notebook") or fab.item("NB_Sarang_Gold", "Notebook")
    pl = {"properties": {"activities": [{"name": "Gold_and_writeback", "type": "TridentNotebook", "dependsOn": [],
                                         "policy": {"timeout": "0.02:00:00", "retry": 1, "retryIntervalInSeconds": 120, "secureOutput": False, "secureInput": False},
                                         "typeProperties": {"notebookId": iid, "workspaceId": WS}}]}}
    parts = [{"path": "pipeline-content.json", "payload": b64(pl), "payloadType": "InlineBase64"}]
    pid, how, st, b, n = fab.upsert("PL_Sarang_Nightly", "DataPipeline", parts=parts, desc="nightly: NB_Sarang_Gold (copy in, gold, risk, write-back)")
    fab.IDS["pipeline"] = pid
    fab.save_ids()
    return {"id": pid, "how": how, "http": st, "error": None if st in (200, 201) else str(b)[:800], "ok": bool(pid) and st in (200, 201)}


def step_schedule():
    pid = fab.IDS.get("pipeline") or fab.item("PL_Sarang_Nightly", "DataPipeline")
    base = fab.FAB + "workspaces/%s/items/%s/jobs/Pipeline/schedules" % (WS, pid)
    st, b, _ = fab.call("GET", base)
    have = b.get("value", []) if isinstance(b, dict) else []
    body = {"enabled": True, "configuration": {"startDateTime": "2026-12-13T00:00:00", "endDateTime": "2027-12-31T23:59:00",
                                               "localTimeZoneId": "Singapore Standard Time", "type": "Daily", "times": ["01:17"]}}
    if have:
        st, b, _ = fab.call("PATCH", base + "/" + have[0]["id"], body)
    else:
        st, b, _ = fab.call("POST", base, body)
    st2, b2, _ = fab.call("GET", base)
    return {"http": st, "body": b if st >= 300 else None, "schedules": b2.get("value") if isinstance(b2, dict) else b2,
            "ok": st in (200, 201) and bool(b2.get("value") if isinstance(b2, dict) else False)}


STEPS = {"upload": step_upload, "copyjobs": step_copyjobs, "notebook": step_notebook, "run": step_run, "rerun_gold": lambda: step_run(True), "pipeline": step_pipeline, "schedule": step_schedule}
for s_ in sys.argv[1:]:
    t0 = time.time()
    try:
        out[s_] = STEPS[s_]()
    except Exception as e:  # noqa: BLE001
        out[s_] = {"ok": False, "error": str(e)[:1500]}
    out[s_]["seconds"] = round(time.time() - t0)
    json.dump(out, open(os.path.join(HERE, "fab_c3_out.json"), "w"), indent=1, default=str)
    if not out[s_].get("ok"):
        break
ok = len(out) == len(sys.argv[1:]) and all(v.get("ok") for v in out.values())
print(json.dumps(out, indent=1, default=str)[:9000])
print("VERDICT", "FAB_C3_OK" if ok else "FAB_C3_FAIL")
sys.exit(0 if ok else 3)
