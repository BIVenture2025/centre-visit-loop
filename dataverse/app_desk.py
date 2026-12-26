"""app_desk.py - model-driven app 'Visit Desk' for regional leads and head office, by Web API.

 1. Control class ids read from forms already in the environment; a type with no class id found is left off the forms and reported.
 2. Each table's main form: every schema column (image columns excepted) added to the first section, in schema order.
 3. Each table's default view: the key plus up to six columns; three working views: Overdue actions, Actions awaiting check,
    Proposed visit plans (the lead approves them by bulk edit).
 4. Sitemap srv_VisitDesk, app module srv_VisitDesk; AddAppComponents, ValidateApp, PublishXml.
    python app_desk.py
"""
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dv  # noqa: E402
import schema as SC  # noqa: E402

SOL = SC.SOLUTION
CTRL = re.compile(r"<control\b[^>]*>")
ATTR = re.compile(r'(\w+)="([^"]*)"')
KIND = {"String": "str", "Decimal": "dec", "DateTime": "date", "Integer": "int", "Lookup": "lookup", "Memo": "memo"}
WANT = {"str", "dec", "date", "int", "lookup", "memo"}
FORM_KIND = {"str": "str", "dec": "dec", "date": "date", "dt": "date", "int": "int", "lookup": "lookup", "memo": "memo"}
AREAS = [("work", "Visit work", [("Actions and plans", ["srv_action", "srv_visitplan"]), ("Visits", ["srv_visit", "srv_centrescore"])]),
         ("reference", "Reference", [("Centres and team", ["srv_centre", "srv_teammember", "srv_actionrule"])])]
VIEWS = [  # (table, name, filter fetch xml, columns)
    ("srv_action", "Overdue actions", '<filter type="and"><condition attribute="srv_status" operator="eq" value="Open" /><condition attribute="srv_dueon" operator="olderthan-x-days" value="1" /></filter>',
     ["srv_name", "srv_centre", "srv_finding", "srv_dueon", "srv_ownerrole", "srv_assignedto", "srv_escalated", "srv_escalatedto"]),
    ("srv_action", "Actions awaiting check", '<filter type="and"><condition attribute="srv_status" operator="eq" value="Awaiting check" /></filter>',
     ["srv_name", "srv_centre", "srv_finding", "srv_doneon", "srv_assignedto"]),
    ("srv_action", "Open actions", '<filter type="and"><condition attribute="srv_status" operator="eq" value="Open" /></filter>',
     ["srv_name", "srv_centre", "srv_finding", "srv_dueon", "srv_ownerrole", "srv_assignedto", "srv_escalated"]),
    ("srv_action", "Escalated actions", '<filter type="and"><condition attribute="srv_escalated" operator="eq" value="Yes" /><condition attribute="srv_status" operator="ne" value="Fixed" /></filter>',
     ["srv_name", "srv_centre", "srv_finding", "srv_dueon", "srv_escalatedon", "srv_escalatedto", "srv_assignedto"]),
    ("srv_visitplan", "Proposed visit plans", '<filter type="and"><condition attribute="srv_approval" operator="eq" value="Proposed" /></filter>',
     ["srv_name", "srv_centre", "srv_coach", "srv_plannedfor", "srv_objective", "srv_tieratplan", "srv_approval"]),
]
out = {"steps": dv.LOG}


def classids():
    found = {}
    for e in ("account", "contact", "opportunity", "incident", "lead", "product", "invoice", "opportunityproduct", "quotedetail", "salesorderdetail",
              "invoicedetail", "goal"):
        st, b, _ = dv.req("GET", "EntityDefinitions(LogicalName='%s')/Attributes?$select=LogicalName,AttributeType" % e)
        if st != 200:
            continue
        kind = {a["LogicalName"]: KIND.get(a["AttributeType"]) for a in b.get("value", [])}
        for f in dv.get_all("systemforms", "formxml", "objecttypecode eq '%s' and type eq 2" % e, 5):
            for m in CTRL.finditer(f["formxml"]):
                at = dict(ATTR.findall(m.group(0)))
                k = kind.get(at.get("datafieldname", ""))
                if k and k not in found and at.get("classid"):
                    found[k] = at["classid"]
        if WANT <= set(found):
            break
    return found


