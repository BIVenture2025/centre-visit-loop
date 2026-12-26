#!/usr/bin/env python3
"""canvas app 'Sarang Visits' for coaches: .pa.yaml generated from the engine kit (pa_yaml builders, kit components, a responsive
layout). Design Package section 2. Edit this file, never the YAML.
Screens: scrToday (plans for the day, by visit priority) -> scrCentre (scores, open actions, last visits) -> scrVisit (check in, survey 1,
survey 2, submit) -> scrCheck (check earlier actions) ; scrScoreTest (the visit score formula against data/score_vectors.json).
Data sources: Team Members, Centres, Visit Plans, Visits, Actions, Centre Scores.
'Status' is a system column name too, so the app uses srv_status.
Usage: python3 gen_app.py <kit dir: ../kit> <app dir: .> <out dir>"""
import glob
import json
import os
import re
import sys

KIT, APPDIR, OUT = sys.argv[1:4]
sys.path.insert(0, KIT)
from pa_yaml import (app, button, combobox, container, ctl, dropdown, gallery, instance, screen, text, timer, text_input,  # noqa: E402
                     date_picker, write_app)

TM, CE, PL, VI, AC, CS = "'Team Members'", "Centres", "'Visit Plans'", "Visits", "Actions", "'Centre Scores'"
PAD = "If(nfIsMobile, nfSpace.Md, nfSpace.Xxl)"
TOUCH = "nfSize.Touch"
GROW = "If(nfIsMobile, 1, 0)"
TILE_W = "(Parent.Width - nfSpace.Md) / 2"
RAD = dict(RadiusTopLeft="nfRadius.Pill", RadiusTopRight="nfRadius.Pill", RadiusBottomLeft="nfRadius.Pill", RadiusBottomRight="nfRadius.Pill")
FOOT = '"Sarang Riang Early Years is fictional · synthetic data · no child records"'
TKIND = 'Switch({s}, "Champion", "Success", "Developing", "Warn", "Critical", "Danger", "Neutral")'
AKIND = 'Switch({s}, "Fixed", "Success", "Awaiting check", "Info", "Overdue", "Danger", "Warn")'
FILL = 'Switch({k}, "Success", nfColor.SuccessFill, "Warn", nfColor.WarnFill, "Danger", nfColor.DangerFill, "Info", nfColor.InfoFill, nfColor.NeutralFill)'
TXT = 'Switch({k}, "Success", nfColor.SuccessText, "Warn", nfColor.WarnText, "Danger", nfColor.DangerText, "Info", nfColor.InfoText, nfColor.NeutralText)'

theme = sorted(glob.glob(os.path.join(APPDIR, "theme", "*.AppFormulas.fx")))
tokens = open(theme[0], encoding="utf-8").read()
core = open(os.path.join(KIT, "powerfx", "nf_core.fx"), encoding="utf-8").read()
vec = json.load(open(os.path.join(APPDIR, "..", "data", "score_vectors.json"), encoding="utf-8"))["visit_score"]
vrows = ",\n    ".join('{{ Id: "{i}", R: {r}, C: {c}, E: "{e}", P: {p}, X: {x} }}'.format(i=v["id"], r=v["readiness"], c=v["capability"],
                                                                                       e=v["environment"], p=v["passes"], x=v["expected"]) for v in vec)
rules = f"""
// ---- rules (contract: Design Package, 'Visit score'; scoring.py; data/score_vectors.json) ----
svScore(r: Number, c: Number, env: Text, passes: Number): Number = 8.75 * (r - 1) + 8.75 * (c - 1) + Switch(env, "Good", 15, "Needs work", 7.5, 0) + 5 * passes;
svDays(d: Date): Text = If(IsBlank(d), "no visit yet", Text(DateDiff(d, Today())) & " days ago");
svMetres(lat1: Number, lon1: Number, lat2: Number, lon2: Number): Number = Round(111320 * Sqrt(Power(lat2 - lat1, 2) + Power((lon2 - lon1) * Cos(Radians(lat1)), 2)), 0);
svVectors = Table(
    {vrows}
);
svObjectives = ["Routine support", "Curriculum coaching (KP2026)", "Compliance check", "Enrolment support", "Issue resolution", "New-teacher induction"];
svReasons = ["Teacher shortage", "Principal pushback", "Low motivation", "Facility problem"];
svActivities = ["Lesson observation", "Teacher coaching", "Materials check", "Parent session", "Issue resolution"];
svWorked = ["Teacher coaching", "Lesson modelling", "Materials refresh", "Parent session", "Routine reset", "Principal follow-through"];
svDidnt = ["Teacher turnover", "Knowledge gap", "Materials missing", "Parent communication", "Classroom routines", "Admin workload", "Facility issue", "Low enrolment demand"];
svHelp = ["More coaching visits", "Teacher training", "Better materials", "Hiring support", "Parent engagement kit", "System fix", "Marketing support", "Principal mentoring"];
"""
# ---- phone units ----------------------------------------------------------------------------------------------------------------------
# The app was made as a PHONE app (DocumentAppType Phone, 640 x 1136). There one unit is HALF a screen pixel: App.Width reads 780 on a 390 px
# phone, so a 14 pt text shows at 7 and a 44 px touch target at 22. Everything below is written in screen pixels and multiplied by UNITS once,
# here: the tokens, the breakpoints, the literal sizes on the screens and in the kit components. A tablet app would use UNITS = 1.
UNITS = 2
PX = ("Width|Height|LayoutMinHeight|LayoutMinWidth|LayoutMaxWidth|LayoutGap|TemplateSize|TemplatePadding|Size|PaddingTop|PaddingBottom|PaddingLeft|"
      "PaddingRight|BorderThickness|FocusedBorderThickness|RadiusTopLeft|RadiusTopRight|RadiusBottomLeft|RadiusBottomRight|X|Y")


