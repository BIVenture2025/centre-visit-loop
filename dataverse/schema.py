"""schema.py - Dataverse tables for the Sarang Riang visit loop (solution SarangRiangVisits, prefix srv).

Columns: (SchemaName, label, kind, arg). Kinds: str (max length), memo, int, dec (precision), date, dt (date and time,
time-zone independent), image, lookup (target table). Categoricals are text with the allowed values listed in CHOICES:
the canvas app offers them as dropdowns, the Copy job carries them as plain text, and the model reads them unchanged.
Every table's primary column is srv_Name. KEYS: alternate keys used by the seed upsert and by the app.
"""
PX = "srv"
PUBLISHER = ("SarangRiang", "Sarang Riang (fictional)", "srv", 47210)
SOLUTION = "SarangRiangVisits"
SOLUTION_LABEL = "Sarang Riang Visits"

CHOICES = {
    "region": ["Klang Valley", "Penang", "Johor", "Perak", "All"],
    "role": ["Coach", "Regional lead", "Head of programme quality"],
    "ownership": ["Company-owned", "Franchised"],
    "yesno": ["Yes", "No"],
    "objective": ["Routine support", "Curriculum coaching (KP2026)", "Compliance check", "Enrolment support", "Issue resolution",
                  "New-teacher induction"],
    "relationship": ["Good", "Neutral", "Can be improved"],
    "environment": ["Good", "Needs work", "Poor"],
    "reason": ["Teacher shortage", "Principal pushback", "Low motivation", "Facility problem"],
    "plan_status": ["Planned", "Done", "Missed", "Cancelled"],
    "visit_status": ["Draft", "Submitted"],
    "action_status": ["Open", "Awaiting check", "Fixed"],
    "tier": ["Champion", "Developing", "Critical", "Not rated"],
    "approval": ["Proposed", "Approved"],
    "activities": ["Lesson observation", "Teacher coaching", "Materials check", "Parent session", "Issue resolution"],
    "worked": ["Teacher coaching", "Lesson modelling", "Materials refresh", "Parent session", "Routine reset", "Principal follow-through"],
    "didnt": ["Teacher turnover", "Knowledge gap", "Materials missing", "Parent communication", "Classroom routines", "Admin workload",
              "Facility issue", "Low enrolment demand"],
    "help": ["More coaching visits", "Teacher training", "Better materials", "Hiring support", "Parent engagement kit", "System fix",
             "Marketing support", "Principal mentoring"],
    "compliance": ["Registration certificate on display", "Fire drill log up to date", "First-aid kit complete"],
}