def view(table, name, flt, cols):
    meta_pk = table + "id"
    fetch = ('<fetch version="1.0" mapping="logical"><entity name="%s"><attribute name="%s" />%s%s<order attribute="srv_name" descending="false" /></entity></fetch>'
             % (table, meta_pk, "".join('<attribute name="%s" />' % c for c in cols), flt))
    layout = ('<grid name="resultset" object="%d" jump="srv_name" select="1" icon="1" preview="1"><row name="result" id="%s">%s</row></grid>'
              % (otc(table), meta_pk, "".join('<cell name="%s" width="140" />' % c for c in cols)))
    row = dv.first("savedqueries", "returnedtypecode eq '%s' and name eq '%s'" % (table, name), "savedqueryid")
    body = {"name": name, "returnedtypecode": table, "querytype": 0, "fetchxml": fetch, "layoutxml": layout, "description": "working view."}
    if row:
        dv.ok(*dv.req("PATCH", "savedqueries(%s)" % row["savedqueryid"], body, solution=SOL)[:2], "view " + name)
        return "updated"
    dv.ok(*dv.req("POST", "savedqueries", body, solution=SOL)[:2], "view " + name)
    return "created"


_OTC = {}


def otc(table):
    if table not in _OTC:
        _OTC[table] = dv.req("GET", "EntityDefinitions(LogicalName='%s')?$select=ObjectTypeCode" % table)[1]["ObjectTypeCode"]
    return _OTC[table]


