#!/usr/bin/env python3
"""build_bi.py - Direct Lake semantic model (TMDL) and PBIR report, generated together.

Shapes: Direct Lake on OneLake partitions, _measures hosted on a one-row gold table,
dateTime + UnderlyingDateTimeDataType = Date, compatibility 1702, roles; pbir_kit primitives at
visual 2.11.0 / page 2.1.0. Repeated logic is a Local. function, a title that
carries a number, a date or a filter is a text measure, a title with fixed text is typed in the visual.
Theme: kit/P40_EditorialPaper_Theme.json. Measures follow the Design Package section 6 contracts.

    python build_bi.py <theme.json> <pbir_kit dir> <out dir> <workspace id> <lakehouse id>
Writes <out>/P44_CentreVisits.SemanticModel, <out>/P44_CentreVisits.Report and P44_CentreVisits.pbip. CRLF on every .tmdl.
"""
import json
import os
import shutil
import sys
import uuid

theme_path, kit_dir, out_root, WS, LH = sys.argv[1:6]
sys.path.insert(0, kit_dir)
import pbir_kit as K  # noqa: E402
from pbir_kit import (measure, column, by_measure, by_column, pos, textbox, kpi_card, table_ex, chart, slicer, matrix,  # noqa: E402
                      takeaway, mtext, rule, cat_filter, topn_filter, write_json, b, s, num, lng, color, SCHEMA)

NAME = "P44_CentreVisits"
THEME_FILE = os.path.basename(theme_path)
E = "_measures"
NS = uuid.UUID("44444444-4444-4444-8444-444444444444")
lt = lambda *k: str(uuid.uuid5(NS, "|".join(k)))  # noqa: E731
INK, SEC, TER = "#16181D", "#4B5260", "#5F6672"
BLUE, ORANGE, GOLD, GREY, GOLD_TEXT = "#1F6FB5", "#D9480F", "#A87900", "#838993", "#8A6300"
K.configure(INK=INK, SEC=SEC, TER=TER, CARD_BG="#FFFFFF", BORDER="#D9DCE1", PAGE_BG="#F4F5F7", HEAT_MAX=ORANGE,
            D1=BLUE, D2=GOLD, D3=INK, D4=GREY, D5=ORANGE, MILLIONS=set())

