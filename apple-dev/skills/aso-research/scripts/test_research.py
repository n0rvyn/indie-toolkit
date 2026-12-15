import datetime as dt
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import apple_ads as ads
import aso_config as cfg
from keyword_plan import plan, size


class Research(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1] / "references"
        self.b, self.l = [json.loads((root / (s+"-example.json")).read_text())
                          for s in ("positioning","keyword")]
        self.args = ("token","1","US","TRAVEL",dt.date(2025,1,12),["trail routes"])
        self.row = dict(countryOrRegion="US",genre="TRAVEL",week="2025-01-12",
                        searchTerm="control",searchPopularity1to100=72)

    def test_cost(self):
        self.assertEqual(size(["硬盘","x"*93]),100)
        self.assertEqual(size(["硬盘","x"*94]),101)

    def test_bundles(self):
        o = plan(self.b,self.l)["options"]
        self.assertIn("offline hiking maps",o["current"]["support"]["queries"])
        self.assertIn("offline hiking maps",o["benefit"]["visibleOnly"])
        self.assertEqual(o["benefit"]["expanded"]["csv"],"routes,planner")
        self.assertEqual(o["current"]["steps"][0]["cost"],len("offline,trail,maps"))

    def test_baseline_normalization_preserves_bytes(self):
        for token, count in (("Trail", 13), ("Ｔrail", 15)):
            self.b["baseline"]["keywords"] = token + ",offline"
            current = plan(self.b, self.l)["options"]["current"]
            self.assertEqual(current["input"]["queries"], ["trail routes"])
            self.assertEqual(current["input"]["csv"], token + ",offline")
            self.assertEqual(current["input"]["bytes"], count)
            self.assertEqual(current["removed"], [])

    def test_trade(self):
        for row in self.l["pool"]:
            if row["word"] in ("routes","planner"):
                row["family"] = "route"
        self.assertTrue(plan(self.b,self.l)["options"]["short"]["swaps"])

    def test_rejection(self):
        self.l["priorRejected"]["planner"] = "wrong audience"
        with self.assertRaisesRegex(KeyError,"newEvidence"):
            plan(self.b,self.l)

    def test_no_recycling(self):
        self.l["pool"] = self.l["pool"][:4]
        self.l["priorRejected"] = {}
        with self.assertRaisesRegex(ValueError,"expand"):
            plan(self.b,self.l)

    def test_missing_control(self):
        with patch.object(ads,"query",side_effect=[{"result":{"rows":x}} for x in [[self.row],[]]]):
            with self.assertRaisesRegex(RuntimeError,"control"):
                ads.snapshot(*self.args)

    def test_stop_after_denial_or_rate_limit(self):
        rows = {"result": {"rows": [self.row]}}
        for code in (401, 403, 429, 500):
            for roots in (["first", "second"], []):
                with self.subTest(code=code, roots=roots), patch.object(ads.request, "build_opener") as opener:
                    request = opener.return_value.open
                    failure = ads.error.HTTPError("https://example.invalid", code, "", {}, None)
                    def response():
                        return BytesIO(json.dumps(rows).encode())
                    empty = b'{"result":[]}'
                    remaining = [response(), BytesIO(empty)] if roots else []
                    request.side_effect = [response(), response(), failure, *remaining, BytesIO(empty)]
                    result = ads.snapshot(*self.args, roots=roots, phrases=True, app=100)
                    key = "root first" if roots else "phrases"
                    self.assertEqual(result["errors"][key], f"HTTP {code}")
                    self.assertIn("trail routes", result["exact"])
                    if code == 500:
                        self.assertGreater(request.call_count, 3)
                    else:
                        self.assertEqual(request.call_count, 3)

    def test_absent(self):
        with patch.object(ads,"query",return_value={"result":{"rows":[self.row]}}), patch.object(ads,"send",return_value={"result":[]}):
            snap = ads.snapshot(*self.args,app=100)
        self.assertIsNone(snap["exact"]["trail routes"])
        self.assertIn("not observed",snap["keywords"])
        evidence = plan(self.b,self.l,snapshots=[snap])["evidence"]
        self.assertEqual(list(evidence["trail routes"]["demand"].values()),[None])
        snap["country"]="CN"
        with self.assertRaises(ValueError):
            plan(self.b,self.l,snapshots=[snap])

    def test_config(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {}, clear=True):
            p = Path(d)/"settings.json"
            cfg.save({"ads_dir":d},p)
            self.assertEqual(p.stat().st_mode & 0o777,0o600)
            with self.assertRaises(FileExistsError):
                cfg.save({"ads_dir":d},p)
            os.environ["APPLE_ADS_KEY_DIR"]="override"
            cfg.configure("ads",p)
            self.assertEqual(os.environ["APPLE_ADS_KEY_DIR"],"override")
            with self.assertRaises(ValueError):
                cfg.save({"token":"secret"},p)

    def test_bundle_limit_and_reason(self):
        for n in (93,94):
            self.setUp()
            for row in self.l["pool"]:
                row["status"] = "reject"
            self.l["searches"] = []
            for word in ["硬盘","x"*n]:
                self.l["pool"].append(dict(word=word,status="support",reason="synthetic",
                                            proof="fixture",languageSource="fixture"))
                self.l["searches"].append(dict(term=word,intent="primary",words=[word],source="fixture"))
            o=plan(self.b,self.l)["options"]["current"]
            if n == 93:
                self.assertEqual(o["support"]["bytes"],100)
            else:
                self.assertEqual(o["omitted"]["x"*n]["reason"],["bundle over budget (bytes: 1)"])

    def test_account_boundary(self):
        acls = [{"adAccount":{"orgId":i,"id":i}} for i in (1,2)]
        with patch.object(ads,"query",return_value={"result":{"acls":acls}}), patch.dict(os.environ,{},clear=True):
            with self.assertRaises(RuntimeError):
                ads.account_id("token")
            os.environ["APPLE_ADS_ACCOUNT_ID"]="2"
            self.assertEqual(ads.account_id("token"),"2")