def px_value(expr):
    """Scale the pixel literals of one size formula. A formula that is only a number is a size; inside a longer formula only numbers of 24 or
    more are sizes (the small ones are counts and halves: 2 * nfSize.Touch, / 2, Min(5, ...))."""
    if re.fullmatch(r"=\d+(\.\d+)?", expr):
        return "=" + format(float(expr[1:]) * UNITS, "g")
    return re.sub(r"(?<![\w.\"'])(\d+)(?![\w.\"'])", lambda m: str(int(m[1]) * UNITS) if int(m[1]) >= 24 else m[1], expr)


INPUTS = ("ModernDropdown", "ModernCombobox", "ModernDatePicker", "ModernTextInput", "ModernButton")


def px_nodes(nodes):
    for n in nodes:
        pr = n.get("Properties", {})
        kind = str(n.get("Control", "")).split("@")[0]
        if kind in INPUTS:                       # the control default is 12 px; 16 px reads on a phone and stops iOS zooming into the field
            pr.setdefault("Size", "=nfType.Input")
        if kind == "ModernCheckbox":
            pr.setdefault("Size", "=nfType.Body")
            pr.setdefault("CheckboxSize", "=nfSize.Icon")
            pr.setdefault("Height", "=nfSize.HitTarget")
        for k in list(pr):
            if re.fullmatch(PX, k) and isinstance(pr[k], str):
                pr[k] = px_value(pr[k])
        px_nodes(n.get("Children", []) or [])


def px_component(src):
    """The kit component files are text: same rule, line by line, on the size properties only."""
    return re.sub(rf"(?m)^(\s+(?:{PX}): )(=.+)$", lambda m: m[1] + px_value(m[2]), src)


def px_tokens(src):
    def block(m):
        return re.sub(r"(:\s+)(\d+)", lambda n: n[1] + (n[2] if n[2] == "999" else str(int(n[2]) * UNITS)), m[0])
    out, n = re.subn(r"nf(?:Type|Space|Radius|Size) = \{.*?\};", block, src, flags=re.S)
    assert n == 4, n
    for a_, b_ in (("App.Width < 640", f"App.Width < {640 * UNITS}"), ("App.Width >= 1024", f"App.Width >= {1024 * UNITS}"),
                   ("nfPageMaxW  = 1200", f"nfPageMaxW  = {1200 * UNITS}")):
        assert out.count(a_) == 1, a_
        out = out.replace(a_, b_)
    return out


formulas = px_tokens(tokens) + "\n" + core + "\n" + rules


def header(name, title, sub, back=True, onback="Back()"):
    return instance(name, "cmpPageHeader", dict(Title=title, Subtitle=sub, ShowBack="true" if back else "false", OnBack=onback,
                    AlignInContainer="AlignInContainer.Stretch", LayoutMinHeight=56, FillPortions=0, Height="If(nfIsMobile, 64, 88)"))


def foot(name):
    return text(name, FOOT, size="nfType.Micro", color="nfColor.TextMuted", Align="Align.Center", AccessibleLabel=FOOT, AutoHeight="true",
                AlignInContainer="AlignInContainer.Stretch")


def cap(name, t, **kw):
    return text(name, f'"{t}"', size="nfType.Caption", weight="Semibold", color="nfColor.TextMuted", AccessibleLabel=f'"{t}"', AutoHeight="true",
                AlignInContainer="AlignInContainer.Stretch", **kw)


def body(name, value, acc, **kw):
    return text(name, value, AccessibleLabel=acc, AutoHeight="true", AlignInContainer="AlignInContainer.Stretch", **kw)


def pill(name, label_, kind, acc, width=100, **kw):
    return text(name, label_, size="nfType.Caption", weight="Semibold", color=TXT.format(k=kind), Fill=FILL.format(k=kind), AccessibleLabel=acc,
                Align="Align.Center", VerticalAlign="VerticalAlign.Middle", Height=28, Width=width, PaddingTop=0, PaddingBottom=0, LayoutMinHeight=28,
                Wrap="false", **RAD, **kw)


def toast(prefix):
    return [instance(f"cmp{prefix}Toast", "cmpToast", dict(Show="locToast", Visible="locToast", Kind="locToastKind", Message="locToastMsg",
                     OnDismiss="UpdateContext({ locToast: false })", Width="Min(480, Parent.Width - 2 * nfSpace.Lg)", Height="nfSize.RowLg",
                     X="(Parent.Width - Self.Width) / 2", Y="Parent.Height - Self.Height - nfSpace.Xxl")),
            timer(f"tmr{prefix}Toast", 4000, on_end="UpdateContext({ locToast: false })", Start="locToast", AutoStart="locToast", Repeat="false", Reset="true")]