# ------------------------------------------------------------------------------------------------------------------------ model
D, I, F, S_ = "dateTime", "int64", "double", "string"
COLS = {   # table -> [(column, type, hidden, format, description)]
    "dim_centre": [("CentreCode", S_, 0, None, "Centre code."), ("CentreName", S_, 0, None, "Centre name."), ("Region", S_, 0, None, "Region; the row-level roles filter on it."),
                   ("State", S_, 0, None, None), ("Area", S_, 0, None, None), ("Ownership", S_, 0, None, "Company-owned or Franchised."),
                   ("HasTaska", S_, 0, None, "Yes when the centre also runs a taska (childcare under 4)."), ("CapacityTadika", I, 0, "#,0", "Licensed tadika places."),
                   ("CapacityTaska", I, 0, "#,0", "Taska places."), ("OpenedOn", D, 0, "yyyy-mm-dd", None), ("CoachCode", S_, 1, None, None),
                   ("CoachName", S_, 0, None, "Programme coach assigned to the centre."), ("Principal", S_, 0, None, "Centre principal (fictional)."),
                   ("Latitude", F, 1, None, None), ("Longitude", F, 1, None, None), ("CentreId", S_, 1, None, "Dataverse row id.")],
    "dim_team": [("TeamCode", S_, 0, None, "Team member code."), ("TeamName", S_, 0, None, "Name (fictional)."), ("Role", S_, 0, None, None), ("Region", S_, 0, None, None)],
    "dim_date": [("Date", D, 0, "yyyy-mm-dd", "Day."), ("Year", I, 0, "0", None), ("MonthStart", D, 0, "mmm yyyy", "First day of the month."),
                 ("Month", S_, 1, None, None), ("MonthKey", I, 1, None, None), ("Quarter", S_, 0, None, "Calendar quarter, for example 2026 Q2 (not a school term)."),
                 ("QuarterKey", I, 1, None, None), ("WeekStart", D, 1, "yyyy-mm-dd", None), ("IsPast", I, 1, None, None)],
    "fact_visit": [("VisitRef", S_, 0, None, "Visit reference."), ("CentreCode", S_, 1, None, None), ("CoachCode", S_, 1, None, None), ("VisitDate", D, 0, "yyyy-mm-dd", None),
                   ("PlanKey", S_, 1, None, None), ("IsPlanned", I, 1, None, None), ("Objective", S_, 0, None, None), ("Objective2", S_, 0, None, "Optional second objective."),
                   ("Relationship", S_, 0, None, "Relationship with the principal."), ("Readiness", I, 0, "0", "Centre readiness, 1 to 5."),
                   ("Capability", I, 0, "0", "Teacher capability, 1 to 5."), ("Environment", S_, 0, None, "Learning environment."), ("Passes", I, 0, "0", "Compliance items passed, 0 to 3."),
                   ("VisitScore", F, 0, "0.0", "Visit score 0 to 100 (scoring.py)."), ("AppScore", F, 1, "0.0", None), ("ScoreMatches", I, 1, None, None), ("Quarter", S_, 1, None, None)],
    "fact_finding": [("VisitRef", S_, 1, None, None), ("CentreCode", S_, 1, None, None), ("VisitDate", D, 1, "yyyy-mm-dd", None),
                     ("Kind", S_, 0, None, "Did not work, Worked, Activity, Would help most, Would help next, Environment, Compliance failed."),
                     ("Item", S_, 0, None, "The survey item.")],
    "fact_plan": [("PlanKey", S_, 0, None, None), ("CentreCode", S_, 1, None, None), ("CoachCode", S_, 1, None, None), ("PlannedFor", D, 0, "yyyy-mm-dd", None),
                  ("Status", S_, 0, None, "Planned, Done, Missed or Cancelled."), ("TierAtPlan", S_, 0, None, None), ("Objective", S_, 0, None, None),
                  ("Approval", S_, 0, None, "Proposed or Approved."), ("IsDue", I, 1, None, None), ("VisitRef", S_, 1, None, None)],
    "fact_action": [("ActionRef", S_, 0, None, None), ("CentreCode", S_, 1, None, None), ("CoachCode", S_, 1, None, None), ("RuleCode", S_, 1, None, None),
                    ("Finding", S_, 0, None, None), ("Category", S_, 0, None, None), ("OwnerRole", S_, 0, None, "Who fixes it."), ("RaisedOn", D, 0, "yyyy-mm-dd", None),
                    ("DueOn", D, 0, "yyyy-mm-dd", None), ("DoneOn", D, 0, "yyyy-mm-dd", "The centre reported it done."), ("ClosedOn", D, 0, "yyyy-mm-dd", "Checked fixed at a visit."),
                    ("Status", S_, 0, None, "Open, Awaiting check or Fixed."), ("Escalated", S_, 0, None, None), ("EscalatedFlag", I, 1, None, None),
                    ("EscalatedOn", D, 0, "yyyy-mm-dd", None), ("VerifyCount", I, 0, "0", "Times checked at a visit."), ("RaisedVisitRef", S_, 1, None, None),
                    ("DaysToClose", I, 1, None, None), ("DaysToDone", I, 1, None, None), ("AssignedTo", S_, 0, None, None), ("EscalatedTo", S_, 0, None, None),
                    ("DaysOpen", I, 0, "0", None), ("IsOpen", I, 1, None, None), ("IsOverdue", I, 1, None, None), ("FixHeld", S_, 0, None, "Held, Not held or Too recent."),
                    ("AgeBand", S_, 0, None, "Age of an open action."), ("AgeBandOrder", I, 1, None, None)],
    "fact_centre_month": [("CentreCode", S_, 1, None, None), ("CoachCode", S_, 1, None, None), ("MonthStart", D, 1, "mmm yyyy", None), ("SnapshotDate", D, 1, "yyyy-mm-dd", None),
                          ("HealthIndex", F, 1, "0.0", None), ("Tier", S_, 0, None, "Tier at the month's snapshot."), ("VisitsInMonth", I, 1, None, None),
                          ("PlansDue", I, 1, None, None), ("PlansDone", I, 1, None, None), ("PlansMissed", I, 1, None, None), ("OpenActionsEnd", I, 1, None, None),
                          ("OverdueActionsEnd", I, 1, None, None), ("Enrolled", I, 1, None, None), ("EnrolledTaska", I, 1, None, None), ("CapacityTadika", I, 1, None, None),
                          ("NewEnrolments", I, 1, None, None), ("Withdrawals", I, 1, None, None), ("AttendanceRate", F, 1, None, None), ("ParentPulse", F, 1, None, None),
                          ("PulseResponses", I, 1, None, None), ("FeeCollectionRate", F, 1, None, None)],
    "fact_centre_quarter": [("CentreCode", S_, 1, None, None), ("Quarter", S_, 0, None, None), ("QuarterEnd", D, 1, "yyyy-mm-dd", None), ("Complete", I, 1, None, None),
                            ("HealthIndexEnd", F, 1, None, None), ("HealthIndexChange", F, 1, None, None), ("TierEnd", S_, 1, None, None), ("TierRank", I, 1, None, None),
                            ("VisitsInQuarter", I, 1, None, None), ("PlansMissedInQuarter", I, 1, None, None), ("CoverageInQuarter", F, 1, None, None),
                            ("OpenActionsEnd", I, 1, None, None), ("OverdueActionsEnd", I, 1, None, None), ("ActionsRaisedInQuarter", I, 1, None, None),
                            ("EscalatedInQuarter", I, 1, None, None), ("EnrolledEnd", I, 1, None, None), ("EnrolChangePct", F, 1, None, None),
                            ("AttendanceAvg", F, 1, None, None), ("PulseAvg", F, 1, None, None), ("Franchised", I, 1, None, None), ("HasTaska", I, 1, None, None),
                            ("SlippedThisQuarter", I, 1, None, None), ("SlippedNext", I, 1, None, None)],
    "gold_centre_score": [("CentreCode", S_, 1, None, None), ("CentreId", S_, 1, None, None), ("CoachCode", S_, 1, None, None), ("HealthIndex", F, 1, None, None),
                          ("Tier", S_, 0, None, "Tier now."), ("LastVisit", D, 0, "yyyy-mm-dd", None), ("DaysSinceVisit", I, 1, None, None), ("FrequencyDays", I, 1, None, None),
                          ("NextVisitDue", D, 0, "yyyy-mm-dd", None), ("OverdueActions", I, 1, None, None), ("OpenActions", I, 1, None, None), ("RiskModel", F, 1, None, None),
                          ("RiskRule", F, 1, None, None), ("RiskScore", F, 1, None, None), ("RiskBand", S_, 0, None, "High, Medium or Low."),
                          ("RiskSource", S_, 0, None, "Model or Rule."), ("Priority", F, 1, None, None), ("PriorityRank", I, 0, "0", "1 = visit first, within the coach."),
                          ("Reason", S_, 0, None, "Largest part of the priority."), ("AsOf", D, 1, "yyyy-mm-dd", None)],
    "gold_model_eval": [("Metric", S_, 0, None, None), ("Model", F, 0, "0.00", None), ("Baseline", F, 0, "0.00", None), ("TestQuarter", S_, 0, None, None),
                        ("ScoreQuarter", S_, 0, None, None), ("UsedForPriority", S_, 0, None, None), ("MinAuc", F, 1, None, None)],
    "gold_risk_test": [("CentreCode", S_, 1, None, None), ("Quarter", S_, 1, None, None), ("ModelScore", F, 1, None, None), ("SlippedThisQuarter", I, 1, None, None),
                       ("SlippedNext", I, 1, None, None)],
}
TDESC = {"dim_centre": "One row per centre (64).", "dim_team": "Coaches, regional leads and the head of programme quality.",
         "dim_date": "Calendar, 2025-01-01 to 2027-03-31, written by the notebook.", "fact_visit": "One row per submitted visit.",
         "fact_finding": "One row per survey item ticked at a visit.", "fact_plan": "One row per planned visit.", "fact_action": "One row per action.",
         "fact_centre_month": "Centre by month snapshot: health index at month end (December at the as-of date), plans, actions and outcomes.",
         "fact_centre_quarter": "Centre by quarter: the risk model's features and labels.", "gold_centre_score": "Current health, risk and visit priority per centre.",
         "gold_model_eval": "Risk model against the baseline on the held-out quarter.", "gold_risk_test": "Held-out quarter scores per centre."}
HIDDEN_TABLES = {"fact_centre_quarter", "gold_risk_test"}
RELS = [("fact_visit", "CentreCode", "dim_centre", "CentreCode"), ("fact_visit", "CoachCode", "dim_team", "TeamCode"), ("fact_visit", "VisitDate", "dim_date", "Date"),
        ("fact_finding", "CentreCode", "dim_centre", "CentreCode"), ("fact_finding", "VisitDate", "dim_date", "Date"),
        ("fact_plan", "CentreCode", "dim_centre", "CentreCode"), ("fact_plan", "CoachCode", "dim_team", "TeamCode"), ("fact_plan", "PlannedFor", "dim_date", "Date"),
        ("fact_action", "CentreCode", "dim_centre", "CentreCode"), ("fact_action", "CoachCode", "dim_team", "TeamCode"), ("fact_action", "RaisedOn", "dim_date", "Date"),
        ("fact_centre_month", "CentreCode", "dim_centre", "CentreCode"), ("fact_centre_month", "CoachCode", "dim_team", "TeamCode"),
        ("fact_centre_month", "MonthStart", "dim_date", "Date"), ("fact_centre_quarter", "CentreCode", "dim_centre", "CentreCode"),
        ("gold_centre_score", "CentreCode", "dim_centre", "CentreCode"), ("gold_risk_test", "CentreCode", "dim_centre", "CentreCode")]
REGIONS = ["Klang Valley", "Penang", "Johor", "Perak"]

