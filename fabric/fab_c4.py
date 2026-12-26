"""fab_c4.py - report build: generate, check, deploy the model, refresh, facts, deploy the report.

    python fab_c4.py build check model facts report
build   model/build_bi.py with kit/P40_EditorialPaper_Theme.json and kit/pbir_kit.py, out model, the workspace and lakehouse ids
check   CRLF on every .tmdl, json.load on every report JSON, every _measures reference exists, filter names unique, page folders present,
        the official CLI `powerbi-report-author validate` on the report when it is installed
model   P44_CentreVisits SemanticModel (TMDL) to SarangRiang-Dev, then a full refresh (Direct Lake framing)
facts   answer_check.py query -> executeQueries -> answer_check.py facts against data/facts.json
report  P44_CentreVisits Report to SarangRiang-Dev from a scratch copy bound byConnection to the deployed model 
Writes fab_c4_out.json; stops at the first step that is not ok.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fab  # noqa: E402

NAME = "P44_CentreVisits"
B = os.path.dirname(HERE)
MODEL_DIR = os.path.join(B, "model")
REP, SM = os.path.join(MODEL_DIR, NAME + ".Report"), os.path.join(MODEL_DIR, NAME + ".SemanticModel")
KIT = os.path.join(fab.REPO, "kit")
FACTS = os.path.join(fab.REPO, "data", "facts.json")
CHK = os.path.join(B, "_checks")
OUT = os.path.join(HERE, "fab_c4_out.json")
PBIR = "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json"
out = json.load(open(OUT)) if os.path.exists(OUT) and "--keep" in sys.argv else {}


def run(args, t=900):
    p = subprocess.run(args, capture_output=True, text=True, timeout=t)
    return p.returncode, (p.stdout + "\n" + p.stderr)


def step_build():
    rc, tail = run([sys.executable, os.path.join(MODEL_DIR, "build_bi.py"), os.path.join(KIT, "P40_EditorialPaper_Theme.json"),
                    KIT, MODEL_DIR, fab.IDS["workspace"], fab.IDS["lakehouse"]])
    return {"exit": rc, "tail": tail[-2500:], "ok": rc == 0 and os.path.isdir(REP) and os.path.isdir(SM)}


def step_check():
    r = {}
    tm = glob.glob(os.path.join(SM, "**", "*.tmdl"), recursive=True)
    r["tmdl"] = {"read": len(tm), "not_crlf": [os.path.relpath(p, MODEL_DIR) for p in tm if re.search(rb"(?<!\r)\n", open(p, "rb").read())]}
    js = [p for p in glob.glob(os.path.join(MODEL_DIR, "**", "*"), recursive=True) if p.endswith((".json", ".pbir", ".pbism", ".pbip"))]
    bad, refs, fnames = [], set(), []
    for p in js:
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            bad.append([os.path.relpath(p, MODEL_DIR), str(e)[:200]])
            continue
        if os.sep + "visuals" + os.sep in p:
            t = json.dumps(d)
            refs.update(re.findall(r'"Entity": "_measures"\}\}, "Property": "([^"]+)"', t))
            fnames += [f["name"] for f in d.get("filterConfig", {}).get("filters", [])]
    r["json"] = {"read": len(js), "bad": bad}
    mf = os.path.join(SM, "definition", "tables", "_measures.tmdl")
    have = set(re.findall(r"^\tmeasure '?(.+?)'? =", open(mf, encoding="utf-8").read(), re.M)) if os.path.exists(mf) else set()
    r["measure_refs"] = {"read": len(refs), "measures_in_model": len(have), "missing": sorted(refs - have)}
    r["filter_names"] = {"read": len(fnames), "duplicates": sorted({n for n in fnames if fnames.count(n) > 1})}
    pages = json.load(open(os.path.join(REP, "definition", "pages", "pages.json")))["pageOrder"]
    r["pages"] = {"read": len(pages), "missing_folder": [p for p in pages if not os.path.isdir(os.path.join(REP, "definition", "pages", p))]}
    cli = shutil.which("powerbi-report-author") or shutil.which("powerbi-report-author.cmd")
    if cli:
        rc2, t2 = run([cli, "validate", REP])
        os.makedirs(CHK, exist_ok=True)
        open(os.path.join(CHK, "cli_validate.txt"), "w", encoding="utf-8").write(t2)
        r["cli_validate"] = {"exit": rc2, "chars": len(t2), "file": "_checks/cli_validate.txt", "tail": t2[-1500:]}
    else:
        r["cli_validate"] = {"exit": None, "tail": "powerbi-report-author not on PATH"}
    r["ok"] = (not r["tmdl"]["not_crlf"] and not bad and not r["measure_refs"]["missing"] and not r["filter_names"]["duplicates"]
               and not r["pages"]["missing_folder"] and r["cli_validate"]["exit"] in (0, None))
    return r


def step_model():
    iid, how, st, b, n = fab.upsert(NAME, "SemanticModel", SM, "TMDL", "Direct Lake model on LH_SarangRiang gold (synthetic data, fictional company).")
    r = {"item": iid, "how": how, "definition_status": st, "parts": n}
    if not iid or st not in (200, 201):
        r["error"] = b
        r["ok"] = False
        return r
    fab.IDS["model"] = iid
    fab.save_ids()
    r.update(fab.refresh_model(iid))
    return r


def step_facts():
    rc, q = run([sys.executable, os.path.join(KIT, "answer_check.py"), "query", FACTS], 120)
    i = q.find("EVALUATE")
    dx = q[i:].split("\n\n")[0].strip() if i >= 0 else ""
    if not dx:
        return {"error": "no ROW query from answer_check", "printed": q[:1500], "ok": False}
    iid = fab.item(NAME, "SemanticModel")
    st, b = fab.dax(iid, dx)
    os.makedirs(CHK, exist_ok=True)
    res = os.path.join(CHK, "facts_result.json")
    json.dump(b, open(res, "w", encoding="utf-8"), indent=1)
    rc2, t2 = run([sys.executable, os.path.join(KIT, "answer_check.py"), "facts", FACTS, res], 120)
    return {"execute_status": st, "dax_chars": len(dx), "answer_check_exit": rc2, "answer_check": t2[-4000:], "ok": st == 200 and rc2 == 0}


def step_report():
    mid = fab.item(NAME, "SemanticModel")
    tmp = tempfile.mkdtemp(prefix="p44rep_")
    rep = os.path.join(tmp, NAME + ".Report")
    shutil.copytree(REP, rep, ignore=shutil.ignore_patterns(".pbi", "*.pyc"))
    r = {"model": mid, "attempts": []}
    for conn in ("semanticmodelid=%s" % mid,
                 "Data Source=powerbi://api.powerbi.com/v1.0/myorg/SarangRiang-Dev;initial catalog=%s;access mode=readonly;"
                 "integrated security=ClaimsToken;semanticmodelid=%s" % (NAME, mid)):
        json.dump({"$schema": PBIR, "version": "4.0", "datasetReference": {"byConnection": {"connectionString": conn}}},
                  open(os.path.join(rep, "definition.pbir"), "w"), indent=2)
        iid, how, st, body, n = fab.upsert(NAME, "Report", rep, desc="Centre Visit Loop report (9 pages) on the Direct Lake model.")
        r["attempts"].append({"connection": conn[:60], "how": how, "status": st, "parts": n, "body": body if isinstance(body, str) else json.dumps(body)[:800]})
        if st in (200, 201) and iid:
            fab.IDS["report"] = iid
            fab.save_ids()
            r.update(report_id=iid, how=how, url="https://app.powerbi.com/groups/%s/reports/%s" % (fab.IDS["workspace"], iid))
            break
    shutil.rmtree(tmp, ignore_errors=True)
    r["ok"] = bool(r.get("report_id"))
    return r


STEPS = {"build": step_build, "check": step_check, "model": step_model, "facts": step_facts, "report": step_report}
for s in [a for a in sys.argv[1:] if not a.startswith("--")]:
    t0 = time.time()
    try:
        out[s] = STEPS[s]()
    except Exception as e:  # noqa: BLE001
        out[s] = {"ok": False, "error": repr(e)[:1500]}
    out[s]["seconds"] = round(time.time() - t0)
    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1, default=str)
    if not out[s].get("ok"):
        break
ok = all(out[s].get("ok") for s in sys.argv[1:] if not s.startswith("--") and s in out) and all(s in out for s in sys.argv[1:] if not s.startswith("--"))
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("ok", "seconds", "exit", "error")} for k, v in out.items()}, indent=1))
print("VERDICT", "FAB_C4_OK" if ok else "FAB_C4_FAIL")
sys.exit(0 if ok else 3)
