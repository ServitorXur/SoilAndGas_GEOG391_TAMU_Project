"""Check that the toolbox rules reproduce the project's stored results (needs ArcGIS Pro).

    "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\envs\\arcgispro-py3\\python.exe" tests/check_against_gdb.py <SoilGas_Master.gdb>

Re-scores every soil map unit and re-groups every well from the raw fields, then compares
with the scores, classes and status groups saved in soil_risk and wells_Final.
Exits non-zero on any mismatch.
"""
import collections
import importlib.machinery
import importlib.util
import os
import sys

import arcpy

if len(sys.argv) < 2:
    sys.exit(__doc__)
gdb = sys.argv[1]
path = os.path.join(os.path.dirname(__file__), "..", "scripts", "SoilGasVulnerability.pyt")
loader = importlib.machinery.SourceFileLoader("soilgas", path)
sg = importlib.util.module_from_spec(importlib.util.spec_from_loader("soilgas", loader))
loader.exec_module(sg)

fields = ["Ksat_WA_0_50_cm", "hydgrpdcd", "Sand_WA_0_50_cm", "Clay_WA_0_50_cm", "Dep2AnyRes_DCD", "wtdepannmin",
          "drclassdcd", "s_ksat", "s_hsg", "s_tex", "s_rest", "s_wt", "s_drain", "risk_class", "muname"]
soil_bad = n_soil = 0
for r in arcpy.da.SearchCursor(os.path.join(gdb, "soil_risk"), fields):
    n_soil += 1
    s = [sg.score_ksat(r[0]), sg.score_hsg(r[1]), sg.score_texture(r[2], r[3]), sg.score_restrictive(r[4]),
         sg.score_water_table(r[5]), sg.score_drainage(r[6])]
    val = None if None in s else round(sum(w * x for w, x in zip(sg.WEIGHTS.values(), s)), 3)
    if s != list(r[7:13]) or sg.risk_class(val) != r[13]:
        soil_bad += 1
        print("soil mismatch:", r[14], "rules", s, sg.risk_class(val), "stored", list(r[7:13]), r[13])

well_bad = collections.Counter()
n_wells = 0
for code, group in arcpy.da.SearchCursor(os.path.join(gdb, "wells_Final"), ["SYMNUM", "status_group"]):
    n_wells += 1
    if sg.status_group(code) != group:
        well_bad[(code, group)] += 1

print("soil map units: %d checked, %d mismatches" % (n_soil, soil_bad))
print("wells: %d checked, %d mismatches %s" % (n_wells, sum(well_bad.values()), dict(well_bad) or ""))
sys.exit(1 if soil_bad or well_bad else 0)