FUNCTIONS = [  # (name, parameters, body, description); written to definition/functions.tmdl
    ("Local.AtLatestMonth", "valueExpr : SCALAR EXPR, monthsBack : INT64",
     "VAR LatestMonth = MAX ( fact_centre_month[MonthStart] )\n"
     "VAR Result =\n    CALCULATE (\n        valueExpr,\n        REMOVEFILTERS ( dim_date ),\n        fact_centre_month[MonthStart] = EDATE ( LatestMonth, -monthsBack )\n    )\n"
     "RETURN Result",
     "A centre-month value at the latest month in context. @param valueExpr the value to read. @param monthsBack 0 for the latest month, or how many months earlier."),
    ("Local.CentresInTier", "tierName : STRING",
     "VAR TierCentres =\n    Local.AtLatestMonth (\n        CALCULATE ( COUNTROWS ( fact_centre_month ), fact_centre_month[Tier] = tierName ),\n        0\n    )\n"
     "VAR Result = COALESCE ( TierCentres, 0 )\nRETURN Result",
     "Centres in one tier at the latest month in context; 0 when there are none. @param tierName Champion, Developing or Critical."),
    ("Local.ModelMetric", "scoreColumn : COLUMNREF, metricName : STRING",
     "CALCULATE ( MAX ( scoreColumn ), gold_model_eval[Metric] = metricName )",
     "One result of the risk model test on the held-out quarter. @param scoreColumn the Model or the Baseline column. @param metricName metric as stored in the table."),
]
MEASURES = [  # (name, dax, format, folder, description)
    ("As Of", "MAX ( _measures[AsOf] )", "d mmm yyyy", "Core", "The date the data runs to."),
    ("Centres", "COUNTROWS ( dim_centre )", "#,0", "Core",
     "Number of centres."),
    ("Visits", "COUNTROWS ( fact_visit )", "#,0", "Visits",
     "Visits submitted."),
    ("Unplanned Visits", "CALCULATE ( [Visits], fact_visit[IsPlanned] = 0 )", "#,0", "Visits", "Visits with no plan behind them."),
    ("Avg Visit Score", "AVERAGE ( fact_visit[VisitScore] )", "0.0", "Visits",
     "Average visit score, 0 to 100."),
    ("KP2026 Visit Share", 'DIVIDE ( CALCULATE ( [Visits], fact_visit[Objective] = "Curriculum coaching (KP2026)" ), [Visits] )', "0.0%", "Visits",
     "Share of visits whose main objective is coaching on the KP2026 preschool curriculum."),
    ("Findings", "COUNTROWS ( fact_finding )", "#,0", "Visits", "Survey items ticked."),
    ("Plans Due", "CALCULATE ( COUNTROWS ( fact_plan ), fact_plan[IsDue] = 1 )", "#,0", "Coverage", "Plans on or before the as-of date."),
    ("Plans Done", 'CALCULATE ( [Plans Due], fact_plan[Status] = "Done" )', "#,0", "Coverage",
     "Due plans with a visit made."),
    ("Plans Missed", 'CALCULATE ( [Plans Due], fact_plan[Status] = "Missed" )', "#,0", "Coverage",
     "Due plans with no visit made."),
    ("Coverage %", "DIVIDE ( [Plans Done], [Plans Done] + [Plans Missed] )", "0.0%", "Coverage", "Visits done as planned: done / (done + missed)."),
    ("Health Index", "Local.AtLatestMonth ( AVERAGE ( fact_centre_month[HealthIndex] ), 0 )", "0.0", "Health",
     "Average over rated centres of the last three visit scores, at the latest month in context."),
    ("Health Index 3m Ago", "Local.AtLatestMonth ( AVERAGE ( fact_centre_month[HealthIndex] ), 3 )  -- allowed: the three months are in the name", "0.0", "Health",
     "Health index three months before the latest month in context."),
    ("Health Index Change", "VAR IndexNow = [Health Index]\nVAR IndexThen = [Health Index 3m Ago]\nVAR Result = IF ( NOT ISBLANK ( IndexNow ) && NOT ISBLANK ( IndexThen ), IndexNow - IndexThen )\nRETURN Result", "+0.0;-0.0;0.0", "Health",
     "Change in the health index over three months; blank unless both values exist."),
    ("Champion Centres", 'Local.CentresInTier ( "Champion" )', "#,0", "Health",
     "Centres in the Champion tier (health index 70 and over) at the latest month in context."),
    ("Developing Centres", 'Local.CentresInTier ( "Developing" )', "#,0", "Health",
     "Centres in the Developing tier (health index 50 to 69) at the latest month in context."),
    ("Critical Centres", 'Local.CentresInTier ( "Critical" )', "#,0", "Health",
     "Centres in the Critical tier (health index under 50) at the latest month in context."),
    ("Centres in Tier", "COUNTROWS ( fact_centre_month )", "#,0", "Health", "Centre-months; use with a month and a tier."),
    ("Tier Now", "IF (\n    HASONEVALUE ( dim_centre[CentreCode] ),\n    Local.AtLatestMonth ( SELECTEDVALUE ( fact_centre_month[Tier] ), 0 )\n)", None, "Health",
     "Tier of a single centre at the latest month in context; blank for a group of centres."),
    ("Actions Raised", "COUNTROWS ( fact_action )", "#,0", "Actions",
     "Actions raised from visit findings."),
    ("Open Actions", 'CALCULATE ( [Actions Raised], fact_action[Status] = "Open" )', "#,0", "Actions", "Not yet done by the centre."),
    ("Awaiting Check", 'CALCULATE ( [Actions Raised], fact_action[Status] = "Awaiting check" )', "#,0", "Actions", "Done by the centre, not yet checked at a visit."),
    ("Overdue Actions", "CALCULATE ( [Actions Raised], fact_action[IsOverdue] = 1 )", "#,0", "Actions", "Open and past the due date."),
    ("Escalated Open Actions", "CALCULATE ( [Actions Raised], fact_action[IsOpen] = 1, fact_action[EscalatedFlag] = 1 )", "#,0", "Actions",
     "Open actions passed up because they were not done by 7 days after the due date."),
    ("Actions Fixed", 'CALCULATE ( [Actions Raised], fact_action[Status] = "Fixed" )', "#,0", "Actions",
     "Actions checked fixed at a visit."),
    ("Avg Days to Close", "AVERAGE ( fact_action[DaysToClose] )", "0.0", "Actions", "Raised to checked fixed at a visit."),
    ("Avg Days to Done", "AVERAGE ( fact_action[DaysToDone] )", "0.0", "Actions", "Raised to reported done by the centre."),
    ("Fix Held %", 'DIVIDE ( CALCULATE ( [Actions Raised], fact_action[FixHeld] = "Held" ), CALCULATE ( [Actions Raised], fact_action[FixHeld] IN { "Held", "Not held" } ) )',
     "0.0%", "Actions", "Fixed 90+ days ago and not raised again at the centre within 90 days."),
    ("Escalation Share", "DIVIDE ( CALCULATE ( [Actions Raised], fact_action[EscalatedFlag] = 1 ), [Actions Raised] )", "0.0%", "Actions",
     "Escalated: not done by 7 days after the due date."),
    ("Enrolled", "VAR LatestMonth = CALCULATE ( MAX ( fact_centre_month[MonthStart] ), NOT ISBLANK ( fact_centre_month[Enrolled] ) )\nVAR Result =\n    CALCULATE (\n        SUM ( fact_centre_month[Enrolled] ),\n        REMOVEFILTERS ( dim_date ),\n        fact_centre_month[MonthStart] = LatestMonth\n    )\nRETURN Result", "#,0", "Outcomes",
     "Tadika children enrolled at the latest month with data in context."),
    ("Enrolled Taska", "VAR LatestMonth = CALCULATE ( MAX ( fact_centre_month[MonthStart] ), NOT ISBLANK ( fact_centre_month[EnrolledTaska] ) )\nVAR Result =\n    CALCULATE (\n        SUM ( fact_centre_month[EnrolledTaska] ),\n        REMOVEFILTERS ( dim_date ),\n        fact_centre_month[MonthStart] = LatestMonth\n    )\nRETURN Result", "#,0", "Outcomes",
     "Taska children (under 4) enrolled at the latest month with data in context."),
    ("Attendance", "AVERAGE ( fact_centre_month[AttendanceRate] )", "0.0%", "Outcomes",
     "Average attendance rate across centres and months."),
    ("Parent Pulse", "AVERAGE ( fact_centre_month[ParentPulse] )", "0.00", "Outcomes", "Parent survey, 1 to 5."),
    ("Visits per Centre in Quarter", "AVERAGE ( fact_centre_quarter[VisitsInQuarter] )", "0.0", "Outcomes",
     "Average visits per centre in a calendar quarter."),
    ("Enrolment Change in Quarter", "AVERAGE ( fact_centre_quarter[EnrolChangePct] )", "+0.0%;-0.0%;0.0%", "Outcomes",
     "Average change in tadika enrolment per centre over a calendar quarter."),
    ("Slip Rate Next Quarter", "AVERAGE ( fact_centre_quarter[SlippedNext] )", "0.0%", "Risk", "Share of centres that slipped the following quarter."),
    ("Centres Scored", "COUNTROWS ( gold_centre_score )", "#,0", "Risk", "Centres with a current score."),
    ("Visit Priority", "MAX ( gold_centre_score[Priority] )", "0.0", "Risk", "50 x risk + 30 x visit lateness + 20 x overdue actions."),
    ("Priority Rank", "MIN ( gold_centre_score[PriorityRank] )", "0", "Risk",
     "Place in the coach's visit order; 1 is visit first."),
    ("Risk Score", "AVERAGE ( gold_centre_score[RiskScore] )", "0.00", "Risk",
     "Average risk score used for the visit priority, 0 to 1."),
    ("High Risk Centres", 'COALESCE ( CALCULATE ( COUNTROWS ( gold_centre_score ), gold_centre_score[RiskBand] = "High" ), 0 )', "#,0", "Risk",
     "Centres in the High risk band."),
    ("Model AUC", 'Local.ModelMetric ( gold_model_eval[Model], "AUC (held-out quarter)" )', "0.00", "Risk",
     "Risk model's AUC on the held-out quarter: 0.5 is chance, 1 is perfect ranking."),
    ("Baseline AUC", 'Local.ModelMetric ( gold_model_eval[Baseline], "AUC (held-out quarter)" )', "0.00", "Risk",
     "AUC of the baseline (a centre that slipped this quarter slips next) on the held-out quarter."),
    ("Model Top 10 Precision", 'Local.ModelMetric ( gold_model_eval[Model], "Precision in top 10" )', "0%", "Risk",
     "Share of the model's ten riskiest centres that did slip in the held-out quarter."),
    ("Baseline Top 10 Precision", 'Local.ModelMetric ( gold_model_eval[Baseline], "Precision in top 10" )', "0%", "Risk",
     "Share of the baseline's ten riskiest centres that did slip in the held-out quarter."),
    ("Priority Source", "MAX ( _measures[ModelUsed] )", None, "Risk", "Model or Rule: what drives the visit priority."),
    ("Next Visit Due", "MIN ( gold_centre_score[NextVisitDue] )", "d mmm yyyy", "Risk",
     "Earliest date the next visit is due."),
]
TEXT = {}