def page(prefix, title, sub, main, extra=(), onvisible=None, back=True, onback="Back()"):
    props = dict(Fill="nfColor.Canvas")
    if onvisible:
        props["OnVisible"] = onvisible
    return screen("scr" + prefix if not prefix.startswith("scr") else prefix, [
        container(f"cnt{prefix}Root", "Vertical", [
            header(f"cmp{prefix}Header", title, sub, back=back, onback=onback),
            container(f"cnt{prefix}Body", "Vertical", main, gap="nfSpace.Lg", pad=PAD, FillPortions=1, AlignInContainer="AlignInContainer.Stretch",
                      LayoutMaxWidth=760, LayoutOverflowY="LayoutOverflow.Scroll", Width="Min(Parent.Width, 760)"),
        ], gap=0, fill="nfColor.Canvas", Width="Parent.Width", Height="Parent.Height", LayoutAlignItems="LayoutAlignItems.Center"),
        *extra], **props)


GO_CENTRE = ("Set(gblCentre, ThisItem.Centre); Set(gblPlan, LookUp('Visit Plans', 'Visit Plan' = ThisItem.'Visit Plan')); "
             "Navigate(scrCentre, ScreenTransition.None)")
SCORE = "LookUp(colScores, Name = ThisItem.Centre.'Centre code')"
GSCORE = "LookUp(colScores, Name = gblCentre.'Centre code')"

# ---------------------------------------------------------------- 1 Today
PLANS = (f"Sort(AddColumns(Filter({PL}, Coach.'Team Member' = gblCoach.'Team Member' && 'Planned for' = dteTdDay.SelectedDate && "
         f"Approval = \"Approved\" && srv_status = \"Planned\"), Pri, Coalesce(LookUp(colScores, Name = Centre.'Centre code').'Visit priority', 0)), Pri, SortOrder.Descending)")
NEXT = (f"First(Sort(Filter({PL}, Coach.'Team Member' = gblCoach.'Team Member' && 'Planned for' > dteTdDay.SelectedDate && Approval = \"Approved\" && "
        f"srv_status = \"Planned\"), 'Planned for', SortOrder.Ascending)).'Planned for'")
td_row = [container("cntTdRow", "Vertical", [
    container("cntTdRowTop", "Horizontal", [
        text("txtTdRowName", "ThisItem.Centre.Name", weight="Semibold", AccessibleLabel="ThisItem.Centre.Name", Wrap="false", FillPortions=1,
             AlignInContainer="AlignInContainer.Stretch", OnSelect=GO_CENTRE),
        pill("txtTdRowTier", f"Coalesce({SCORE}.Tier, \"Not rated\")", TKIND.format(s=f"{SCORE}.Tier"), f"\"Tier \" & {SCORE}.Tier", OnSelect=GO_CENTRE),   # a text swallows the row tap
    ], gap="nfSpace.Sm", AlignInContainer="AlignInContainer.Stretch", LayoutAlignItems="LayoutAlignItems.Center", FillPortions=0, Height=32),
    text("txtTdRowWhy", f"\"Priority \" & {SCORE}.'Priority rank for coach' & \" · \" & {SCORE}.'Main reason' & \" · last visit \" & "
         f"If(IsBlank({SCORE}.'Days since last visit'), \"none yet\", {SCORE}.'Days since last visit' & \" days ago\")",
         size="nfType.Small", color="nfColor.TextMuted", AccessibleLabel=f"{SCORE}.'Main reason'", AlignInContainer="AlignInContainer.Stretch", Height=48, OnSelect=GO_CENTRE),
], gap="nfSpace.Xxs", Width="Parent.TemplateWidth", Height="Parent.TemplateHeight", PaddingLeft="nfSpace.Lg", PaddingRight="nfSpace.Lg",
    LayoutJustifyContent="LayoutJustifyContent.Center", fill="nfColor.Surface", BorderColor="nfColor.Divider", BorderThickness="nfSize.Border")]
