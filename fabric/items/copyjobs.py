"""copyjobs.py - Copy job definitions. cj_in: Dataverse to bronze (dv_srv_*), overwritten each run. cj_out: gold_centrescore_feed
to Dataverse srv_centrescore, upsert on the GUID primary key with the centre lookup mapped by GUID.
"""
CONN = "<your-fabric-dataverse-connection-id>"     # a Dataverse connection made once in Fabric > Manage connections
TABLES = ["srv_teammember", "srv_actionrule", "srv_centre", "srv_visitplan", "srv_visit", "srv_action", "srv_centrescore"]
OUT_COLS = [("srv_centrescoreid", "String", "string", "Guid"), ("srv_name", "String", "string", "String"), ("srv_healthindex", "Double", "double", "Decimal"),
            ("srv_tier", "String", "string", "String"), ("srv_riskscore", "Double", "double", "Decimal"), ("srv_riskband", "String", "string", "String"),
            ("srv_priority", "Double", "double", "Decimal"), ("srv_priorityrank", "Int64", "long", "Int32"), ("srv_dayssincevisit", "Int64", "long", "Int32"),
            ("srv_overdueactions", "Int64", "long", "Int32"), ("srv_nextvisitdue", "DateTime", "timestamp", "DateTime"),
            ("srv_scoredon", "DateTime", "timestamp", "DateTime"), ("srv_reason", "String", "string", "String"), ("srv_centre", "String", "string", "Guid")]


def cj_in(ws, lh):
    acts = [{"id": "44c0a1a1-0000-4000-8000-%012d" % (i + 1),
             "properties": {"source": {"datasetSettings": {"entityName": t}},
                            "destination": {"partitionOption": "None", "writeBehavior": "Overwrite", "datasetSettings": {"table": "dv_" + t},
                                            "applyVOrder": False, "enableTimestampNtz": False}, "enableStaging": False}} for i, t in enumerate(TABLES)]
    return {"properties": {"jobMode": "Batch",
                           "source": {"type": "CommonDataServiceForAppsEntity",
                                      "connectionSettings": {"type": "CommonDataServiceForApps", "externalReferences": {"connection": CONN}}},
                           "destination": {"type": "LakehouseTable", "connectionSettings": {"type": "Lakehouse",
                                           "typeProperties": {"workspaceId": ws, "artifactId": lh, "rootFolder": "Tables"}}},
                           "policy": {"timeout": "0.12:00:00", "retry": 0}}, "activities": acts}


def cj_out(ws, lh):
    maps = [{"source": {"name": n, "type": st, "physicalType": pt}, "destination": {"name": n, "type": dt}} for n, st, pt, dt in OUT_COLS]
    return {"properties": {"jobMode": "Batch",
                           "source": {"type": "LakehouseTable", "connectionSettings": {"type": "Lakehouse",
                                      "typeProperties": {"workspaceId": ws, "artifactId": lh, "rootFolder": "Tables"}}},
                           "destination": {"type": "CommonDataServiceForAppsEntity",
                                           "connectionSettings": {"type": "CommonDataServiceForApps", "externalReferences": {"connection": CONN}}},
                           "policy": {"timeout": "0.12:00:00", "retry": 0}},
            "activities": [{"id": "44c0a1a1-0000-4000-8000-0000000000f1",
                            "properties": {"source": {"datasetSettings": {"table": "gold_centrescore_feed"}, "partitionSettings": {"partitionOption": "None"}},
                                           "destination": {"writeBehavior": "Upsert", "writeBatchSize": 10, "datasetSettings": {"entityName": "srv_centrescore"}},
                                           "enableStaging": False,
                                           "typeConversionSettings": {"typeConversion": {"allowDataTruncation": True, "treatBooleanAsNumber": False}},
                                           "translator": {"type": "TabularTranslator", "mappings": maps}}}]}