def fn_block():
    """definition/functions.tmdl in the shape the modeling MCP writes."""
    out_f = []
    for n_, params, body, desc in FUNCTIONS:
        out_f += ["/// " + desc, "function '%s' =" % n_, "\t\t( %s ) =>" % params] + ["\t\t\t" + ln for ln in body.split("\n")] + ["\tlineageTag: %s" % lt("f", n_), ""]
    return "\n".join(out_f) + "\n"


def q(t):
    return '"' + t.replace('"', '""') + '"'


def tm(name, dax):
    TEXT[name] = dax
    return name


def pct(mname, fmt="0.0%"):
    return 'FORMAT ( [%s], "%s" )' % (mname, fmt)


def n0(mname):
    return 'FORMAT ( [%s], "#,0" )' % mname


ASOF = 'FORMAT ( [As Of], "d mmm yyyy" )'
SCOPE = 'IF ( ISFILTERED ( dim_centre[Region] ), CONCATENATEX ( VALUES ( dim_centre[Region] ), dim_centre[Region], ", " ), "All regions" )'
tm("Page Subtitle", SCOPE + ' & " | data to " & ' + ASOF)


# ------------------------------------------------------------------------------------------------------------------------ report
def m(name, display=None):
    return measure(E, name, display)


def P(x, y, w, h, z=0, tab=0):
    return pos(x, y, w, h, z, tab)


Z = iter(range(10, 100000))


def nz():
    n = next(Z)
    return n, n


def bind(v, page, title, subtitle=None):
    vco = v["visual"].setdefault("visualContainerObjects", {})
    for key, txt, tag in (("title", title, "VT"), ("subTitle", subtitle, "VS")):
        if txt is None:
            vco.pop(key, None)
            continue
        text = mtext(E, tm(f"{tag} {page} {v['name']}", txt[1:])) if txt.startswith("=") else s(txt)   # "=" marks DAX; fixed text is typed
        size, colr, bold = (11, INK, True) if key == "title" else (9, SEC, False)
        vco[key] = [{"properties": {"show": b(True), "text": text, "fontSize": num(size), "bold": b(bold),
                                    "fontColor": color(colr), "titleWrap": b(True)}}]
    return v


def card(name, x, y, w, h, measures, alt):
    return kpi_card(name, P(x, y, w, h, *nz()), [(E, mm) for mm in measures], alt, accent=BLUE)


def ch(name, vtype, x, y, w, h, cat, ys, page, title, subtitle, alt, **kw):
    return bind(chart(name, vtype, P(x, y, w, h, *nz()), cat, ys, "t", "s", alt, **kw), page, title, subtitle)


def tbl(name, x, y, w, h, cols, page, title, subtitle, alt, sort=None, filters=None):
    return bind(table_ex(name, P(x, y, w, h, *nz()), cols, "t", "s", alt, sort=sort, filters=filters), page, title, subtitle)


def mx(name, x, y, w, h, rows, values, page, title, subtitle, alt, sort=None, filters=None):
    v = matrix(name, P(x, y, w, h, *nz()), rows, values, "t", "s", alt, sort=sort, filters=filters)
    v["visual"]["visualType"] = "pivotTable"
    for obj in ("columnHeaders", "rowHeaders"):
        v["visual"]["objects"][obj][0]["properties"].pop("outline", None)
    for g in v["visual"]["objects"].get("general", []):         # pivotTable 'general' has no textSize (official CLI, this project)
        g.get("properties", {}).pop("textSize", None)
    for obj in ("columnHeaders", "rowHeaders", "values", "total"):  # same text size as the tables (the capture check showed larger matrix text)
        v["visual"]["objects"].setdefault(obj, [{"properties": {}}])[0].setdefault("properties", {})["fontSize"] = num(10)
    return bind(v, page, title, subtitle)


def int_filter(fname, entity, prop, value):
    f = cat_filter(fname, entity, prop, [])
    f["filter"]["Where"][0]["Condition"]["In"]["Values"] = [[{"Literal": {"Value": "%dL" % value}}]]
    return f


