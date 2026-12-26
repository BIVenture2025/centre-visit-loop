# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "__LH__",
# META       "default_lakehouse_name": "LH_SarangRiang",
# META       "default_lakehouse_workspace_id": "__WS__",
# META       "known_lakehouses": [
# META         {
# META           "id": "__LH__"
# META         }
# META       ]
# META     }
# META   }
# META }

# MARKDOWN ********************

# NB_Sarang_Gold (P44): Dataverse bronze -> gold, centre risk model, visit priority, write-back.
#
# Thin driver. The logic is in Files/engine (gold_build.py, risk.py, scoring.py), checked against Files/engine/MANIFEST.json.
# 1 Copy in: CJ_Sarang_In brings the Dataverse tables into dv_srv_* (overwrite).
# 2 Gold: gold_build.build() writes every gold table; each is read back and counted.
# 3 Risk: logistic regression against a naive baseline on the held-out quarter; logged to MLflow and registered; the registered model's
#   scores must equal the in-memory ones. The model drives the priority only when it beats the baseline (risk.py fit_eval).
# 4 Priority: 50 x risk + 30 x visit lateness + 20 x overdue actions (each capped at 1), ranked within each coach.
# 5 Write back: gold_centrescore_feed (Dataverse column names) -> CJ_Sarang_Out -> srv_centrescore.
# The verdict JSON goes to Files/runs/gold_latest.json; any failed check raises.

# PARAMETERS CELL ********************

asof = ""          # yyyy-mm-dd; empty = today in Malaysia time
copy_in = "1"
copy_out = "1"
register = "1"

# CELL ********************

import datetime as dt, hashlib, json, os, sys, time, traceback, csv
from sempy.fabric import FabricRestClient

WS, LH = "__WS__", "__LH__"
FILES = "/lakehouse/default/Files"
ENG = FILES + "/engine"
man = json.load(open(ENG + "/MANIFEST.json"))
bad = {f: h for f, h in man["sha1"].items() if hashlib.sha1(open(os.path.join(ENG, f), "rb").read()).hexdigest() != h}
assert not bad, "engine files differ from MANIFEST.json: %s" % bad
sys.path.insert(0, ENG)
for m in ("scoring", "gold_build", "risk"):
    sys.modules.pop(m, None)
import scoring as S, gold_build as GB, risk as RK  # noqa: E401
c = FabricRestClient()
t0 = time.time()
A = dt.date.fromisoformat(asof) if asof else (dt.datetime.utcnow() + dt.timedelta(hours=8)).date()
res = {"asof": A.isoformat(), "started_utc": dt.datetime.utcnow().isoformat() + "Z", "steps": [], "checks": {}}


def rel(u):
    return u.split("api.fabric.microsoft.com/", 1)[-1]


def item_id(name, typ):
    v = [i["id"] for i in c.get("v1/workspaces/%s/items?type=%s" % (WS, typ)).json().get("value", []) if i["displayName"] == name]
    assert v, "no %s %s" % (typ, name)
    return v[0]


def copy_job(name, limit=1800):
    t = time.time()
    r = c.post("v1/workspaces/%s/items/%s/jobs/instances?jobType=Execute" % (WS, item_id(name, "CopyJob")))
    assert r.status_code in (200, 202), "%s submit HTTP %s %s" % (name, r.status_code, r.text[:300])
    loc = r.headers.get("Location")
    while time.time() - t < limit:
        time.sleep(15)
        b = c.get(rel(loc)).json()
        if b.get("status") in ("Completed", "Failed", "Cancelled", "Deduped"):
            res["steps"].append({"copy_job": name, "status": b["status"], "seconds": round(time.time() - t)})
            assert b["status"] == "Completed", "%s ended %s: %s" % (name, b["status"], str(b.get("failureReason"))[:300])
            return
    raise RuntimeError("%s timed out after %d s" % (name, limit))


def finish(verdict, err=None):
    res.update(verdict=verdict, seconds=round(time.time() - t0), ended_utc=dt.datetime.utcnow().isoformat() + "Z")
    if err:
        res["error"] = err
    os.makedirs(FILES + "/runs", exist_ok=True)
    json.dump(res, open(FILES + "/runs/gold_latest.json", "w"), indent=1, default=str)
    json.dump(res, open(FILES + "/runs/gold_%s.json" % dt.datetime.utcnow().strftime("%Y%m%d_%H%M%S"), "w"), indent=1, default=str)