td_main = [
    container("cntTdPick", "Horizontal", [
        container("cntTdWho", "Vertical", [cap("txtTdWhoCap", "Viewing as (demo)"),
                  dropdown("drpTdCoach", f"Sort(Filter({TM}, Role = \"Coach\"), Name)", "ThisItem.Name", '"Coach"', default="gblCoach",
                           OnChange="Set(gblCoach, Self.Selected)", AlignInContainer="AlignInContainer.Stretch", Height=TOUCH)],
                  gap="nfSpace.Xs", FillPortions=1, AlignInContainer="AlignInContainer.Stretch"),
        container("cntTdDay", "Vertical", [cap("txtTdDayCap", "Day"),
                  date_picker("dteTdDay", '"Day to show"', DefaultDate="gblDay", OnChange="Set(gblDay, Self.SelectedDate)", AlignInContainer="AlignInContainer.Stretch",
                              Height=TOUCH)], gap="nfSpace.Xs", FillPortions=1, AlignInContainer="AlignInContainer.Stretch"),
    ], gap="nfSpace.Md", AlignInContainer="AlignInContainer.Stretch", FillPortions=0, Height="2 * nfSize.Touch"),
    gallery("galTdPlans", PLANS, td_row, '"Visits planned for the day, highest priority first"', template_size=104, FillPortions=1,
            AlignInContainer="AlignInContainer.Stretch", Visible=f"!IsEmpty({PLANS})", LayoutMinHeight=240,
            OnSelect=GO_CENTRE),
    instance("cmpTdEmpty", "cmpEmptyState", dict(Heading='"No visits planned for this day"',
             Body=f'If(IsBlank({NEXT}), "No approved plans ahead yet.", "Your next one is on " & Text({NEXT}, "ddd d mmm") & ".")',
             ActionText='"Show that day"', ShowAction=f"!IsBlank({NEXT})", OnAction=f"Set(gblDay, {NEXT}); Reset(dteTdDay)",
             Visible=f"IsEmpty({PLANS})", AlignInContainer="AlignInContainer.Stretch")),
    button("btnTdTest", '"Score self-test"', "Navigate(scrScoreTest, ScreenTransition.None)", appearance="Subtle", accessible='"Open the score self-test"',
           Height=TOUCH, AlignInContainer="AlignInContainer.Start", Width=180),
    foot("txtTdFoot"),
]
DEFDAY = (f"Coalesce(First(Sort(Filter({PL}, Coach.'Team Member' = gblCoach.'Team Member' && 'Planned for' >= Today() && Approval = \"Approved\" && "
          f"srv_status = \"Planned\"), 'Planned for', SortOrder.Ascending)).'Planned for', Date(2026, 12, 11))")
scr_today = page("Td", '"Today"', 'Text(dteTdDay.SelectedDate, "ddd d mmm") & " · " & gblCoach.Name', td_main, back=False, onback="false", extra=toast("Td"),
                 onvisible=f"If(IsBlank(gblCoach), Set(gblCoach, LookUp({TM}, Code = \"T07\"))); If(IsBlank(gblDay), Set(gblDay, {DEFDAY})); Refresh({PL}); ClearCollect(colScores, {CS})")
scr_today["name"] = "scrToday" if "name" in scr_today else scr_today.get("name")

# ---------------------------------------------------------------- 2 Centre
OPEN = f"Sort(Filter({AC}, Centre.Centre = gblCentre.Centre && (srv_status = \"Open\" || srv_status = \"Awaiting check\")), 'Due on', SortOrder.Ascending)"
ASTATE = 'If(ThisItem.srv_status = "Awaiting check", "Awaiting check", ThisItem.\'Due on\' < Today(), "Overdue", "Open")'
ce_act = [container("cntCeAct", "Horizontal", [
    text("txtCeActName", "ThisItem.Finding & \" · due \" & Text(ThisItem.'Due on', \"d mmm\")", AccessibleLabel="ThisItem.Finding", FillPortions=1,
         AlignInContainer="AlignInContainer.Stretch", VerticalAlign="VerticalAlign.Middle"),
    pill("txtCeActState", ASTATE, AKIND.format(s=ASTATE), f"\"State: \" & {ASTATE}", width=116),
], gap="nfSpace.Sm", Width="Parent.TemplateWidth", Height="Parent.TemplateHeight", LayoutAlignItems="LayoutAlignItems.Center", PaddingLeft="nfSpace.Sm",
    PaddingRight="nfSpace.Sm")]
LAST = f"FirstN(Sort(Filter({VI}, Centre.Centre = gblCentre.Centre && srv_status = \"Submitted\"), 'Visit date', SortOrder.Descending), 3)"
kpi = lambda nm, title, val, capn, kind: instance(nm, "cmpKpiTile", dict(Title=f'"{title}"', Value=val, Caption=capn, Kind=kind, Width=TILE_W, Height=128))  # noqa: E731
ce_main = [
    body("txtCeWho", "\"Principal \" & gblCentre.Principal & \" · \" & Lower(gblCentre.Ownership) & If(gblCentre.'Has taska wing' = \"Yes\", \" · tadika and taska\", \" · tadika\")",
         '"Principal and centre type"', color="nfColor.TextBody"),
    container("cntCeKpis", "Horizontal", [
        kpi("cmpCeHi", "Health index", f"Text({GSCORE}.'Health index', \"0.0\")", f"Coalesce({GSCORE}.Tier, \"Not rated\")", f"{TKIND.format(s=GSCORE + '.Tier')}"),
        kpi("cmpCePri", "Visit priority", f"Text({GSCORE}.'Visit priority', \"0.0\")", f"Lower({GSCORE}.'Risk band') & \" risk of slipping\"",
            f"Switch({GSCORE}.'Risk band', \"High\", \"Danger\", \"Medium\", \"Warn\", \"Neutral\")"),
    ], gap="nfSpace.Md", AlignInContainer="AlignInContainer.Stretch", FillPortions=0, Height=128),
    cap("txtCeActCap", "Open actions"),
    gallery("galCeActs", OPEN, ce_act, '"Open actions at this centre"', template_size=52, FillPortions=0, Height=f"Min(5, Max(1, CountRows({OPEN}))) * 52",
            AlignInContainer="AlignInContainer.Stretch", Visible=f"!IsEmpty({OPEN})"),
    body("txtCeNoAct", '"No open actions at this centre."', '"No open actions"', color="nfColor.TextMuted", Visible=f"IsEmpty({OPEN})"),
    cap("txtCeLastCap", "Last visits"),
    body("txtCeLast", f"If(IsEmpty({LAST}), \"No visits yet.\", Concat({LAST}, Text('Visit date', \"d mmm yyyy\") & \" · score \" & Text('Visit score', \"0.0\") & \" · \" & Objective, Char(10)))",
         '"Last visits"'),
    button("btnCeCheckIn", '"Check in"', "Navigate(scrVisit, ScreenTransition.None)", accessible='"Check in at this centre"', icon="Location", Height=TOUCH,
           AlignInContainer="AlignInContainer.Stretch"),
    foot("txtCeFoot"),
]
scr_centre = page("Ce", "gblCentre.Name", f"Coalesce({GSCORE}.'Main reason', \"\")", ce_main, onback="Navigate(scrToday, ScreenTransition.None)",
                  onvisible=f"Refresh({AC}); ClearCollect(colScores, {CS})")

