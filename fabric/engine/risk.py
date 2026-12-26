"""risk.py - centre risk model: will the centre slip next quarter (drop a tier, or lose 5% or more of its enrolment)?

fit_eval(term_rows) -> result
  Train on terms whose next quarter is complete except the last one; test on the last labelled quarter (held out);
  score the current quarter. Logistic regression (standardised features, balanced classes) against a naive baseline:
  "a centre that slipped this quarter slips next quarter". The model is used for the visit priority only when it beats
  the baseline on the held-out quarter (higher AUC and at least the baseline's precision among the top 10).
priority(...) -> the visit priority formula of the brief.
"""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = ["HealthIndexEnd", "HealthIndexChange", "VisitsInQuarter", "PlansMissedInQuarter", "OpenActionsEnd", "OverdueActionsEnd",
            "ActionsRaisedInQuarter", "EscalatedInQuarter", "EnrolChangePct", "AttendanceAvg", "PulseAvg", "Franchised", "HasTaska", "SlippedThisQuarter"]
TOP_K = 10
MIN_AUC = 0.60          # below this a model ranks centres little better than chance (brief rev 1): the rule is used


def _x(rows):
    out = []
    for r in rows:
        out.append([float(r[f]) if r.get(f) is not None else (60.0 if f == "HealthIndexEnd" else 0.0) for f in FEATURES])
    return np.array(out)


def _top_k(scores, y, k=TOP_K):
    idx = np.argsort(-np.asarray(scores), kind="stable")[:k]
    hits = int(np.sum(np.asarray(y)[idx]))
    return hits / k, hits / max(1, int(np.sum(y)))


def fit_eval(term_rows, seed=44):
    labelled = sorted({r["Quarter"] for r in term_rows if r["SlippedNext"] is not None})
    test_quarter = labelled[-1]
    train = [r for r in term_rows if r["SlippedNext"] is not None and r["Quarter"] != test_quarter]
    test = [r for r in term_rows if r["Quarter"] == test_quarter]
    current_quarter = max(r["Quarter"] for r in term_rows)
    score_rows = [r for r in term_rows if r["Quarter"] == current_quarter]
    ytr, yte = np.array([r["SlippedNext"] for r in train]), np.array([r["SlippedNext"] for r in test])
    model = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", C=0.5, max_iter=2000, random_state=seed))
    model.fit(_x(train), ytr)
    p_test = model.predict_proba(_x(test))[:, 1]
    base_test = np.array([r["SlippedThisQuarter"] for r in test], dtype=float)
    m_prec, m_rec = _top_k(p_test, yte)
    b_prec, b_rec = _top_k(base_test + 1e-6 * np.array([-(r["HealthIndexEnd"] or 60) for r in test]), yte)   # baseline ties broken by low index
    auc_m = float(roc_auc_score(yte, p_test)) if 0 < yte.sum() < len(yte) else None
    auc_b = float(roc_auc_score(yte, base_test)) if 0 < yte.sum() < len(yte) else None
    use_model = auc_m is not None and auc_b is not None and auc_m >= MIN_AUC and auc_m > auc_b and m_prec >= b_prec
    p_now = model.predict_proba(_x(score_rows))[:, 1]
    coefs = dict(zip(FEATURES, [round(float(c), 4) for c in model.named_steps["logisticregression"].coef_[0]]))
    metrics = {"train_quarters": sorted({r["Quarter"] for r in train}), "test_quarter": test_quarter, "score_quarter": current_quarter,
               "n_train": len(train), "n_test": len(test), "base_rate_train": round(float(ytr.mean()), 4), "base_rate_test": round(float(yte.mean()), 4),
               "auc_model": auc_m, "auc_baseline": auc_b, "precision_top10_model": m_prec, "precision_top10_baseline": b_prec,
               "recall_top10_model": round(m_rec, 4), "recall_top10_baseline": round(b_rec, 4), "use_model": bool(use_model), "coefficients": coefs}
    return {"model": model, "metrics": metrics, "scores": {r["CentreCode"]: float(p) for r, p in zip(score_rows, p_now)},
            "test_scores": {r["CentreCode"]: float(p) for r, p in zip(test, p_test)}}


def rule_risk(hi):
    """Used when the model does not beat the baseline: lower health index, higher risk."""
    return 0.5 if hi is None else max(0.0, min(1.0, (70.0 - hi) / 30.0))


def band(r):
    return "High" if r >= 0.6 else ("Medium" if r >= 0.35 else "Low")


def priority(risk, days_since, freq_days, overdue):
    parts = {"High risk of slipping": 50.0 * risk,
             "Visit overdue": 30.0 * (min(1.0, (days_since if days_since is not None else freq_days) / float(freq_days))),
             "Overdue actions": 20.0 * min(1.0, overdue / 3.0)}
    return round(sum(parts.values()), 1), max(parts, key=parts.get)