def region_slicer():
    v = slicer("slicer_region", P(1060, 10, 196, 58, 900, 900), "dim_centre", "Region", "Regions shown on the page. Empty means every region.")
    v["visual"]["objects"]["header"] = [{"properties": {"show": b(True), "text": s("Region"), "textSize": num(9), "fontColor": color(SEC)}}]
    v["visual"]["syncGroup"] = {"groupName": "SyncRegion", "fieldChanges": True, "filterChanges": True}
    return v


def header(page, title_dax, slicers=True):
    """Page headline (its own measure) and the one shared subtitle: regions shown and the data date."""
    t, st = tm(f"PT {page}", title_dax) if title_dax else None, "Page Subtitle"
    v = [takeaway("page_title", P(24, 8, 1020, 34, 1, 1), E, t, size=15, colr=INK, bold=True, alt="Page headline, computed from the data."),
         takeaway("page_subtitle", P(24, 40, 1020, 28, 2, 2), E, st, size=10, colr=SEC, alt="Page subtitle, computed from the data."),
         rule("divider_top", P(24, 74, 1232, 2, 3, 999)), nav_bar()]
    if slicers:
        v.append(region_slicer())
    return v


PAGES = [("P1", "Overview"), ("P2", "Coverage"), ("P3", "Centre health"), ("P4", "Actions"), ("P5", "Coaches"), ("P6", "What would help"),
         ("P7", "Outcomes"), ("P8", "Risk and next visits"), ("P9", "Guide")]


def nav_bar():
    v = K.nav("pill_nav", P(24, 80, 1232, 30, *nz()))
    return v


def footer():
    return [takeaway("disclaimer", P(24, 688, 1232, 28, 1010, 998), E, "Text Disclaimer", size=8, colr=TER,
                     alt="Disclaimer: fictional company and people, synthetic data.")]


tm("Text Disclaimer", '"Synthetic data: Sarang Riang Early Years, its centres, coaches and principals are fictional. No child or parent records; children appear only as centre counts. Data to " & ' + ASOF + ' & "."')
Y0 = 118      # body starts under the pill navigation


def p1():
    pg = "P1"
    v = header(pg, '"Visits done as planned: " & ' + pct("Coverage %") + ' & ". " & ' + n0("Critical Centres") + ' & " centres are Critical, " & ' + n0("Overdue Actions") + ' & " actions are overdue"')
    v.append(card("kpi_p1", 24, Y0, 1232, 92, ["Centres", "Health Index", "Coverage %", "Open Actions", "Overdue Actions", "Critical Centres"],
                  "Centres, average health index, share of planned visits done, open actions, overdue actions and Critical centres."))
    v.append(ch("hi_trend", "lineChart", 24, Y0 + 104, 600, 250, column("dim_date", "MonthStart", "Month"), [m("Health Index")], pg,
                "Health index by month", "Average of the last three visit scores, rated centres", "Line chart of the average health index by month.",
                labels=False, value_axis=True, sort=by_column("dim_date", "MonthStart")))
    v.append(ch("tier_mix", "columnChart", 636, Y0 + 104, 620, 250, column("dim_date", "MonthStart", "Month"), [m("Centres in Tier", "Centres")], pg,
                "Centres by tier, each month", "Tier from the health index at the month end", "Stacked column chart of centres by tier per month.",
                series=column("fact_centre_month", "Tier"), legend=True, labels=False, sort=by_column("dim_date", "MonthStart")))
    v.append(tbl("watch", 24, Y0 + 366, 1232, 196, [column("dim_centre", "CentreName", "Centre"), column("dim_centre", "Region"),
                                                    column("dim_centre", "CoachName", "Coach"), m("Health Index"), m("Tier Now", "Tier"),
                                                    m("Overdue Actions"), m("Visit Priority")], pg,
                 "Centres to visit first", "Top 8 by visit priority", "Table of the eight centres with the highest visit priority.",
                 sort=by_measure(E, "Visit Priority"), filters=[topn_filter("fTopPriority", "dim_centre", "CentreName", E, "Visit Priority", 8)]))
    return v + footer()


def p2():
    pg = "P2"
    v = header(pg, pct("Coverage %") + ' & " of due visits done (" & ' + n0("Plans Done") + ' & " of " & ' + n0("Plans Due") + ' & "); " & ' + n0("Plans Missed") + ' & " missed"')
    v.append(card("kpi_p2", 24, Y0, 1232, 92, ["Plans Due", "Plans Done", "Plans Missed", "Coverage %", "Unplanned Visits"],
                  "Plans due, done and missed, share done, and visits made with no plan."))
    v.append(ch("done_missed", "columnChart", 24, Y0 + 104, 760, 270, column("dim_date", "MonthStart", "Month"), [m("Plans Done", "Done"), m("Plans Missed", "Missed")], pg,
                "Planned visits done and missed, by month", "Plans due on or before the as-of date", "Stacked column chart of done and missed plans by month.",
                legend=True, labels=False, colors=[BLUE, ORANGE], sort=by_column("dim_date", "MonthStart")))
    v.append(ch("by_coach", "clusteredBarChart", 796, Y0 + 104, 460, 270, column("dim_team", "TeamName", "Coach"), [m("Coverage %")], pg,
                "Visits done as planned, by coach", "Lowest first", "Bar chart of the share of planned visits done for each coach.",
                colors=[BLUE], sort=by_measure(E, "Coverage %", desc=False)))
    v.append(tbl("missed", 24, Y0 + 386, 1232, 176, [column("fact_plan", "PlannedFor", "Planned for"), column("dim_centre", "CentreName", "Centre"),
                                                    column("dim_team", "TeamName", "Coach"), column("fact_plan", "TierAtPlan", "Tier when planned"),
                                                    column("fact_plan", "Objective")], pg,
                 "Missed visits", "Newest first", "Table of missed visits with centre, coach and tier.",
                 sort=by_column("fact_plan", "PlannedFor", desc=True), filters=[cat_filter("fMissed", "fact_plan", "Status", ["Missed"])]))
    return v + footer()


def p3():
    pg = "P3"
    v = header(pg, '"Health index " & FORMAT ( [Health Index], "0.0" ) & ": " & ' + n0("Champion Centres") + ' & " Champion, " & ' + n0("Developing Centres") + ' & " Developing, " & ' + n0("Critical Centres") + ' & " Critical"')
    v.append(ch("hi_region", "lineChart", 24, Y0, 760, 300, column("dim_date", "MonthStart", "Month"), [m("Health Index")], pg,
                "Health index by region, monthly", "Average of the last three visit scores", "Line chart of the health index by region and month.",
                series=column("dim_centre", "Region"), legend=True, labels=False, value_axis=True, sort=by_column("dim_date", "MonthStart")))
    v.append(ch("tier_now", "clusteredBarChart", 796, Y0, 460, 300, column("gold_centre_score", "Tier"), [m("Centres Scored", "Centres")], pg,
                "=" + q("Centres by tier at ") + ' & ' + ASOF, "Champion 70+, Developing 50 to 69, Critical under 50", "Bar chart of centres by tier at the as-of date.",
                colors=[BLUE], sort=by_measure(E, "Centres Scored")))
    v.append(mx("centres", 24, Y0 + 312, 1232, 250, [column("dim_centre", "CentreName", "Centre")],
                [m("Health Index"), m("Health Index 3m Ago", "Three months ago"), m("Health Index Change", "Change"), m("Tier Now", "Tier"), m("Visits")], pg,
                "Centres: index now, three months ago and the change", "Sorted by the change, falling first", "Matrix of each centre's health index, its value three months earlier, the change, tier and visits.",
                sort=by_measure(E, "Health Index Change", desc=False)))
    return v + footer()


