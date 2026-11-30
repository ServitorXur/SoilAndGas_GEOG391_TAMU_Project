"""Unit tests for the toolbox's scoring rules. Plain Python: no ArcGIS Pro needed.

    python -m unittest discover tests
"""
import importlib.machinery
import importlib.util
import os
import sys
import types
import unittest

# the .pyt imports arcpy at the top; the scoring functions never call it, so a stub is enough
sys.modules.setdefault("arcpy", types.ModuleType("arcpy"))
_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "SoilGasVulnerability.pyt")
_loader = importlib.machinery.SourceFileLoader("soilgas", _path)
sg = importlib.util.module_from_spec(importlib.util.spec_from_loader("soilgas", _loader))
_loader.exec_module(sg)


class Scores(unittest.TestCase):
    def test_ksat(self):  # µm/s: > 10 high, 1-10 medium, < 1 low
        self.assertEqual([sg.score_ksat(v) for v in (10.01, 10, 1, 0.99)], [3, 2, 2, 1])

    def test_hydrologic_group(self):  # dual groups use the first letter
        self.assertEqual([sg.score_hsg(v) for v in ("A", "A/D", "B", "C", "D")], [3, 3, 2, 1, 1])

    def test_texture(self):
        self.assertEqual(sg.score_texture(70, 5), 3)
        self.assertEqual(sg.score_texture(40, 35), 1)
        self.assertEqual(sg.score_texture(40, 20), 2)

    def test_restrictive_layer(self):  # none recorded = no barrier
        self.assertEqual([sg.score_restrictive(v) for v in (None, 151, 150, 50, 49)], [3, 3, 2, 2, 1])

    def test_water_table(self):  # none recorded = deep
        self.assertEqual([sg.score_water_table(v) for v in (None, 201, 200, 100, 99)], [1, 1, 2, 2, 3])

    def test_drainage(self):
        self.assertEqual(sg.score_drainage("Excessively drained"), 3)
        self.assertEqual(sg.score_drainage("Somewhat excessively drained"), 3)
        self.assertEqual(sg.score_drainage("Well drained"), 2)
        self.assertEqual(sg.score_drainage("Moderately well drained"), 1)

    def test_missing_values_give_no_score(self):
        self.assertIsNone(sg.score_ksat(None))
        self.assertIsNone(sg.score_hsg(""))
        self.assertIsNone(sg.score_texture(None, 10))
        self.assertIsNone(sg.score_drainage(None))


class Classes(unittest.TestCase):
    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(sum(sg.WEIGHTS.values()), 1.0)

    def test_cutoffs(self):
        self.assertEqual([sg.risk_class(v) for v in (3.0, 2.34, 2.339, 1.67, 1.669, 1.0, None)],
                         ["High", "High", "Medium", "Medium", "Low", "Low", "No data"])

    def test_well_status(self):  # Railroad Commission of Texas SYMNUM codes
        self.assertEqual([sg.status_group(c) for c in (4, "86", 11, 3, 2, 999, None, "x")],
                         ["Active", "Active", "Injection", "Plugged", "Not drilled", "Other", "Other", "Other"])
        groups = [sg.ACTIVE, sg.INJECTION, sg.PLUGGED, sg.NOT_DRILLED]
        self.assertEqual(sum(map(len, groups)), len(set().union(*groups)), "a code is in two groups")


if __name__ == "__main__":
    unittest.main()
