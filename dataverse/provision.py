"""provision.py - create the publisher, solution, tables, columns, lookups and alternate keys (idempotent; reads before it writes).

    python provision.py [all|tables|lookups|keys]
Writes provision_out.json and schema_nav.json (entity set names and lookup navigation names read back from metadata).
Probe P2 of the brief is this script's first run: solution, tables and one read-back.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dv  # noqa: E402
import schema as SC  # noqa: E402

RL = {"Value": "None", "CanBeChanged": True, "ManagedPropertyLogicalName": "canmodifyrequirementlevelsettings"}


def attr(col):
    sn, label, kind, arg = col
    base = {"SchemaName": sn, "DisplayName": dv.label(label), "Description": dv.label(label), "RequiredLevel": RL}
    if kind == "str":
        return dict(base, **{"@odata.type": "Microsoft.Dynamics.CRM.StringAttributeMetadata", "MaxLength": arg, "FormatName": {"Value": "Text"}})
    if kind == "memo":
        return dict(base, **{"@odata.type": "Microsoft.Dynamics.CRM.MemoAttributeMetadata", "MaxLength": arg, "Format": "TextArea"})
    if kind == "dec":
        return dict(base, **{"@odata.type": "Microsoft.Dynamics.CRM.DecimalAttributeMetadata", "Precision": arg,
                             "MinValue": -100000000000, "MaxValue": 100000000000})
    if kind == "int":
        return dict(base, **{"@odata.type": "Microsoft.Dynamics.CRM.IntegerAttributeMetadata", "Format": "None",
                             "MinValue": -2147483648, "MaxValue": 2147483647})
    if kind == "date":
        return dict(base, **{"@odata.type": "Microsoft.Dynamics.CRM.DateTimeAttributeMetadata", "Format": "DateOnly",
                             "DateTimeBehavior": {"Value": "DateOnly"}})
    if kind == "dt":
        return dict(base, **{"@odata.type": "Microsoft.Dynamics.CRM.DateTimeAttributeMetadata", "Format": "DateAndTime",
                             "DateTimeBehavior": {"Value": "TimeZoneIndependent"}})
    if kind == "image":
        return dict(base, **{"@odata.type": "Microsoft.Dynamics.CRM.ImageAttributeMetadata", "CanStoreFullImage": True,
                             "IsPrimaryImage": False, "MaxSizeInKB": 10240})
    raise ValueError(kind)


def part_solution():
    pub = dv.ensure_publisher(*SC.PUBLISHER[:3], SC.PUBLISHER[3])
    dv.ensure_solution(SC.SOLUTION, SC.SOLUTION_LABEL, pub, "Centre Visit Loop: visit plans, surveys, actions, centre scores (fictional, synthetic).")


def part_tables():
    for t in SC.T:
        lg = t["name"].lower()
        dv.ensure_table(t["name"], t["label"], t["plural"], "srv_Name", "Name", "%s (Sarang Riang, fictional; synthetic data)." % t["label"],
                        SC.SOLUTION, 120)
        have = {a["LogicalName"] for a in dv.req("GET", "EntityDefinitions(LogicalName='%s')/Attributes?$select=LogicalName" % lg)[1]["value"]}
        for c in t["cols"]:
            if c[2] == "lookup" or c[0].lower() in have:
                continue
            for attempt in range(4):                         # SQL 10936 (database request limit) is transient: wait and try again
                st, b, _ = dv.req("POST", "EntityDefinitions(LogicalName='%s')/Attributes" % lg, attr(c), solution=SC.SOLUTION)
                if st == 500 and "10936" in str(b) and attempt < 3:
                    dv.log("RETRY column %s.%s after SQL 10936" % (lg, c[0]))
                    time.sleep(30 * (attempt + 1))
                    if dv.req("GET", "EntityDefinitions(LogicalName='%s')/Attributes(LogicalName='%s')?$select=LogicalName" % (lg, c[0].lower()))[0] == 200:
                        st = 200
                        break
                    continue
                break
            if st == 400 and "already exists" in str(b):          # created by an earlier call that reported an error; metadata list lagged
                dv.log("[have] column %s.%s (already exists)" % (lg, c[0].lower()))
                continue
            dv.ok(st, b, "column %s.%s" % (lg, c[0]))
            dv.log("[made] column %s.%s" % (lg, c[0].lower()))


def part_lookups():
    nav = {}
    for t in SC.T:
        lg = t["name"].lower()
        existing = {r["ReferencingAttribute"] for r in dv.req("GET", "EntityDefinitions(LogicalName='%s')/ManyToOneRelationships"
                    "?$select=ReferencingAttribute" % lg)[1]["value"]}
        for c in t["cols"]:
            if c[2] != "lookup" or c[0].lower() in existing:
                continue
            att, target = c[0].lower(), c[3]
            rel = {"@odata.type": "Microsoft.Dynamics.CRM.OneToManyRelationshipMetadata",
                   "SchemaName": "%s_%s_%s" % (target, lg.replace("srv_", ""), att.replace("srv_", "")),
                   "ReferencedEntity": target, "ReferencedAttribute": target + "id", "ReferencingEntity": lg,
                   "CascadeConfiguration": {"Assign": "NoCascade", "Delete": "RemoveLink", "Merge": "NoCascade", "Reparent": "NoCascade",
                                            "Share": "NoCascade", "Unshare": "NoCascade", "RollupView": "NoCascade"},
                   "AssociatedMenuConfiguration": {"Behavior": "UseCollectionName", "Group": "Details", "Label": dv.label(t["plural"]), "Order": 10000},
                   "Lookup": {"@odata.type": "Microsoft.Dynamics.CRM.LookupAttributeMetadata", "AttributeType": "Lookup",
                              "AttributeTypeName": {"Value": "LookupType"}, "SchemaName": c[0], "DisplayName": dv.label(c[1]),
                              "Description": dv.label(c[1]), "RequiredLevel": RL}}
            st, b, _ = dv.req("POST", "RelationshipDefinitions", rel, solution=SC.SOLUTION)
            dv.ok(st, b, "lookup %s.%s -> %s" % (lg, att, target))
            dv.log("[made] lookup %s.%s -> %s" % (lg, att, target))
        for r in dv.req("GET", "EntityDefinitions(LogicalName='%s')/ManyToOneRelationships"
                        "?$select=ReferencingAttribute,ReferencedEntity,ReferencingEntityNavigationPropertyName" % lg)[1]["value"]:
            if r["ReferencingAttribute"].startswith("srv_"):
                nav.setdefault(lg, {})[r["ReferencingAttribute"]] = {"nav": r["ReferencingEntityNavigationPropertyName"], "target": r["ReferencedEntity"]}
    sets = {t["name"].lower(): dv.req("GET", "EntityDefinitions(LogicalName='%s')?$select=EntitySetName" % t["name"].lower())[1]["EntitySetName"]
            for t in SC.T}
    dv.dump(os.path.join(HERE, SC.NAV_FILE), {"nav": nav, "sets": sets})
    dv.log("%s: %d tables with lookups, %d entity sets" % (SC.NAV_FILE, len(nav), len(sets)))


def part_keys():
    for lg, (schema, text, attrs) in SC.KEYS.items():
        dv.ensure_key(lg, schema, text, attrs, SC.SOLUTION)
    t0 = time.time()
    while True:
        status = {}
        for lg in SC.KEYS:
            ks = dv.req("GET", "EntityDefinitions(LogicalName='%s')/Keys?$select=LogicalName,EntityKeyIndexStatus" % lg)[1]["value"]
            status.update({k["LogicalName"]: k["EntityKeyIndexStatus"] for k in ks})
        pending = [k for k, v in status.items() if v != "Active"]
        if not pending or time.time() - t0 > 900:
            break
        time.sleep(20)
    dv.log("keys: %s" % json.dumps(status))
    if pending:
        raise RuntimeError("keys not Active after 15 min: %s" % pending)


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    t0 = time.time()
    try:
        if part in ("all", "tables"):
            part_solution()
            part_tables()
        if part in ("all", "lookups"):
            part_lookups()
        if part in ("all", "keys"):
            part_keys()
        if part in ("all", "publish"):
            dv.publish_all()
        verdict = "PROVISION_OK"
    except Exception as e:  # noqa: BLE001
        dv.log("ERROR %s" % e)
        verdict = "PROVISION_FAILED"
    dv.dump(os.path.join(HERE, "provision_out.json"), {"part": part, "seconds": round(time.time() - t0), "verdict": verdict, "log": dv.LOG[-200:]})
    print("VERDICT", verdict)
    sys.exit(0 if verdict == "PROVISION_OK" else 3)