def p4():
    pg = "P4"
    v = header(pg, n0("Open Actions") + ' & " open, " & ' + n0("Overdue Actions") + ' & " overdue. Done in " & FORMAT ( [Avg Days to Done], "0" ) & " days on average; checked fixed in " & FORMAT ( [Avg Days to Close], "0" )')
    v.append(card("kpi_p4", 24, Y0, 1232, 92, ["Actions Raised", "Open Actions", "Overdue Actions", "Awaiting Check", "Avg Days to Done", "Avg Days to Close", "Fix Held %"],
                  "Actions raised, open, overdue and awaiting a check; average days to done and to close; share of fixes that held 90 days."))
    v.append(ch("age", "clusteredBarChart", 24, Y0 + 104, 400, 270, column("fact_action", "AgeBand", "Age"), [m("Open Actions", "Open")], pg,
                "Open actions by age", "Days since raised", "Bar chart of open actions by age band.", colors=[ORANGE], sort=by_column("fact_action", "AgeBand")))
    v.append(ch("days_cat", "clusteredBarChart", 436, Y0 + 104, 400, 270, column("fact_action", "Category"), [m("Avg Days to Close", "Days to close")], pg,
                "Days to close, by category", "Raised to checked fixed at a visit", "Bar chart of average days to close by category.", colors=[BLUE],
                sort=by_measure(E, "Avg Days to Close")))
    v.append(ch("held_cat", "clusteredBarChart", 848, Y0 + 104, 408, 270, column("fact_action", "Category"), [m("Fix Held %", "Held")], pg,
                "Fixes that held 90 days, by category", "Not raised again at the centre within 90 days", "Bar chart of the share of fixes that held, by category.",
                colors=[GOLD], sort=by_measure(E, "Fix Held %", desc=False)))
    v.append(tbl("overdue", 24, Y0 + 386, 1232, 176, [column("fact_action", "ActionRef", "Action"), column("dim_centre", "CentreName", "Centre"),
                                                     column("fact_action", "Finding"), column("fact_action", "DueOn", "Due"), column("fact_action", "OwnerRole", "Owner"),
                                                     column("fact_action", "AssignedTo", "Assigned to"), column("fact_action", "EscalatedTo", "Escalated to")], pg,
                 "Overdue actions", "Oldest due date first", "Table of overdue actions with owner, assignee and escalation.",
                 sort=by_column("fact_action", "DueOn"), filters=[int_filter("fOverdue", "fact_action", "IsOverdue", 1)]))
    return v + footer()


def p5():
    pg = "P5"
    v = header(pg, '"Escalated actions: " & ' + pct("Escalation Share") + ' & " overall; highest for " & CALCULATE ( MAXX ( TOPN ( 1, VALUES ( dim_team[TeamName] ), [Escalation Share] ), dim_team[TeamName] ), dim_team[Role] = "Coach" )')
    v.append(ch("esc", "clusteredBarChart", 24, Y0, 460, 444, column("dim_team", "TeamName", "Coach"), [m("Escalation Share")], pg,
                "Actions escalated, by raising coach", "Not done by 7 days after the due date", "Bar chart of the share of actions escalated for each coach.",
                colors=[ORANGE], sort=by_measure(E, "Escalation Share"), filters=[cat_filter("fCoach", "dim_team", "Role", ["Coach"])]))
    v.append(mx("coach_mx", 496, Y0, 760, 444, [column("dim_team", "TeamName", "Coach")],
                [m("Visits"), m("Coverage %", "Done as planned"), m("Actions Fixed"), m("Fix Held %", "Fix held"), m("Escalation Share", "Escalated"),
                 m("Health Index", "Index now"), m("Health Index Change", "3-month change")], pg,
                "Coach view", "Index and change are for the coach's own centres", "Matrix of visits, coverage, actions fixed, fixes held, escalation share and centre health by coach.",
                filters=[cat_filter("fCoach2", "dim_team", "Role", ["Coach"])]))
    return v + footer()


def p6():
    pg = "P6"
    top = 'CALCULATE ( MAXX ( TOPN ( 1, VALUES ( fact_finding[Item] ), [Findings] ), fact_finding[Item] ), fact_finding[Kind] = "Would help most" )'
    v = header(pg, '"Coaches rank " & ' + top + ' & " as what would help most"')
    v.append(ch("help1", "clusteredBarChart", 24, Y0, 400, 444, column("fact_finding", "Item"), [m("Findings", "Times ranked first")], pg,
                "Would help most", "Rank 1 at each visit", "Bar chart of the item ranked first as what would help most.", colors=[GOLD],
                sort=by_measure(E, "Findings"), filters=[cat_filter("fHelp1", "fact_finding", "Kind", ["Would help most"])]))
    v.append(ch("didnt", "clusteredBarChart", 436, Y0, 400, 444, column("fact_finding", "Item"), [m("Findings", "Visits")], pg,
                "What did not work", "Each one raises an action", "Bar chart of what did not work, by visits.", colors=[ORANGE],
                sort=by_measure(E, "Findings"), filters=[cat_filter("fDidnt", "fact_finding", "Kind", ["Did not work"])]))
    v.append(ch("worked", "clusteredBarChart", 848, Y0, 408, 444, column("fact_finding", "Item"), [m("Findings", "Visits")], pg,
                "What worked", "As the coach reported it", "Bar chart of what worked, by visits.", colors=[BLUE],
                sort=by_measure(E, "Findings"), filters=[cat_filter("fWorked", "fact_finding", "Kind", ["Worked"])]))
    return v + footer()


def p7():
    pg = "P7"
    v = header(pg, '"Tadika enrolment " & ' + n0("Enrolled") + ' & " at the latest month; attendance " & ' + pct("Attendance") + ' & ", parent pulse " & FORMAT ( [Parent Pulse], "0.00" )')
    v.append(ch("enrol", "lineChart", 24, Y0, 760, 280, column("dim_date", "MonthStart", "Month"), [m("Enrolled")], pg,
                "Tadika enrolment by region, monthly", "January intake; December drop as six-year-olds leave", "Line chart of tadika enrolment by region and month.",
                series=column("dim_centre", "Region"), legend=True, labels=False, value_axis=True, sort=by_column("dim_date", "MonthStart")))
    v.append(ch("attend", "lineChart", 796, Y0, 460, 136, column("dim_date", "MonthStart", "Month"), [m("Attendance")], pg,
                "Attendance by month", "Average across centres", "Line chart of average attendance by month.", labels=False, value_axis=True,
                sort=by_column("dim_date", "MonthStart")))
    v.append(ch("pulse", "lineChart", 796, Y0 + 144, 460, 136, column("dim_date", "MonthStart", "Month"), [m("Parent Pulse")], pg,
                "Parent pulse by month", "Parent survey, 1 to 5", "Line chart of the parent pulse score by month.", labels=False, value_axis=True,
                sort=by_column("dim_date", "MonthStart")))
    v.append(mx("by_quarter", 24, Y0 + 292, 1232, 270, [column("fact_centre_quarter", "Quarter")],
                [m("Visits per Centre in Quarter", "Visits per centre"), m("Enrolment Change in Quarter", "Enrolment change"), m("Slip Rate Next Quarter", "Slipped next quarter")], pg,
                "Support and outcomes by quarter", "Calendar quarters; the last quarter runs to the as-of date", "Matrix of visits per centre, enrolment change and the share that slipped the next quarter.",
                sort=by_column("fact_centre_quarter", "Quarter")))
    return v + footer()