CAST = {"string": lambda v: None if v is None else str(v), "bigint": lambda v: None if v is None else int(v),
        "double": lambda v: None if v is None else float(v), "date": lambda v: v, "timestamp": lambda v: v}


def write(name, rows, spec):
    ddl = ", ".join("%s %s" % (col, typ) for col, typ in spec)
    data = [tuple(CAST[typ](r.get(col)) for col, typ in spec) for r in rows]
    spark.createDataFrame(data, ddl).write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable(name)
    n = spark.read.table(name).count()
    res["checks"][name] = {"rows": len(rows), "read_back": n}
    assert n == len(rows), "%s wrote %d rows, read back %d" % (name, len(rows), n)

# CELL ********************

try:
    if copy_in == "1":
        copy_job("CJ_Sarang_In")
    TABLES = ["srv_teammember", "srv_actionrule", "srv_centre", "srv_visitplan", "srv_visit", "srv_action"]
    bronze = {t: [r.asDict() for r in spark.read.table("dv_" + t).collect()] for t in TABLES}
    res["bronze"] = {t: len(v) for t, v in bronze.items()}
    outcomes = list(csv.DictReader(open(FILES + "/outcomes/outcomes.csv", encoding="utf-8")))
    res["outcome_rows"] = len(outcomes)
    T, SPEC = GB.build(bronze, outcomes, A)
    res["meta"] = T["_meta"][0]
    assert T["_meta"][0]["score_mismatches"] == 0, "visit scores in Dataverse differ from scoring.py on %d visits" % T["_meta"][0]["score_mismatches"]
    for name, spec in SPEC.items():
        write(name, T[name], spec)

    # ---- risk model
    fit = RK.fit_eval(T["fact_centre_quarter"])
    met = fit["metrics"]
    res["model"] = met
    if register == "1":
        try:
            import mlflow
            mlflow.set_experiment("EXP_Sarang_CentreRisk")
            with mlflow.start_run(run_name="centre_risk_%s" % A.isoformat()) as run:
                mlflow.log_params({"features": ",".join(RK.FEATURES), "model": "logistic regression, balanced, C=0.5", "test_quarter": met["test_quarter"],
                                   "score_quarter": met["score_quarter"], "asof": A.isoformat()})
                mlflow.log_metrics({k: float(v) for k, v in met.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and v is not None})
                mlflow.log_metric("use_model", 1.0 if met["use_model"] else 0.0)
                mlflow.sklearn.log_model(fit["model"], "model", registered_model_name="MDL_Sarang_CentreRisk")
                res["mlflow_run"] = run.info.run_id
            cl = mlflow.tracking.MlflowClient()
            ver = max(int(v.version) for v in cl.search_model_versions("name='MDL_Sarang_CentreRisk'"))
            loaded = mlflow.sklearn.load_model("models:/MDL_Sarang_CentreRisk/%d" % ver)
            rows_now = [r for r in T["fact_centre_quarter"] if r["Quarter"] == met["score_quarter"]]
            p = loaded.predict_proba(RK._x(rows_now))[:, 1]
            diff = max(abs(float(a) - fit["scores"][r["CentreCode"]]) for a, r in zip(p, rows_now))
            res["registry"] = {"model": "MDL_Sarang_CentreRisk", "version": ver, "max_score_diff": diff}
            assert diff < 1e-9, "registered model scores differ by %s" % diff
        except AssertionError:
            raise
        except Exception as e:  # noqa: BLE001
            res["registry"] = {"error": str(e)[:600]}

    # ---- priority, centre score, evaluation
    use = met["use_model"]
    cur = T["centre_current"]
    score_rows, feed = [], []
    for r in cur:
        model_r = fit["scores"].get(r["CentreCode"])
        rule_r = RK.rule_risk(r["HealthIndex"])
        risk = model_r if use else rule_r
        pr, reason = RK.priority(risk, r["DaysSinceVisit"], r["FrequencyDays"], r["OverdueActions"])
        score_rows.append(dict(r, RiskModel=model_r, RiskRule=rule_r, RiskScore=risk, RiskBand=RK.band(risk), RiskSource="Model" if use else "Rule",
                               Priority=pr, Reason=reason))
    by_coach = {}
    for r in score_rows:
        by_coach.setdefault(r["CoachCode"], []).append(r)
    for rows in by_coach.values():
        for i, r in enumerate(sorted(rows, key=lambda x: (-x["Priority"], x["CentreCode"]))):
            r["PriorityRank"] = i + 1
    write("gold_centre_score", score_rows, [("CentreCode", "string"), ("CentreId", "string"), ("CoachCode", "string"), ("HealthIndex", "double"),
                                            ("Tier", "string"), ("LastVisit", "date"), ("DaysSinceVisit", "bigint"), ("FrequencyDays", "bigint"),
                                            ("NextVisitDue", "date"), ("OverdueActions", "bigint"), ("OpenActions", "bigint"), ("RiskModel", "double"),
                                            ("RiskRule", "double"), ("RiskScore", "double"), ("RiskBand", "string"), ("RiskSource", "string"),
                                            ("Priority", "double"), ("PriorityRank", "bigint"), ("Reason", "string"), ("AsOf", "date")])
    ev = [{"Metric": "AUC (held-out quarter)", "Model": met["auc_model"], "Baseline": met["auc_baseline"]},
          {"Metric": "Precision in top 10", "Model": met["precision_top10_model"], "Baseline": met["precision_top10_baseline"]},
          {"Metric": "Recall in top 10", "Model": met["recall_top10_model"], "Baseline": met["recall_top10_baseline"]},
          {"Metric": "Slip rate (held-out quarter)", "Model": met["base_rate_test"], "Baseline": met["base_rate_test"]}]
    for e in ev:
        e.update(TestQuarter=met["test_quarter"], ScoreQuarter=met["score_quarter"], UsedForPriority="Model" if use else "Rule", MinAuc=RK.MIN_AUC)
    write("gold_model_eval", ev, [("Metric", "string"), ("Model", "double"), ("Baseline", "double"), ("TestQuarter", "string"),
                                  ("ScoreQuarter", "string"), ("UsedForPriority", "string"), ("MinAuc", "double")])
    test_rows = [{"CentreCode": r["CentreCode"], "Quarter": r["Quarter"], "ModelScore": fit["test_scores"][r["CentreCode"]],
                  "SlippedThisQuarter": r["SlippedThisQuarter"], "SlippedNext": r["SlippedNext"]}
                 for r in T["fact_centre_quarter"] if r["Quarter"] == met["test_quarter"]]
    write("gold_risk_test", test_rows, [("CentreCode", "string"), ("Quarter", "string"), ("ModelScore", "double"), ("SlippedThisQuarter", "bigint"),
                                        ("SlippedNext", "bigint")])
    write("gold_measures", [{"AsOf": A, "ModelUsed": "Model" if use else "Rule"}], [("AsOf", "date"), ("ModelUsed", "string")])
    now = dt.datetime.combine(A, dt.time(0, 0))
    for r in score_rows:
        feed.append({"srv_centrescoreid": GB.centre_score_id(r["CentreCode"]), "srv_name": r["CentreCode"],
                     "srv_healthindex": None if r["HealthIndex"] is None else round(r["HealthIndex"], 1), "srv_tier": r["Tier"],
                     "srv_riskscore": round(r["RiskScore"], 4), "srv_riskband": r["RiskBand"], "srv_priority": r["Priority"],
                     "srv_priorityrank": r["PriorityRank"], "srv_dayssincevisit": r["DaysSinceVisit"], "srv_overdueactions": r["OverdueActions"],
                     "srv_nextvisitdue": dt.datetime.combine(r["NextVisitDue"], dt.time(0, 0)), "srv_scoredon": now,
                     "srv_reason": "%s (risk from the %s)" % (r["Reason"], "model" if use else "rule"), "srv_centre": r["CentreId"]})
    write("gold_centrescore_feed", feed, [("srv_centrescoreid", "string"), ("srv_name", "string"), ("srv_healthindex", "double"), ("srv_tier", "string"),
                                          ("srv_riskscore", "double"), ("srv_riskband", "string"), ("srv_priority", "double"),
                                          ("srv_priorityrank", "bigint"), ("srv_dayssincevisit", "bigint"), ("srv_overdueactions", "bigint"),
                                          ("srv_nextvisitdue", "timestamp"), ("srv_scoredon", "timestamp"), ("srv_reason", "string"),
                                          ("srv_centre", "string")])
    if copy_out == "1":
        copy_job("CJ_Sarang_Out")
    finish("GOLD_OK")
except Exception as e:  # noqa: BLE001
    finish("GOLD_FAILED", traceback.format_exc()[-2000:])
    raise