T = [
    {"name": "srv_TeamMember", "label": "Team Member", "plural": "Team Members", "cols": [
        ("srv_Code", "Code", "str", 10), ("srv_Role", "Role", "str", 40), ("srv_Region", "Region", "str", 40),
        ("srv_Email", "Email", "str", 120)]},
    {"name": "srv_ActionRule", "label": "Action Rule", "plural": "Action Rules", "cols": [
        ("srv_Code", "Code", "str", 10), ("srv_Category", "Category", "str", 40), ("srv_DueDays", "Due in days", "int", None),
        ("srv_OwnerRole", "Owner role", "str", 40)]},
    {"name": "srv_Centre", "label": "Centre", "plural": "Centres", "cols": [
        ("srv_Code", "Centre code", "str", 12), ("srv_Region", "Region", "str", 40), ("srv_State", "State", "str", 40),
        ("srv_Area", "Area", "str", 60), ("srv_Ownership", "Ownership", "str", 20), ("srv_HasTaska", "Has taska wing", "str", 3),
        ("srv_CapacityTadika", "Tadika places", "int", None), ("srv_CapacityTaska", "Taska places", "int", None),
        ("srv_OpenedOn", "Opened on", "date", None), ("srv_Principal", "Principal", "str", 80),
        ("srv_PrincipalEmail", "Principal email", "str", 120), ("srv_Latitude", "Latitude", "dec", 6), ("srv_Longitude", "Longitude", "dec", 6),
        ("srv_Coach", "Coach", "lookup", "srv_teammember")]},
    {"name": "srv_VisitPlan", "label": "Visit Plan", "plural": "Visit Plans", "cols": [
        ("srv_PlannedFor", "Planned for", "date", None), ("srv_Objective", "Objective", "str", 40), ("srv_Source", "Source", "str", 30),
        ("srv_TierAtPlan", "Tier when planned", "str", 12), ("srv_Status", "Status", "str", 12), ("srv_VisitRef", "Visit ref", "str", 20),
        ("srv_Approval", "Approval", "str", 12),
        ("srv_Centre", "Centre", "lookup", "srv_centre"), ("srv_Coach", "Coach", "lookup", "srv_teammember")]},
    {"name": "srv_Visit", "label": "Visit", "plural": "Visits", "cols": [
        ("srv_VisitDate", "Visit date", "date", None), ("srv_CheckIn", "Check-in", "dt", None), ("srv_CheckOut", "Check-out", "dt", None),
        ("srv_Latitude", "Latitude", "dec", 6), ("srv_Longitude", "Longitude", "dec", 6), ("srv_Objective", "Objective", "str", 40),
        ("srv_Objective2", "Second objective", "str", 40),
        ("srv_Relationship", "Relationship with principal", "str", 20), ("srv_Readiness", "Centre readiness (1-5)", "int", None),
        ("srv_ReadinessReason", "Reason for low readiness", "str", 40), ("srv_Capability", "Teacher capability (1-5)", "int", None),
        ("srv_Environment", "Learning environment", "str", 12), ("srv_CompRegistration", "Registration certificate on display", "str", 3),
        ("srv_CompFireDrill", "Fire drill log up to date", "str", 3), ("srv_CompFirstAid", "First-aid kit complete", "str", 3),
        ("srv_Passes", "Compliance items passed", "int", None), ("srv_Activities", "Activities completed", "str", 300),
        ("srv_WhatWorked", "What worked", "str", 400), ("srv_WhatDidnt", "What did not work", "str", 400),
        ("srv_HelpRank1", "Would help most", "str", 40), ("srv_HelpRank2", "Would help next", "str", 40),
        ("srv_VisitScore", "Visit score", "dec", 2), ("srv_Status", "Status", "str", 12), ("srv_Notes", "Notes", "memo", 2000),
        ("srv_Photo", "Room photo", "image", None),
        ("srv_Centre", "Centre", "lookup", "srv_centre"), ("srv_Coach", "Coach", "lookup", "srv_teammember"),
        ("srv_Plan", "Visit plan", "lookup", "srv_visitplan")]},
    {"name": "srv_Action", "label": "Action", "plural": "Actions", "cols": [
        ("srv_Finding", "Finding", "str", 80), ("srv_Category", "Category", "str", 40), ("srv_OwnerRole", "Owner role", "str", 40),
        ("srv_RaisedOn", "Raised on", "date", None), ("srv_DueOn", "Due on", "date", None), ("srv_Status", "Status", "str", 16),
        ("srv_DoneOn", "Done on", "date", None), ("srv_ClosedOn", "Closed on", "date", None), ("srv_VerifyCount", "Times checked", "int", None),
        ("srv_LastVerify", "Last check", "str", 12), ("srv_Escalated", "Escalated", "str", 3), ("srv_EscalatedOn", "Escalated on", "date", None),
        ("srv_RemindedOn", "Last reminder", "date", None), ("srv_Note", "Note", "memo", 2000), ("srv_EscalatedTo", "Escalated to", "str", 80),
        ("srv_Centre", "Centre", "lookup", "srv_centre"), ("srv_Visit", "Raised at visit", "lookup", "srv_visit"),
        ("srv_Coach", "Coach", "lookup", "srv_teammember"), ("srv_Rule", "Rule", "lookup", "srv_actionrule"),
        ("srv_VerifiedVisit", "Checked at visit", "lookup", "srv_visit"), ("srv_AssignedTo", "Assigned to", "lookup", "srv_teammember")]},
    {"name": "srv_CentreScore", "label": "Centre Score", "plural": "Centre Scores", "cols": [
        ("srv_HealthIndex", "Health index", "dec", 1), ("srv_Tier", "Tier", "str", 12), ("srv_RiskScore", "Risk of slipping", "dec", 4),
        ("srv_RiskBand", "Risk band", "str", 12), ("srv_Priority", "Visit priority", "dec", 1), ("srv_PriorityRank", "Priority rank for coach", "int", None),
        ("srv_DaysSinceVisit", "Days since last visit", "int", None), ("srv_OverdueActions", "Overdue actions", "int", None),
        ("srv_NextVisitDue", "Next visit due", "date", None), ("srv_ScoredOn", "Scored on", "date", None), ("srv_Reason", "Main reason", "str", 120),
        ("srv_Centre", "Centre", "lookup", "srv_centre")]},
]

KEYS = {"srv_teammember": ("srv_teammember_code", "Code", ["srv_code"]),
        "srv_actionrule": ("srv_actionrule_code", "Code", ["srv_code"]),
        "srv_centre": ("srv_centre_code", "Centre code", ["srv_code"]),
        "srv_visitplan": ("srv_visitplan_name", "Plan key", ["srv_name"]),
        "srv_visit": ("srv_visit_name", "Visit ref", ["srv_name"]),
        "srv_action": ("srv_action_name", "Action ref", ["srv_name"])}
NAV_FILE = "schema_nav.json"