def p8():
    pg = "P8"
    v = header(pg, '"The risk model ranks the held-out quarter at AUC " & FORMAT ( [Model AUC], "0.00" ) & " (baseline " & FORMAT ( [Baseline AUC], "0.00" ) & "); visit priority uses the " & LOWER ( [Priority Source] )')
    v.append(card("kpi_p8", 24, Y0, 1232, 92, ["Model AUC", "Baseline AUC", "Model Top 10 Precision", "Baseline Top 10 Precision", "High Risk Centres"],
                  "Risk model against the baseline on the held-out quarter, and centres in the high risk band."))
    v.append(tbl("priority", 24, Y0 + 104, 1232, 458, [column("dim_centre", "CentreName", "Centre"), column("dim_centre", "CoachName", "Coach"),
                                                      m("Priority Rank", "Rank for coach"), m("Visit Priority"), column("gold_centre_score", "RiskBand", "Risk"),
                                                      column("gold_centre_score", "Tier", "Tier"), column("gold_centre_score", "Reason", "Main reason"),
                                                      m("Next Visit Due"), m("Overdue Actions")], pg,
                 "Visit priority by centre", "Priority = 50 x risk + 30 x visit lateness + 20 x overdue actions; rank 1 = visit first", "Table of every centre's visit priority, rank, risk band, tier and main reason.",
                 sort=by_measure(E, "Visit Priority")))
    return v + footer()


GUIDE = [("How to read this report", 12, INK, True, False),
         ("Overview: health, coverage and actions at a glance. Coverage: planned visits done and missed. Centre health: the health index by region and centre. "
          "Actions: what was raised, how long it took, whether it held. Coaches: each coach's coverage, fixes and escalations. What would help: the survey's "
          "rankings. Outcomes: enrolment, attendance and parent pulse. Risk and next visits: the risk model against its baseline, and where to go first.", 10, SEC, False, False),
         ("Definitions", 12, INK, True, False),
         ("Visit score (0 to 100) = 35% centre readiness + 35% teacher capability + 15% learning environment + 15% compliance (three yes or no items "
          "from the company's own checklist). Health index = average of the centre's last three visit scores. Tiers: Champion 70 and over, Developing "
          "50 to 69, Critical under 50, Not rated with no visit.", 10, SEC, False, False),
         ("Visit frequency by tier: Champion every 8 weeks, Developing every 4, Critical every 2, Not rated every 4. Coverage = done / (done + missed) "
          "for plans on or before the as-of date.", 10, SEC, False, False),
         ("Actions: due 7 days after the visit for compliance, 14 for the learning environment, 30 for a coaching plan, 21 otherwise. Done = the centre "
          "reported it done; Fixed = the coach checked it at the next visit. Escalated = not done by 7 days after the due date. Fix held = not raised "
          "again at the centre within 90 days.", 10, SEC, False, False),
         ("Quarter: a calendar quarter (2026 Q2 = April to June), not a school term. Slip: next quarter the centre drops a tier or its tadika enrolment "
          "falls 5% or more. The risk model (logistic regression) is compared with a baseline (a centre that slipped this quarter slips next) on a "
          "held-out quarter; it drives the visit priority only at AUC 0.60 or more and when it beats the baseline. Otherwise the rule (70 - index) / 30 does.", 10, SEC, False, False),
         ("Terms: tadika = preschool for ages 4 to 6; taska = childcare for children under 4; KP2026 = the national preschool curriculum from January 2026.", 10, SEC, False, False),
         ("Security: one row-level role per region, plus All regions. All names and figures are synthetic; there is no child or parent record.", 10, SEC, False, False)]


def p9():
    v = header("P9", None, slicers=False)
    for vis, txt in ((v[0], "Report guide and data dictionary"), (v[1], "What each page answers, how each number is calculated, and who sees what")):
        vis["visual"]["visualContainerObjects"]["title"][0]["properties"]["text"] = s(txt)   # fixed text
    v.append(textbox("guide_text", P(24, Y0, 1232, 562, *nz()), GUIDE, panel=True, accent="#D9DCE1"))
    return v + footer()


BUILDERS = {"P1": p1, "P2": p2, "P3": p3, "P4": p4, "P5": p5, "P6": p6, "P7": p7, "P8": p8, "P9": p9}