try:
    cids = classids()
    out["classids"], out["no_classid"] = cids, sorted(WANT - set(cids))
    forms_done, views_done = 0, 0
    for t in SC.T:
        lg = t["name"].lower()
        cols = [c for c in t["cols"] if c[2] != "image"]
        form = dv.first("systemforms", "objecttypecode eq '%s' and type eq 2" % lg, "formid,name,formxml")
        if form:
            fx, added = form["formxml"], []
            for sn, text, kind, _ in cols:
                col, fk = sn.lower(), FORM_KIND.get(kind)
                if 'datafieldname="%s"' % col in fx or fk not in cids:
                    continue
                cell = ('<row><cell id="{%s}" showlabel="true" locklevel="0"><labels><label description="%s" languagecode="1033" /></labels>'
                        '<control id="%s" classid="%s" datafieldname="%s" disabled="false" /></cell></row>') % (uuid.uuid4(), text, col, cids[fk], col)
                fx = fx.replace("</rows>", cell + "</rows>", 1)
                added.append(col)
            if added:
                dv.ok(*dv.req("PATCH", "systemforms(%s)" % form["formid"], {"formxml": fx}, solution=SOL)[:2], "form " + lg)
                forms_done += 1
        dview = dv.first("savedqueries", "returnedtypecode eq '%s' and querytype eq 0 and isdefault eq true" % lg, "savedqueryid,layoutxml,fetchxml")
        if dview:
            lx, fq, vadd = dview["layoutxml"], dview["fetchxml"], []
            for sn, text, kind, _ in [c for c in cols if c[2] in ("str", "dec", "date", "lookup", "int")][:6]:
                col = sn.lower()
                if 'name="%s"' % col in lx:
                    continue
                lx = lx.replace("</row>", '<cell name="%s" width="130" /></row>' % col, 1)
                fq = fq.replace("</entity>", '<attribute name="%s" /></entity>' % col, 1)
                vadd.append(col)
            if vadd:
                dv.ok(*dv.req("PATCH", "savedqueries(%s)" % dview["savedqueryid"], {"layoutxml": lx, "fetchxml": fq}, solution=SOL)[:2], "view " + lg)
                views_done += 1
    out["forms_changed"], out["default_views_changed"] = forms_done, views_done
    out["working_views"] = {name: view(t, name, f, c) for t, name, f, c in VIEWS}
    sm = ['<SiteMap IntroducedVersion="7.0.0.0">']
    for aid, at, groups in AREAS:
        sm.append('<Area Id="srv_area_%s" ShowGroups="true" Title="%s"><Titles><Title LCID="1033" Title="%s" /></Titles>' % (aid, at, at))
        for gi, (gt, ents) in enumerate(groups):
            sm.append('<Group Id="srv_grp_%s_%d" Title="%s"><Titles><Title LCID="1033" Title="%s" /></Titles>' % (aid, gi, gt, gt))
            sm += ['<SubArea Id="srv_sub_%s" Entity="%s" />' % (e, e) for e in ents]
            sm.append("</Group>")
        sm.append("</Area>")
    sm.append("</SiteMap>")
    smx = "".join(sm)
    row = dv.first("sitemaps", "sitemapnameunique eq 'srv_VisitDesk'", "sitemapid")
    if row:
        sm_id = row["sitemapid"]
        dv.ok(*dv.req("PATCH", "sitemaps(%s)" % sm_id, {"sitemapxml": smx}, solution=SOL)[:2], "sitemap")
    else:
        st, b, h = dv.req("POST", "sitemaps", {"sitemapname": "Visit Desk", "sitemapnameunique": "srv_VisitDesk", "sitemapxml": smx, "isappaware": True},
                          solution=SOL)
        dv.ok(st, b, "create sitemap")
        sm_id = dv.entity_id_from(h)
    app = dv.first("appmodules", "uniquename eq 'srv_VisitDesk'", "appmoduleid")
    if app:
        app_id = app["appmoduleid"]
    else:
        st, b, h = dv.req("POST", "appmodules", {"name": "Visit Desk", "uniquename": "srv_VisitDesk",
                                                 "description": "Sarang Riang Visit Desk for regional leads and head office (fictional company, synthetic data): "
                                                                "actions, visit plans, visits and centre scores.",
                                                 "webresourceid": "953b9fac-1e5e-e611-80d6-00155ded156f", "clienttype": 4}, solution=SOL)
        dv.ok(st, b, "create app module")
        app_id = dv.entity_id_from(h)
    comps = [{"@odata.type": "Microsoft.Dynamics.CRM.sitemap", "sitemapid": sm_id}]
    ents = [e for _, _, g in AREAS for _, es in g for e in es]
    for e in ents:
        meta = dv.req("GET", "EntityDefinitions(LogicalName='%s')?$select=MetadataId" % e)[1]["MetadataId"]
        comps.append({"@odata.type": "Microsoft.Dynamics.CRM.entity", "entityid": meta})
    dv.ok(*dv.req("POST", "AddAppComponents", {"AppId": app_id, "Components": comps})[:2], "AddAppComponents")
    st, b, _ = dv.req("GET", "ValidateApp(AppModuleId=%s)" % app_id)
    out["validate"] = b.get("AppValidationResponse", b) if isinstance(b, dict) else b
    px = ("<importexportxml><entities>%s</entities><appmodules><appmodule>%s</appmodule></appmodules><sitemaps><sitemap>%s</sitemap></sitemaps>"
          "</importexportxml>") % ("".join("<entity>%s</entity>" % e for e in ents), app_id, sm_id)
    dv.ok(*dv.req("POST", "PublishXml", {"ParameterXml": px})[:2], "PublishXml")
    out["app_id"], out["tables"] = app_id, len(ents)
    out["app_url"] = dv.ORG + "/main.aspx?appid=" + app_id
    dv.log("APP %s (%d tables)" % (out["app_url"], len(ents)))
    out["verdict"] = "APP_DESK_OK"
except Exception as e:  # noqa: BLE001
    out["verdict"] = "APP_DESK_FAILED"
    out["error"] = str(e)[:1500]
    dv.log("ERROR " + str(e)[:1500])
dv.dump(os.path.join(HERE, "app_desk_out.json"), out)
print("VERDICT", out["verdict"])
sys.exit(0 if out["verdict"].endswith("_OK") else 3)
