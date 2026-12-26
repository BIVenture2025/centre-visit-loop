"""flows.py - solution flows in SarangRiangVisits (idempotent by flow name).

  SRV Raise actions from a visit   srv_visit created or changed to Submitted -> findings (what did not work, environment Needs work/Poor,
                                   each failed compliance item) -> Action Rule -> skip a finding with an action not yet Fixed at the centre ->
                                   create the action (due by rule, assigned to the visit's coach) -> one email to the principal (demo inbox)
  SRV Remind and escalate          daily 07:31 MYT: Open actions not done by due + 7 days -> Escalated, Escalated on = due + 7, Escalated to = the
                                   region's lead; then one reminder email per coach for open actions due within 2 days or overdue
  SRV Monthly visit plan           1st of the month 06:13 MYT: Centre Score rows with the next visit due by month end -> a Proposed plan on the first
                                   weekday on or after that date (skipped when the plan key exists)
Emails go to one demo mailbox, which stands in for principals, coaches and leads (demo; every address in the data is fictional).
    python flows.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dv  # noqa: E402
import schema as SC  # noqa: E402

SOL = SC.SOLUTION
DV, OL = "shared_commondataserviceforapps", "shared_office365"
CONN = {DV: ("srv_dataverse", "SRV Dataverse", "<your-dataverse-connection-id>"),
        OL: ("srv_office365", "SRV Office 365 Outlook", "<your-office365-connection-id>")}
DEMO_INBOX = "you@example.com"
NAVF = json.load(open(os.path.join(HERE, SC.NAV_FILE)))
SETS, NAV = NAVF["sets"], NAVF["nav"]
TB = "triggerOutputs()?['body/%s']"
out = {"steps": dv.LOG}


def act(op, conn, params, after):
    return {"runAfter": after, "type": "OpenApiConnection",
            "inputs": {"host": {"apiId": "/providers/Microsoft.PowerApps/apis/" + conn, "connectionName": conn, "operationId": op},
                       "parameters": params, "authentication": "@parameters('$authentication')"}}


def comp(inputs, after):
    return {"runAfter": after, "type": "Compose", "inputs": inputs}


def ok(*names):
    return {n: ["Succeeded"] for n in names}


def bind(table, col, target, guid_expr):
    return {"item/%s@odata.bind" % NAV[table][col]["nav"]: "/%s(@{%s})" % (SETS[target], guid_expr)}


def q(expr):
    return "replace(%s, '''', '''''')" % expr


def envelope(trig, actions, conns):
    cr = {c: {"runtimeSource": "embedded", "connection": {"connectionReferenceLogicalName": CONN[c][0]}, "api": {"name": c}} for c in conns}
    return {"properties": {"connectionReferences": cr, "definition": {
        "$schema": "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#",
        "contentVersion": "1.0.0.0", "parameters": {"$connections": {"defaultValue": {}, "type": "Object"},
                                                    "$authentication": {"defaultValue": {}, "type": "SecureObject"}},
        "triggers": trig, "actions": actions, "outputs": {}}}, "schemaVersion": "1.0.0.0"}


def mail(to, subject, body, after):
    return act("SendEmailV2", OL, {"emailMessage/To": to, "emailMessage/Subject": subject, "emailMessage/Body": body, "emailMessage/Importance": "Normal"}, after)


def raise_flow():
    vd = "formatDateTime(%s, 'yyyy-MM-dd')" % (TB % "srv_visitdate")
    item = "items('For_each_finding')"
    rule = "first(outputs('Find_rule')?['body/value'])"
    didnt = "if(empty(coalesce(%s, '')), json('[]'), split(%s, ', '))" % (TB % "srv_whatdidnt", TB % "srv_whatdidnt")
    env = "if(or(equals(%s, 'Needs work'), equals(%s, 'Poor')), createArray(concat('Environment: ', %s)), json('[]'))" % ((TB % "srv_environment",) * 3)
    comp_ = lambda col, label: "if(equals(%s, 'No'), createArray('Compliance: %s'), json('[]'))" % (TB % col, label)  # noqa: E731
    findings = "@union(%s, %s, %s, %s, %s)" % (didnt, env, comp_("srv_compregistration", "Registration certificate on display"),
                                               comp_("srv_compfiredrill", "Fire drill log up to date"), comp_("srv_compfirstaid", "First-aid kit complete"))
    create = act("CreateRecord", DV, dict({
        "entityName": SETS["srv_action"],
        "item/srv_name": "@{concat('A-', formatDateTime(utcNow(), 'yyMMddHHmmss'), '-', substring(guid(), 0, 4))}",
        "item/srv_finding": "@{%s}" % item, "item/srv_category": "@{%s?['srv_category']}" % rule, "item/srv_ownerrole": "@{%s?['srv_ownerrole']}" % rule,
        "item/srv_raisedon": "@{%s}" % vd, "item/srv_dueon": "@{addDays(%s, int(%s?['srv_duedays']), 'yyyy-MM-dd')}" % (vd, rule),
        "item/srv_status": "Open", "item/srv_verifycount": 0, "item/srv_escalated": "No"},
        **bind("srv_action", "srv_centre", "srv_centre", TB % "_srv_centre_value"),
        **bind("srv_action", "srv_visit", "srv_visit", TB % "srv_visitid"),
        **bind("srv_action", "srv_coach", "srv_teammember", TB % "_srv_coach_value"),
        **bind("srv_action", "srv_assignedto", "srv_teammember", TB % "_srv_coach_value"),
        **bind("srv_action", "srv_rule", "srv_actionrule", "%s?['srv_actionruleid']" % rule)), {})
    loop = {"For_each_finding": {"runAfter": ok("Findings", "Init_new_actions", "Get_centre"), "type": "Foreach", "foreach": "@outputs('Findings')",
                                 "runtimeConfiguration": {"concurrency": {"repetitions": 1}},
                                 "actions": {
                                     "Find_rule": act("ListRecords", DV, {"entityName": SETS["srv_actionrule"], "$top": 1,
                                                                          "$filter": "srv_name eq '@{%s}'" % q(item)}, {}),
                                     "Find_open": act("ListRecords", DV, {"entityName": SETS["srv_action"], "$top": 1,
                                                                          "$filter": "_srv_centre_value eq @{%s} and srv_finding eq '@{%s}' and srv_status ne 'Fixed'"
                                                                          % (TB % "_srv_centre_value", q(item))}, {}),
                                     "New_and_has_rule": {"runAfter": ok("Find_rule", "Find_open"), "type": "If",
                                                          "expression": {"and": [{"greater": ["@length(outputs('Find_rule')?['body/value'])", 0]},
                                                                                 {"equals": ["@length(outputs('Find_open')?['body/value'])", 0]}]},
                                                          "actions": {"Create_action": create,
                                                                      "Note_it": {"runAfter": ok("Create_action"), "type": "AppendToStringVariable",
                                                                                  "inputs": {"name": "NewActions", "value": "<li>@{%s} (due @{addDays(%s, int(%s?['srv_duedays']), 'd MMM yyyy')}, %s)</li>"
                                                                                             % (item, vd, rule, "@{%s?['srv_ownerrole']}" % rule)}}},
                                                          "else": {"actions": {}}}}}}
    centre = "outputs('Get_centre')?['body']"
    A = {"Findings": comp(findings, {}),
         "Init_new_actions": {"runAfter": {}, "type": "InitializeVariable", "inputs": {"variables": [{"name": "NewActions", "type": "string", "value": ""}]}},
         "Get_centre": act("GetItem", DV, {"entityName": SETS["srv_centre"], "recordId": "@{%s}" % (TB % "_srv_centre_value")}, {})}
    A.update(loop)
    A["Any_new"] = {"runAfter": ok("For_each_finding"), "type": "If", "expression": {"not": {"equals": ["@variables('NewActions')", ""]}},
                    "actions": {"Tell_the_principal": mail(DEMO_INBOX, "@{concat('New actions after today''s visit: ', %s?['srv_name'])}" % centre,
                                                           "<p>To: @{%s?['srv_principal']} (@{%s?['srv_principalemail']}), principal, @{%s?['srv_name']}</p>"
                                                           "<p>After the coaching visit on @{formatDateTime(%s, 'd MMM yyyy')} these actions were raised:</p><ul>@{variables('NewActions')}</ul>"
                                                           "<p>Reply to your regional lead when one is done; your coach checks it at the next visit.</p>"
                                                           "<p style='color:#5F6672'>Demo message: Sarang Riang Early Years is fictional. This mailbox stands in for the principal.</p>"
                                                           % (centre, centre, centre, TB % "srv_visitdate"), {})},
                    "else": {"actions": {}}}
    trig = {"When_a_visit_is_submitted": {"type": "OpenApiConnectionWebhook", "inputs": {
        "host": {"connectionName": DV, "operationId": "SubscribeWebhookTrigger", "apiId": "/providers/Microsoft.PowerApps/apis/" + DV},
        "parameters": {"subscriptionRequest/message": 4, "subscriptionRequest/entityname": "srv_visit", "subscriptionRequest/scope": 4,
                       "subscriptionRequest/filteringattributes": "srv_status", "subscriptionRequest/filterexpression": "srv_status eq 'Submitted'"},
        "authentication": "@parameters('$authentication')"}}}
    return envelope(trig, A, [DV, OL])


def recurrence(freq, interval, hours, minutes, days=None):
    sch = {"hours": [str(hours)], "minutes": [minutes]}
    if days:
        sch["monthDays"] = days
    return {"Recurrence": {"type": "Recurrence", "recurrence": {"frequency": freq, "interval": interval, "timeZone": "Singapore Standard Time",
                                                                "schedule": sch}}}


def remind_flow():
    today = "formatDateTime(convertFromUtc(utcNow(), 'Singapore Standard Time'), 'yyyy-MM-dd')"
    a = "items('For_each_late')"
    centre = "outputs('Get_late_centre')?['body']"
    lead = "first(outputs('Find_lead')?['body/value'])?['srv_name']"
    esc = {"For_each_late": {"runAfter": ok("Late_actions"), "type": "Foreach", "foreach": "@outputs('Late_actions')?['body/value']",
                             "runtimeConfiguration": {"concurrency": {"repetitions": 5}},
                             "actions": {
                                 "Get_late_centre": act("GetItem", DV, {"entityName": SETS["srv_centre"], "recordId": "@{%s?['_srv_centre_value']}" % a}, {}),
                                 "Find_lead": act("ListRecords", DV, {"entityName": SETS["srv_teammember"], "$top": 1,
                                                                      "$filter": "srv_role eq 'Regional lead' and srv_region eq '@{%s?['srv_region']}'" % centre},
                                                  ok("Get_late_centre")),
                                 "Escalate": act("UpdateRecord", DV, {"entityName": SETS["srv_action"], "recordId": "@{%s?['srv_actionid']}" % a,
                                                                      "item/srv_escalated": "Yes",
                                                                      "item/srv_escalatedon": "@{addDays(%s?['srv_dueon'], 7, 'yyyy-MM-dd')}" % a,
                                                                      "item/srv_escalatedto": "@{%s}" % lead}, ok("Find_lead")),
                                 "Tell_the_lead": mail(DEMO_INBOX, "@{concat('Escalated: ', %s?['srv_finding'], ' at ', %s?['srv_name'])}" % (a, centre),
                                                       "<p>To: @{%s} (regional lead)</p><p>@{%s?['srv_name']}: <b>@{%s?['srv_finding']}</b> was due on "
                                                       "@{formatDateTime(%s?['srv_dueon'], 'd MMM yyyy')} and is not done 7 days later. Owner: @{%s?['srv_ownerrole']}.</p>"
                                                       "<p style='color:#5F6672'>Demo message (fictional company).</p>" % (lead, centre, a, a, a), ok("Escalate"))}}}
    c = "items('For_each_coach')"
    per_coach = {"For_each_coach": {"runAfter": ok("For_each_late", "Coaches"), "type": "Foreach", "foreach": "@outputs('Coaches')?['body/value']",
                                    "actions": {
                                        "Due_soon": act("ListRecords", DV, {"entityName": SETS["srv_action"], "$orderby": "srv_dueon asc",
                                                                            "$filter": "srv_status eq 'Open' and _srv_assignedto_value eq @{%s?['srv_teammemberid']} "
                                                                                       "and srv_dueon le @{addDays(%s, 2, 'yyyy-MM-dd')}" % (c, today)}, {}),
                                        "Has_any": {"runAfter": ok("Due_soon"), "type": "If",
                                                    "expression": {"greater": ["@length(outputs('Due_soon')?['body/value'])", 0]},
                                                    "actions": {
                                                        "Rows": {"runAfter": {}, "type": "Select", "inputs": {"from": "@outputs('Due_soon')?['body/value']",
                                                                 "select": {"Action": "@item()?['srv_name']", "Finding": "@item()?['srv_finding']",
                                                                            "Due": "@formatDateTime(item()?['srv_dueon'], 'd MMM yyyy')", "Escalated": "@item()?['srv_escalated']"}}},
                                                        "Table": {"runAfter": ok("Rows"), "type": "Table", "inputs": {"from": "@body('Rows')", "format": "HTML"}},
                                                        "Remind_coach": mail(DEMO_INBOX, "@{concat('Actions due or overdue: ', %s?['srv_name'])}" % c,
                                                                             "<p>To: @{%s?['srv_name']} (coach)</p><p>Open actions due within 2 days or overdue:</p>@{body('Table')}"
                                                                             "<p style='color:#5F6672'>Demo message (fictional company).</p>" % c, ok("Table"))},
                                                    "else": {"actions": {}}}}}}
    A = {"Late_actions": act("ListRecords", DV, {"entityName": SETS["srv_action"],
                                                 "$filter": "srv_status eq 'Open' and srv_escalated eq 'No' and srv_dueon lt @{addDays(%s, -7, 'yyyy-MM-dd')}" % today}, {}),
         "Coaches": act("ListRecords", DV, {"entityName": SETS["srv_teammember"], "$filter": "srv_role eq 'Coach'"}, {})}
    A.update(esc)
    A.update(per_coach)
    return envelope(recurrence("Day", 1, 7, 31), A, [DV, OL])


def plan_flow():
    today = "convertFromUtc(utcNow(), 'Singapore Standard Time')"
    ms = "startOfMonth(%s, 'yyyy-MM-dd')" % today
    me = "addDays(addToTime(startOfMonth(%s), 1, 'Month'), -1, 'yyyy-MM-dd')" % today
    s_ = "items('For_each_score')"
    base = "if(less(formatDateTime(%s?['srv_nextvisitdue'], 'yyyy-MM-dd'), %s), %s, formatDateTime(%s?['srv_nextvisitdue'], 'yyyy-MM-dd'))" % (s_, ms, ms, s_)
    pdate = ("if(equals(dayOfWeek(%s), 6), addDays(%s, 2, 'yyyy-MM-dd'), if(equals(dayOfWeek(%s), 0), addDays(%s, 1, 'yyyy-MM-dd'), %s))"
             % (base, base, base, base, base))
    key = "concat('PL-', %s?['srv_name'], '-', formatDateTime(outputs('Plan_date'), 'yyyyMMdd'))" % s_
    centre = "outputs('Get_plan_centre')?['body']"
    loop = {"For_each_score": {"runAfter": ok("Scores"), "type": "Foreach", "foreach": "@outputs('Scores')?['body/value']",
                               "runtimeConfiguration": {"concurrency": {"repetitions": 5}},
                               "actions": {
                                   "Plan_date": comp("@" + pdate, {}),
                                   "Get_plan_centre": act("GetItem", DV, {"entityName": SETS["srv_centre"], "recordId": "@{%s?['_srv_centre_value']}" % s_}, {}),
                                   "Existing": act("ListRecords", DV, {"entityName": SETS["srv_visitplan"], "$top": 1, "$filter": "srv_name eq '@{%s}'" % key},
                                                   ok("Plan_date")),
                                   "Not_yet": {"runAfter": ok("Existing", "Get_plan_centre"), "type": "If",
                                               "expression": {"and": [{"equals": ["@length(outputs('Existing')?['body/value'])", 0]},
                                                                      {"lessOrEquals": ["@outputs('Plan_date')", "@%s" % me]}]},
                                               "actions": {"Create_plan": act("CreateRecord", DV, dict({
                                                   "entityName": SETS["srv_visitplan"], "item/srv_name": "@{%s}" % key, "item/srv_plannedfor": "@{outputs('Plan_date')}",
                                                   "item/srv_objective": "@{if(equals(%s?['srv_tier'], 'Critical'), 'Issue resolution', 'Routine support')}" % s_,
                                                   "item/srv_source": "Visit priority", "item/srv_tieratplan": "@{%s?['srv_tier']}" % s_, "item/srv_status": "Planned",
                                                   "item/srv_approval": "Proposed"},
                                                   **bind("srv_visitplan", "srv_centre", "srv_centre", "%s?['_srv_centre_value']" % s_),
                                                   **bind("srv_visitplan", "srv_coach", "srv_teammember", "%s?['_srv_coach_value']" % centre)), {})},
                                               "else": {"actions": {}}}}}}
    A = {"Scores": act("ListRecords", DV, {"entityName": SETS["srv_centrescore"], "$orderby": "srv_priority desc",
                                           "$filter": "srv_nextvisitdue le @{%s}" % me}, {})}
    A.update(loop)
    return envelope(recurrence("Month", 1, 6, 13, [1]), A, [DV])


def upsert_flow(name, description, d):
    row = dv.first("workflows", "name eq '%s' and category eq 5" % name.replace("'", "''"), "workflowid,statecode")
    if row:
        wid = row["workflowid"]
        if row.get("statecode") == 1:
            dv.ok(*dv.req("PATCH", "workflows(%s)" % wid, {"statecode": 0, "statuscode": 1})[:2], "deactivate " + name)
        dv.ok(*dv.req("PATCH", "workflows(%s)" % wid, {"clientdata": json.dumps(d), "description": description}, solution=SOL)[:2], "patch " + name)
        how = "updated"
    else:
        st, b, h = dv.req("POST", "workflows", {"name": name, "category": 5, "type": 1, "primaryentity": "none", "statecode": 0,
                                                 "description": description, "clientdata": json.dumps(d)}, solution=SOL)
        dv.ok(st, b, "create " + name)
        wid = dv.entity_id_from(h)
        how = "created"
    st, b, _ = dv.req("PATCH", "workflows(%s)" % wid, {"statecode": 1, "statuscode": 2})
    dv.ok(st, b, "activate " + name)
    dv.log("[%s] flow %s (%s) activated" % (how, name, wid))
    return wid


def names_unique(d):
    seen, dup = set(), []

    def walk(acts):
        for k, v in acts.items():
            (dup.append(k) if k in seen else seen.add(k))
            for sub in ("actions",):
                if isinstance(v.get(sub), dict):
                    walk(v[sub])
            if isinstance(v.get("else"), dict):
                walk(v["else"].get("actions", {}))
    walk(d["properties"]["definition"]["actions"])
    return dup


def main():
    try:
        for c, (logical, display, cid) in CONN.items():
            row = dv.first("connectionreferences", "connectionreferencelogicalname eq '%s'" % logical, "connectionreferenceid")
            if row:
                dv.log("[have] connection reference %s" % logical)
                continue
            st, b, _ = dv.req("POST", "connectionreferences", {"connectionreferencelogicalname": logical, "connectionreferencedisplayname": display,
                                                               "connectorid": "/providers/Microsoft.PowerApps/apis/" + c, "connectionid": cid,
                                                               "description": "SarangRiangVisits"}, solution=SOL)
            dv.ok(st, b, "create connection reference " + logical)
            dv.log("[made] connection reference %s" % logical)
        flows = [("SRV Raise actions from a visit", "a submitted visit raises its actions by Action Rule and emails the principal (demo inbox).", raise_flow()),
                 ("SRV Remind and escalate", "daily; escalates actions not done by due + 7 days and reminds each coach.", remind_flow()),
                 ("SRV Monthly visit plan", "1st of the month; Proposed plans from Centre Score next visit due.", plan_flow())]
        for name, desc, d in flows:
            dup = names_unique(d)
            assert not dup, "duplicate action names in %s: %s" % (name, dup)      # a flow save refuses duplicate action names
            out[name] = upsert_flow(name, desc, d)
        out["verdict"] = "FLOWS_OK"
    except Exception as e:  # noqa: BLE001
        out["verdict"] = "FLOWS_FAILED"
        out["error"] = str(e)[:1500]
        dv.log("ERROR " + str(e)[:1500])
    dv.dump(os.path.join(HERE, "flows_out.json"), out)
    print("VERDICT", out["verdict"])
    sys.exit(0 if out["verdict"].endswith("_OK") else 3)


if __name__ == "__main__":
    main()