# ------------------------------------------------------------------------------------------------------------------------ writers
def crlf(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\r\n", "\n").replace("\n", "\r\n"))


def tq(name):
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


def dax_block(dax, indent):
    lines = dax.split("\n")
    if len(lines) == 1:
        return " " + dax
    return "\n" + "\n".join(indent + ln for ln in lines)


SORTBY = {("fact_action", "AgeBand"): "AgeBandOrder"}   # age bands in age order, not A to Z (capture check)


def write_model(out):
    sm = os.path.join(out, NAME + ".SemanticModel")
    if os.path.isdir(sm):
        pass  # regenerate in place: the synced folder refuses deletes (this project); every file below is rewritten
    d = os.path.join(sm, "definition")
    write_json(os.path.join(sm, ".platform"), {"$schema": SCHEMA["platform"], "metadata": {"type": "SemanticModel", "displayName": NAME},
               "config": {"version": "2.0", "logicalId": lt("model")}})
    write_json(os.path.join(sm, "definition.pbism"), {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                                       "version": "4.2", "settings": {"qnaEnabled": False}})
    crlf(os.path.join(d, "database.tmdl"), "database\n\tcompatibilityLevel: 1702\n\n")
    crlf(os.path.join(d, "cultures", "en-MY.tmdl"), "cultureInfo en-MY\n\n")
    crlf(os.path.join(d, "expressions.tmdl"),
         "/// Direct Lake binding to LH_SarangRiang via OneLake (Lakehouse without schemas; shape from P43).\n"
         "expression 'DirectLake - LH_SarangRiang' =\n\t\tlet\n\t\t    Source = AzureStorage.DataLake(\"https://onelake.dfs.fabric.microsoft.com/%s/%s\", [HierarchicalNavigation=true])\n"
         "\t\tin\n\t\t    Source\n\n" % (WS, LH))
    crlf(os.path.join(d, "functions.tmdl"), fn_block())
    tables = list(COLS) + ["_measures"]
    for t, cols in COLS.items():
        out_t = ["/// %s" % TDESC[t], "table %s" % tq(t)]
        if t in HIDDEN_TABLES:
            out_t.append("\tisHidden")
        out_t += ["\tlineageTag: %s" % lt("t", t), ""]
        for cname, typ, hidden, fmt, desc in cols:
            if desc:
                out_t.append("\t/// %s" % desc)
            out_t.append("\tcolumn %s" % tq(cname))
            out_t.append("\t\tdataType: %s" % typ)
            if fmt:
                out_t.append("\t\tformatString: %s" % fmt)
            if hidden:
                out_t.append("\t\tisHidden")
            out_t += ["\t\tlineageTag: %s" % lt("c", t, cname), "\t\tsummarizeBy: none", "\t\tsourceColumn: %s" % cname]
            if (t, cname) in SORTBY:
                out_t.append("\t\tsortByColumn: %s" % tq(SORTBY[(t, cname)]))
            out_t.append("")
            if typ == D:
                out_t += ["\t\tannotation UnderlyingDateTimeDataType = Date", ""]
            out_t += ["\t\tannotation SummarizationSetBy = Automatic", ""]
        out_t += ["\tpartition %s = entity" % tq(t), "\t\tmode: directLake", "\t\tsource", "\t\t\tentityName: %s" % t,
                  "\t\t\texpressionSource: 'DirectLake - LH_SarangRiang'", ""]
        crlf(os.path.join(d, "tables", t + ".tmdl"), "\n".join(out_t) + "\n")
    # measures table, hosted on the one-row gold_measures table
    ml = ["/// Home table for every measure.", "table _measures", "\tlineageTag: %s" % lt("t", "_measures"), ""]
    allm = [(n_, dx, f_, fo, de) for n_, dx, f_, fo, de in MEASURES] + [(k, v, None, "Report text", None) for k, v in sorted(TEXT.items())]
    for n_, dx, f_, fo, de in allm:
        if de:
            ml.append("\t/// %s" % de)
        ml.append("\tmeasure %s =%s" % (tq(n_), dax_block(dx, "\t\t\t")))
        if f_:
            ml.append("\t\tformatString: %s" % f_)
        if fo == "Report text":
            ml.append("\t\tisHidden")
        ml += ["\t\tdisplayFolder: %s" % fo, "\t\tlineageTag: %s" % lt("m", n_), ""]
    ml += ["\tcolumn AsOf", "\t\tdataType: dateTime", "\t\tformatString: yyyy-mm-dd", "\t\tisHidden", "\t\tlineageTag: %s" % lt("c", "_measures", "AsOf"),
           "\t\tsummarizeBy: none", "\t\tsourceColumn: AsOf", "", "\t\tannotation UnderlyingDateTimeDataType = Date", "", "\t\tannotation SummarizationSetBy = Automatic", "",
           "\tcolumn ModelUsed", "\t\tdataType: string", "\t\tisHidden", "\t\tlineageTag: %s" % lt("c", "_measures", "ModelUsed"), "\t\tsummarizeBy: none",
           "\t\tsourceColumn: ModelUsed", "", "\t\tannotation SummarizationSetBy = Automatic", "",
           "\tpartition _measures = entity", "\t\tmode: directLake", "\t\tsource", "\t\t\tentityName: gold_measures", "\t\t\texpressionSource: 'DirectLake - LH_SarangRiang'", ""]
    crlf(os.path.join(d, "tables", "_measures.tmdl"), "\n".join(ml) + "\n")
    rl = []
    for ft, fc, tt, tc in RELS:
        rl += ["relationship r_%s_%s" % (ft, fc.lower()), "\tfromColumn: %s.%s" % (tq(ft), tq(fc)), "\ttoColumn: %s.%s" % (tq(tt), tq(tc)), ""]
    crlf(os.path.join(d, "relationships.tmdl"), "\n".join(rl) + "\n")
    roles = []
    for r in REGIONS:
        rn = "Region " + r
        crlf(os.path.join(d, "roles", rn + ".tmdl"), "/// Sees the centres of %s only.\nrole '%s'\n\tmodelPermission: read\n\n\ttablePermission dim_centre = dim_centre[Region] = \"%s\"\n\n" % (r, rn, r))
        roles.append(rn)
    crlf(os.path.join(d, "roles", "All regions.tmdl"), "/// Head office and trainers: every region.\nrole 'All regions'\n\tmodelPermission: read\n\n")
    roles.append("All regions")
    mdl = ["model Model", "\tculture: en-MY", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tdiscourageImplicitMeasures", "\tsourceQueryCulture: en-MY",
           "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "", "annotation __PBI_TimeIntelligenceEnabled = 0", "",
           'annotation PBI_ProTooling = ["DevMode"]', ""]
    mdl += ["ref table %s" % tq(t) for t in tables] + ["", "ref cultureInfo en-MY", ""] + ["ref role '%s'" % r for r in roles] + [""]
    crlf(os.path.join(d, "model.tmdl"), "\n".join(mdl) + "\n")
    return len(allm), len(RELS), len(tables)


def write_report(out, pages):
    rep = os.path.join(out, NAME + ".Report")
    if os.path.isdir(rep):
        pass  # regenerate in place (see write_model)
    write_json(os.path.join(out, NAME + ".pbip"), {"$schema": SCHEMA["pbip"], "version": "1.0", "artifacts": [{"report": {"path": NAME + ".Report"}}], "settings": {}})
    write_json(os.path.join(rep, ".platform"), {"$schema": SCHEMA["platform"], "metadata": {"type": "Report", "displayName": NAME},
               "config": {"version": "2.0", "logicalId": lt("report")}})
    write_json(os.path.join(rep, "definition.pbir"), {"$schema": SCHEMA["pbir"], "version": "4.0", "datasetReference": {"byPath": {"path": "../%s.SemanticModel" % NAME}}})
    write_json(os.path.join(rep, "definition", "version.json"), {"$schema": SCHEMA["version"], "version": "2.0.0"})
    write_json(os.path.join(rep, "definition", "report.json"), {
        "$schema": SCHEMA["report"],
        "themeCollection": {"customTheme": {"name": THEME_FILE, "reportVersionAtImport": {"visual": "2.11.0", "report": "3.3.0", "page": "2.1.0"},
                                            "type": "RegisteredResources"}},
        "objects": {"outspacePane": [{"properties": {"expanded": b(False)}}]},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": THEME_FILE, "path": THEME_FILE, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}})
    os.makedirs(os.path.join(rep, "StaticResources", "RegisteredResources"), exist_ok=True)
    shutil.copy(theme_path, os.path.join(rep, "StaticResources", "RegisteredResources", THEME_FILE))
    order, nvis = [], 0
    for pid, display, visuals in pages:
        order.append(pid)
        pdir = os.path.join(rep, "definition", "pages", pid)
        write_json(os.path.join(pdir, "page.json"), {"$schema": SCHEMA["page"], "name": pid, "displayName": display, "displayOption": "FitToPage",
                                                     "height": 720, "width": 1280,
                                                     "objects": {"background": [{"properties": {"color": color("#F4F5F7"), "transparency": num(0)}}]}})
        names = set()
        for vis in visuals:
            assert vis["name"] not in names, (pid, vis["name"])
            names.add(vis["name"])
            write_json(os.path.join(pdir, "visuals", vis["name"], "visual.json"), vis)
            nvis += 1
    write_json(os.path.join(rep, "definition", "pages", "pages.json"), {"$schema": SCHEMA["pages"], "pageOrder": order, "activePageName": order[0]})
    return len(order), nvis


if __name__ == "__main__":
    pages = [(pid, disp, BUILDERS[pid]()) for pid, disp in PAGES]
    nm, nr, nt = write_model(out_root)
    np_, nv = write_report(out_root, pages)
    print("[scan] model: %d tables, %d relationships, %d measures (%d text), %d functions; report: %d pages, %d visuals" % (nt, nr, nm, len(TEXT), len(FUNCTIONS), np_, nv))
    print("VERDICT BUILD_BI_OK")
