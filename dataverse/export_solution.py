"""export_solution.py - export the solution SarangRiangVisits from your own environment, unmanaged and managed. Read-only on the tenant.

    python export_solution.py      writes packages/<Solution>_<version>[_managed].zip

The exported zip is a build output and is not in this repository: a canvas app package carries the address of the environment it came from,
and two flows carry the demo inbox. Keep your own export private, or import it into a clean environment and export it again from there.
"""
import base64
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dv  # noqa: E402

SOLUTION = "SarangRiangVisits"
PKG = os.path.join(HERE, "..", "packages")

row = dv.first("solutions", "uniquename eq '%s'" % SOLUTION, "version,solutionid")
if not row:
    sys.exit("solution %s not found: run provision.py, flows.py, app_desk.py and roles_solution.py first" % SOLUTION)
os.makedirs(PKG, exist_ok=True)
for managed in (False, True):
    st, b, _ = dv.req("POST", "ExportSolution", {"SolutionName": SOLUTION, "Managed": managed})
    dv.ok(st, b, "ExportSolution %s managed=%s" % (SOLUTION, managed))
    data = base64.b64decode(b["ExportSolutionFile"])
    path = os.path.join(PKG, "%s_%s%s.zip" % (SOLUTION, row["version"].replace(".", "_"), "_managed" if managed else ""))
    with open(path, "wb") as f:
        f.write(data)
    print("wrote", os.path.basename(path), len(data), "bytes")