# ---------------------------------------------------------------- 3 Visit (check in, survey 1, survey 2)
DIST = "svMetres(gblCentre.Latitude, gblCentre.Longitude, locLat, locLon)"
R, C = "Value(drpVsReady.Selected.Value)", "Value(drpVsCap.Selected.Value)"
PASSES = "If(chkVsReg.Checked, 1, 0) + If(chkVsFire.Checked, 1, 0) + If(chkVsAid.Checked, 1, 0)"
SC = f"svScore({R}, {C}, drpVsEnv.Selected.Value, {PASSES})"
ok1 = ("!IsBlank(drpVsRel.Selected) && !IsBlank(drpVsReady.Selected) && !IsBlank(drpVsCap.Selected) && !IsBlank(drpVsEnv.Selected) && "
       f"({R} > 2 || !IsBlank(drpVsReason.Selected))")
ok2 = "CountRows(cmbVsAct.SelectedItems) > 0 && !IsBlank(drpVsHelp1.Selected) && !IsBlank(drpVsHelp2.Selected) && drpVsHelp1.Selected.Value <> drpVsHelp2.Selected.Value"
step = lambda n: f"locStep = {n}"  # noqa: E731
v0 = container("cntVsStep0", "Vertical", [
    body("txtVsLoc", f"If(IsBlank(locLat), \"Location is off. You can still check in; the visit is saved without a location.\", \"Location found · \" & {DIST} & \" m from the centre\")",
         '"Location"', color=f"If(IsBlank(locLat), nfColor.WarnText, nfColor.SuccessText)"),
    cap("txtVsObjCap", "Objective"),
    dropdown("drpVsObj", "svObjectives", "ThisItem.Value", '"Objective"', default="{ Value: Coalesce(gblPlan.Objective, \"Routine support\") }",
             AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsObj2Cap", "Second objective (optional)"),
    dropdown("drpVsObj2", 'Table({ Value: "None" }, svObjectives)', "ThisItem.Value", '"Second objective, optional"', default='{ Value: "None" }',
             AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsPhotoCap", "Room photo (no people in the frame)"),
    ctl("addVsPhoto", "AddMedia", dict(AccessibleLabel='"Take or choose a room photo"', Height=TOUCH, Width=240, Size=12, Fill="nfColor.Surface", Color="nfColor.TextStrong", BorderColor="nfColor.Border",
                                       BorderThickness=1)),
    ctl("imgVsPhoto", "Image", dict(Image="addVsPhoto.Media", Height=160, Width=240, AccessibleLabel='"Room photo preview"', Visible="!IsBlank(addVsPhoto.Media)",
                                    ImagePosition="ImagePosition.Fit")),
], gap="nfSpace.Sm", Visible=step(0), AlignInContainer="AlignInContainer.Stretch", FillPortions=0, Height="If(IsBlank(addVsPhoto.Media), 320, 490)")
v1 = container("cntVsStep1", "Vertical", [
    cap("txtVsRelCap", "Relationship with the principal"),
    dropdown("drpVsRel", '["Good", "Neutral", "Can be improved"]', "ThisItem.Value", '"Relationship with the principal"', AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsReadyCap", "Centre readiness (1 to 5)"),
    dropdown("drpVsReady", '["1", "2", "3", "4", "5"]', "ThisItem.Value", '"Centre readiness, 1 to 5"', AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsReasonCap", "Reason for low readiness", Visible=f"!IsBlank(drpVsReady.Selected) && {R} <= 2"),
    dropdown("drpVsReason", "svReasons", "ThisItem.Value", '"Reason for low readiness"', Visible=f"!IsBlank(drpVsReady.Selected) && {R} <= 2",
             AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsCapCap", "Teacher capability (1 to 5)"),
    dropdown("drpVsCap", '["1", "2", "3", "4", "5"]', "ThisItem.Value", '"Teacher capability, 1 to 5"', AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsEnvCap", "Learning environment"),
    dropdown("drpVsEnv", '["Good", "Needs work", "Poor"]', "ThisItem.Value", '"Learning environment"', AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsCompCap", "Compliance quick check (the company's own checklist)"),
    ctl("chkVsReg", "ModernCheckbox", dict(Label='"Registration certificate on display"', AccessibleLabel='"Registration certificate on display"', Default="false")),
    ctl("chkVsFire", "ModernCheckbox", dict(Label='"Fire drill log up to date"', AccessibleLabel='"Fire drill log up to date"', Default="false")),
    ctl("chkVsAid", "ModernCheckbox", dict(Label='"First-aid kit complete"', AccessibleLabel='"First-aid kit complete"', Default="false")),
    body("txtVsScore", f"If({ok1}, \"Visit score so far: \" & Text({SC}, \"0.##\"), \"Visit score appears when the four answers are in.\")", '"Visit score so far"',
         weight="Semibold"),
], gap="nfSpace.Sm", Visible=step(1), AlignInContainer="AlignInContainer.Stretch", FillPortions=0,
    Height=f"If(!IsBlank(drpVsReady.Selected) && {R} <= 2, 610, 530)")
v2 = container("cntVsStep2", "Vertical", [
    cap("txtVsActCap", "Activities completed"),
    combobox("cmbVsAct", "svActivities", "ThisItem.Value", '"Activities completed"', multi=True, AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsWorkCap", "What worked"),
    combobox("cmbVsWork", "svWorked", "ThisItem.Value", '"What worked"', multi=True, AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsDidntCap", "What did not work (each one raises an action)"),
    combobox("cmbVsDidnt", "svDidnt", "ThisItem.Value", '"What did not work"', multi=True, AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsHelp1Cap", "Would help most"),
    dropdown("drpVsHelp1", "svHelp", "ThisItem.Value", '"Would help most"', AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsHelp2Cap", "Would help next"),
    dropdown("drpVsHelp2", "svHelp", "ThisItem.Value", '"Would help next"', AlignInContainer="AlignInContainer.Stretch", Height=TOUCH),
    cap("txtVsNotesCap", "Notes (optional)"),
    text_input("txtVsNotes", '"Anything the next visit should know"', '"Notes, optional"', kind="Multiline", AlignInContainer="AlignInContainer.Stretch", Height=90),
], gap="nfSpace.Sm", Visible=step(2), AlignInContainer="AlignInContainer.Stretch", FillPortions=0, Height=530)
REF = '"V-" & Text(Now(), "yymm") & "-L" & Text(Now(), "ddhhmmss")'
EARLIER = f"Filter({AC}, Centre.Centre = gblCentre.Centre && (srv_status = \"Open\" || srv_status = \"Awaiting check\") && 'Raised on' < Today())"
send = ("UpdateContext({ locBusy: true });\n"
        f"Set(gblVisit, Patch({VI}, Defaults({VI}), {{ Name: {REF}, 'Visit date': Today(), 'Check-in': locIn, 'Check-out': Now(),\n"
        "    Latitude: locLat, Longitude: locLon, Objective: drpVsObj.Selected.Value,\n"
        "    'Second objective': If(drpVsObj2.Selected.Value = \"None\", Blank(), drpVsObj2.Selected.Value),\n"
        f"    'Relationship with principal': drpVsRel.Selected.Value, 'Centre readiness (1-5)': {R},\n"
        f"    'Reason for low readiness': If({R} <= 2, drpVsReason.Selected.Value, Blank()), 'Teacher capability (1-5)': {C},\n"
        "    'Learning environment': drpVsEnv.Selected.Value, 'Registration certificate on display': If(chkVsReg.Checked, \"Yes\", \"No\"),\n"
        "    'Fire drill log up to date': If(chkVsFire.Checked, \"Yes\", \"No\"), 'First-aid kit complete': If(chkVsAid.Checked, \"Yes\", \"No\"),\n"
        f"    'Compliance items passed': {PASSES}, 'Activities completed': Concat(cmbVsAct.SelectedItems, Value, \", \"),\n"
        "    'What worked': Concat(cmbVsWork.SelectedItems, Value, \", \"), 'What did not work': Concat(cmbVsDidnt.SelectedItems, Value, \", \"),\n"
        f"    'Would help most': drpVsHelp1.Selected.Value, 'Would help next': drpVsHelp2.Selected.Value, 'Visit score': {SC},\n"
        "    Notes: txtVsNotes.Text, 'Room photo': If(IsBlank(addVsPhoto.Media), Blank(), { Full: addVsPhoto.Media, Value: addVsPhoto.Media }), srv_status: \"Submitted\", Centre: gblCentre, Coach: gblCoach,\n"
        "    'Visit plan': If(IsBlank(gblPlan), Blank(), gblPlan) }));\n"
        f"If(!IsBlank(gblPlan), Patch({PL}, gblPlan, {{ srv_status: \"Done\", 'Visit ref': gblVisit.Name }}));\n"
        "UpdateContext({ locBusy: false });\n"
        f"If(IsEmpty({EARLIER}), Navigate(scrToday, ScreenTransition.None, {{ locToast: true, locToastKind: \"Success\", locToastMsg: \"Visit sent. Actions are raised in a minute.\" }}),\n"
        "   Navigate(scrCheck, ScreenTransition.None))")
send = ("IfError(" + send + ",\n  UpdateContext({ locBusy: false, locToast: true, locToastKind: \"Danger\", locToastMsg: \"Not sent. Check your connection and try again.\" }))")
nxt = (f"If(locStep = 0, UpdateContext({{ locStep: 1, locIn: Now(), locLat: Location.Latitude, locLon: Location.Longitude }}), "
       f"locStep = 1, UpdateContext({{ locTried1: true }}); If({ok1}, UpdateContext({{ locStep: 2 }})))")
hint = body("txtVsErr", f'If(locStep = 1, If(!IsBlank(drpVsReady.Selected) && {R} <= 2 && IsBlank(drpVsReason.Selected), "Choose a reason for low readiness.", '
            '"Answer the four questions above."), If(!IsBlank(drpVsHelp1.Selected) && drpVsHelp1.Selected.Value = drpVsHelp2.Selected.Value, '
            '"Would help next must differ from would help most.", "Pick at least one activity and both help answers."))', '"Check the answers above"',
            size="nfType.Small", color="nfColor.DangerText",
            Visible=f"(locStep = 1 && locTried1 && !({ok1})) || (locStep = 2 && locTried2 && !({ok2}))")
vs_nav = container("cntVsNav", "Horizontal", [
    button("btnVsBack", '"Back"', "UpdateContext({ locStep: locStep - 1 })", appearance="Outline", accessible='"Previous step"', Visible="locStep > 0",
           Height=TOUCH, FillPortions=GROW, Width=180),
    button("btnVsNext", 'If(locStep = 0, "Start survey", "Next")', nxt, accessible='"Next step"', Visible="locStep < 2", Height=TOUCH, FillPortions=GROW, Width=180),
    button("btnVsSend", '"Submit visit"', f"UpdateContext({{ locTried2: true }}); If({ok2}, {send})", accessible='"Submit the visit"', Visible="locStep = 2",
           Height=TOUCH, FillPortions=GROW, Width=180, DisplayMode="If(locBusy, DisplayMode.Disabled, DisplayMode.Edit)"),
], gap="nfSpace.Sm", LayoutJustifyContent="LayoutJustifyContent.End", AlignInContainer="AlignInContainer.Stretch", FillPortions=0, Height=TOUCH)
scr_visit = page("Vs", 'Switch(locStep, 0, "Check in", 1, "Survey 1 of 2", "Survey 2 of 2")', "gblCentre.Name", [v0, v1, v2, hint, vs_nav, foot("txtVsFoot")],
                 extra=[*toast("Vs"), instance("cmpVsBusy", "cmpLoadingOverlay", dict(Show="locBusy", Visible="locBusy", Message='"Sending..."', X=0, Y=0))],
                 onback="If(locStep > 0, UpdateContext({ locStep: locStep - 1 }), Navigate(scrCentre, ScreenTransition.None))",
                 onvisible="UpdateContext({ locStep: 0, locTried1: false, locTried2: false, locBusy: false, locToast: false, locToastKind: \"Success\", "
                           "locToastMsg: \"\", locLat: Location.Latitude, locLon: Location.Longitude, locIn: Now() }); Reset(addVsPhoto)")

# ---------------------------------------------------------------- 4 Check earlier actions
ck_row = [container("cntCkRow", "Vertical", [
    text("txtCkName", "ThisItem.Finding", weight="Semibold", AccessibleLabel="ThisItem.Finding", AlignInContainer="AlignInContainer.Stretch", Wrap="false"),
    text("txtCkSub", 'If(ThisItem.srv_status = "Awaiting check", "Centre marked it done on " & Text(ThisItem.\'Done on\', "d mmm"), "Not marked done yet") & '
         '" · raised " & Text(ThisItem.\'Raised on\', "d mmm")', size="nfType.Small", color="nfColor.TextMuted", AccessibleLabel='"Action state"',
         AlignInContainer="AlignInContainer.Stretch"),
    container("cntCkBtns", "Horizontal", [
        button("btnCkFixed", '"Fixed"', "Remove(colChecks, Filter(colChecks, Id = ThisItem.Action)); Collect(colChecks, { Id: ThisItem.Action, Fixed: true })",
               appearance='Primary', accessible='"Mark " & ThisItem.Finding & " fixed"', Height=TOUCH, Width=130,
               Appearance='If(LookUp(colChecks, Id = ThisItem.Action).Fixed = true, ButtonAppearance.Primary, ButtonAppearance.Outline)'),
        button("btnCkNot", '"Not fixed"', "Remove(colChecks, Filter(colChecks, Id = ThisItem.Action)); Collect(colChecks, { Id: ThisItem.Action, Fixed: false })",
               appearance='Outline', accessible='"Mark " & ThisItem.Finding & " not fixed"', Height=TOUCH, Width=130,
               Appearance='If(LookUp(colChecks, Id = ThisItem.Action).Fixed = false, ButtonAppearance.Primary, ButtonAppearance.Outline)'),
    ], gap="nfSpace.Sm", AlignInContainer="AlignInContainer.Stretch", FillPortions=0, Height=TOUCH),
], gap="nfSpace.Xxs", Width="Parent.TemplateWidth", Height="Parent.TemplateHeight", PaddingLeft="nfSpace.Lg", PaddingRight="nfSpace.Lg",
    LayoutJustifyContent="LayoutJustifyContent.Center", fill="nfColor.Surface", BorderColor="nfColor.Divider", BorderThickness="nfSize.Border")]
save = ("UpdateContext({ locBusy: true });\n"
        f"Patch({AC}, ForAll(colChecks As k, With({{ a: LookUp({AC}, Action = k.Id) }},\n"
        "  If(k.Fixed, { Action: k.Id, srv_status: \"Fixed\", 'Closed on': Today(), 'Done on': a.'Done on', 'Times checked': Coalesce(a.'Times checked', 0) + 1, "
        "'Last check': \"Fixed\", 'Checked at visit': gblVisit },\n"
        "    { Action: k.Id, srv_status: \"Open\", 'Closed on': Blank(), 'Done on': Blank(), 'Times checked': Coalesce(a.'Times checked', 0) + 1, "
        "'Last check': \"Not fixed\", 'Checked at visit': gblVisit }))));\n"
        "UpdateContext({ locBusy: false });\n"
        "Navigate(scrToday, ScreenTransition.None, { locToast: true, locToastKind: \"Success\", locToastMsg: CountRows(colChecks) & \" checks saved.\" })")
save = ("IfError(" + save + ",\n  UpdateContext({ locBusy: false, locToast: true, locToastKind: \"Danger\", locToastMsg: \"Not saved. Check your connection and try again.\" }))")
ck_main = [
    body("txtCkIntro", '"Actions raised before today at this centre. Mark each one after you look."', '"How to check"', color="nfColor.TextBody"),
    gallery("galCkRows", EARLIER, ck_row, '"Actions to check"', template_size=124, FillPortions=1, AlignInContainer="AlignInContainer.Stretch",
            Visible=f"!IsEmpty({EARLIER})", LayoutMinHeight=240),
    body("txtCkNone", '"Nothing to check at this centre."', '"Nothing to check"', color="nfColor.TextMuted", Visible=f"IsEmpty({EARLIER})"),
    button("btnCkSave", '"Save checks"', save, accessible='"Save the checks"', Height=TOUCH, AlignInContainer="AlignInContainer.Stretch",
           DisplayMode="If(locBusy || IsEmpty(colChecks), DisplayMode.Disabled, DisplayMode.Edit)"),
    button("btnCkSkip", '"Skip for now"', "Navigate(scrToday, ScreenTransition.None)", appearance="Subtle", accessible='"Skip the checks"', Height=TOUCH,
           AlignInContainer="AlignInContainer.Start", Width=200),
    foot("txtCkFoot"),
]
scr_check = page("Ck", '"Check actions"', "gblCentre.Name", ck_main, onback="Navigate(scrToday, ScreenTransition.None)",
                 extra=[*toast("Ck"), instance("cmpCkBusy", "cmpLoadingOverlay", dict(Show="locBusy", Visible="locBusy", Message='"Saving..."', X=0, Y=0))],
                 onvisible="Clear(colChecks); UpdateContext({ locBusy: false, locToast: false, locToastKind: \"Success\", locToastMsg: \"\" })")

# ---------------------------------------------------------------- 5 Score self-test
calc = "ForAll(svVectors As v, { Ok: Abs(svScore(v.R, v.C, v.E, v.P) - v.X) < 0.001, Id: v.Id })"
st_text = f'"Score vectors passed: " & CountRows(Filter({calc}, Ok)) & " of " & CountRows(svVectors)'
scr_test = page("St", '"Score self-test"', '"svScore against data/score_vectors.json"', [
    body("txtStResult", st_text, st_text, size="nfType.SectionHead", weight="Semibold"),
    body("txtStFails", f'"Failed: " & Concat(Filter({calc}, !Ok), Id, "; ")', '"Failed vectors"', color="nfColor.DangerText"),
], onback="Navigate(scrToday, ScreenTransition.None)")

for s, nm in ((scr_today, "scrToday"), (scr_centre, "scrCentre"), (scr_visit, "scrVisit"), (scr_check, "scrCheck"), (scr_test, "scrScoreTest")):
    for k in ("name", "Name"):
        if k in s:
            s[k] = nm


def stretch(nodes):
    """Studio drops AlignInContainer Stretch and FillPortions 1 from containers and galleries on compile (this project, sync2 diff): make every
    vertical container stretch its children instead, so the layout does not rest on the dropped properties."""
    for n in nodes:
        pr = n.get("Properties", {})
        if str(n.get("Control", "")).startswith("GroupContainer") and pr.get("LayoutDirection") == "=LayoutDirection.Vertical" \
                and "LayoutAlignItems" not in pr:
            pr["LayoutAlignItems"] = "=LayoutAlignItems.Stretch"
        stretch(n.get("Children", []) or [])


for s_ in (scr_today, scr_centre, scr_visit, scr_check, scr_test):
    stretch(s_["Children"])
    px_nodes(s_["Children"])
a = app(formulas=formulas, StartScreen='If(Param("screen") = "scoretest", scrScoreTest, scrToday)')
os.makedirs(OUT, exist_ok=True)
write_app(OUT, a, [scr_today, scr_centre, scr_visit, scr_check, scr_test])
cdir = os.path.join(OUT, "Components")
os.makedirs(cdir, exist_ok=True)
for f in ["cmpPageHeader", "cmpKpiTile", "cmpEmptyState", "cmpToast", "cmpLoadingOverlay"]:
    with open(os.path.join(KIT, "components", "Components", f + ".pa.yaml"), encoding="utf-8") as fh:
        comp = px_component(fh.read())
    with open(os.path.join(cdir, f + ".pa.yaml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(comp)
print("wrote", sorted(os.listdir(OUT)), sorted(os.listdir(cdir)))
