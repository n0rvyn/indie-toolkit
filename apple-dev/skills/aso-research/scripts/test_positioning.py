"""Regression cases for field allocation and catalog evidence."""
import json
from pathlib import Path
import tempfile
import unittest

import positioning as pos


class PositioningTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parent.parent / "references" / "positioning-example.json"
        self.b = json.loads(path.read_text(encoding="utf8"))
        self.v = self.b["alternatives"][0]

    def option(self):
        return pos.analyze(self.b)[0][1]

    def test_title_gain_and_keyword_reallocation(self):
        current, benefit, category, short = pos.analyze(self.b)[0]
        q = "offline hiking maps"
        self.assertEqual(current["queries"][q]["missing"], ["maps"])
        self.assertEqual(benefit["queries"][q]["visibleGap"], [])
        self.assertEqual(benefit["nameDelta"]["gained"], ["hiking", "maps", "offline"])
        self.assertEqual(benefit["keywordChanges"]["removed"], ["offline", "trail"])
        self.assertEqual(short["queries"]["trail planner"]["visibleGap"], ["trail", "planning"])
        self.assertEqual(short["queries"]["trail planner"]["missing"], [])
        self.assertEqual(benefit["queries"]["cycling maps"]["missing"], ["cycling"])
        self.assertIn("contains peer name: Trail Planner", category["warnings"])

    def test_two_pass_and_negative_control(self):
        self.v.update(subtitle="Cycling maps", keywords="trail,planner")
        result = self.option()
        self.assertEqual(result["queries"]["trail planner"]["fixedGap"], ["planning"])
        self.assertEqual(result["queries"]["trail planner"]["missing"], [])
        self.assertIn("excluded intent fully matched: cycling maps", result["warnings"])

    def test_no_automatic_preference_for_long_names(self):
        self.v["name"] = "Pinepath! "
        self.v["subtitle"] = "Plan your hiking routes."
        self.assertTrue(any("same visible" in x for x in self.option()["warnings"]))
        self.assertEqual(self.option()["nameDelta"]["gained"], [])
        self.assertNotIn("score", self.option())

    def test_field_limits_independent(self):
        self.v.update(name="x"*30, subtitle="中"*30, keywords="磁"*33+"a")
        self.assertFalse(self.option()["issues"])
        self.v.update(name="x"*31, subtitle="中"*31, keywords="磁"*34)
        self.assertEqual(len(self.option()["issues"]), 3)
        self.v.update(name="X", subtitle="", keywords="")
        self.assertIn("name below two characters", self.option()["issues"])

    def test_unknown_does_not_become_absent(self):
        self.b["baseline"]["keywords"] = None
        self.assertIsNone(self.option()["keywordsDelta"])
        self.assertNotIn("keywordChanges", self.option())
        self.assertIn("missing across all fields: unknown", pos.render(self.b))

    def test_mixed_scripts_and_boundaries(self):
        self.assertTrue(pos.contains("ＵＳＢ磁盘读写", "usb"))
        self.assertTrue(pos.contains("ＵＳＢ磁盘读写", "读写"))
        self.assertFalse(pos.contains("cart", "art"))
        self.assertFalse(pos.contains("a4", "a"))
        self.assertFalse(pos.contains("planes", "plan"))

    def test_dangerous_claims_and_duplicates(self):
        self.v.update(name="Trail Planner", subtitle="Live traffic",
                      keywords="trail,TRAIL,Navigation,unsupported, satellite")
        o = self.option()
        self.assertIn("same name observed for another app", o["issues"])
        self.assertIn("duplicate keyword: TRAIL", o["issues"])
        self.assertIn("excluded term: live traffic", o["issues"])
        self.assertIn("keyword overlaps visible or reserved text: Navigation", o["warnings"])
        self.assertIn("no keyword evidence: unsupported", o["warnings"])

    def test_no_baseline_only_recommendation(self):
        self.b["alternatives"] = []
        with self.assertRaises(ValueError):
            pos.analyze(self.b)

    def test_comparable_observations(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp)/str(n) for n in range(2)]
            row = dict(platform="ios", store="us", term="trail planner", url="same",
                       control=True, status="ok", positions={"200": 1}, returned=1, matching=1,
                       apps=[dict(id="200", raw=1, position=1, name="Trail Planner")])
            for n, f in enumerate(paths):
                f.write_text(json.dumps(dict(row, utc=str(n))))
            result = pos.render(self.b, paths)
            self.assertIn("absent/1", result)
            self.assertIn("Shared peers in first ten: 200", result)
            self.assertIn("No paired observation", result)
            self.b["store"] = "cn"
            with self.assertRaisesRegex(ValueError, "market"):
                pos.analyze(self.b, paths)
            self.b["store"] = "us"
            paths[1].write_text(json.dumps(dict(row, utc="1", positions={})))
            with self.assertRaisesRegex(ValueError, "control"):
                pos.analyze(self.b, paths)


if __name__ == "__main__":
    unittest.main()
