import contextlib
import io
import json
import plistlib
import subprocess
import unittest
from unittest.mock import patch
import aso
import catalog
import market
import compare


class Evidence(unittest.TestCase):
    def response(self, rows):
        return subprocess.CompletedProcess([], 0, json.dumps(dict(results=rows, resultCount=len(rows))))

    @patch("subprocess.run")
    def test_mixed(self, run):
        rows = [dict(trackId=i, trackName=str(i), kind=k)
                for i, k in enumerate(["software", "mac-software", "mac-software"], 1)]
        run.return_value = self.response(rows)
        r = catalog.observe("cn", "mac", "挂载 ext4", [1, 2, 3], 50)
        self.assertEqual(r["positions"], {"1": None, "2": 1, "3": 2})
        self.assertEqual(r["apps"][0]["raw"], 2)
        self.assertIn("entity=macSoftware", r["url"])
        self.assertEqual(catalog.observe("us", "ios", "x", [1], 50)["matching"], 1)
        with patch.object(aso, "details", return_value=None):
            self.assertEqual(aso.live(track_id=3, entity="macSoftware")["trackId"], 3)
            self.assertIsNone(aso.live(track_id=1, entity="macSoftware"))

    @patch("subprocess.run")
    def test_zero_vs_failure(self, run):
        run.return_value = self.response([])
        self.assertEqual(catalog.observe("us", "mac", "x", [], 50)["matching"], 0)
        for rows in [[{}], [dict(kind="software")]]:
            run.return_value = self.response(rows)
            self.assertEqual(catalog.observe("us", "mac", "x", [], 50)["status"], "failed")
        run.side_effect = subprocess.CalledProcessError(22, "curl")
        self.assertNotIn("positions", catalog.observe("us", "mac", "x", [], 50))

    @patch("subprocess.run")
    def test_stop_on_wrong_id(self, run):
        run.return_value = self.response([dict(trackId=1, trackName="a", kind="mac-software")])
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(catalog.main(["mac","us","--control","x","2","y"]), 2)
        self.assertEqual(run.call_count, 1)

    @patch.object(aso, "_get")
    def test_mobile_schema(self, fetch):
        fetch.return_value = "{}"
        self.assertIsNone(aso.search("x", "us"))
        fetch.return_value = "<html/>"
        self.assertIsNone(aso.hints("x", "us"))
        fetch.return_value = plistlib.dumps({"hints":[{"term":"a & b"}]}).decode()
        self.assertEqual(aso.hints("x", "us"), ["a & b"])
        fetch.return_value = plistlib.dumps({"hints":[]}).decode()
        self.assertEqual(aso.hints("x", "us"), [])

    @patch.object(market, "fetch")
    def test_single_review_and_failure(self, fetch):
        listing = {"results": [{"kind": "mac-software", "trackId": 2}]}
        item = {"author": "private", "content": {"label": "hello"}, "im:rating": {"label": "4"}}
        for entries in [item, [item]]:
            fetch.side_effect = [listing, {"feed": {"id": "x", "entry": entries}}]
            r = market.profile("us", "mac", 2)
            self.assertEqual(r["reviews"][0]["content"], "hello")
            self.assertNotIn("author", r["reviews"][0])
        fetch.side_effect = [listing, {"feed": {"id": "x", "entry": "bad"}}]
        self.assertEqual(market.profile("us", "mac", 2)["reviewStatus"], "unavailable")

    def test_comparable_samples(self):
        k = ("us", "mac", "abc")
        row = dict(utc="1", url="same", returned=3, matching=2,
                   apps=[dict(id="1", raw=2, position=1), dict(id="2", raw=3, position=2)])
        def run(b):
            return list(compare.compare({k: row}, {k: b}, "2", {"1"}, 10))[0]
        with self.assertRaises(ValueError):
            run(row)
        with self.assertRaises(ValueError):
            run(dict(row, utc="2", url="other"))
        result = run(dict(row, utc="2", apps=row["apps"][:1], matching=1))
        self.assertTrue(result["positionChanged"])
        self.assertEqual(result["sharedPeers"], ["1"])
        self.assertIsNone(result["second"]["position"])

    def test_limits(self):
        self.assertTrue(aso.check("keywords", "磁"*33+"a")["ok"])
        self.assertFalse(aso.check("keywords", "磁"*34)["ok"])
        self.assertFalse(aso.check("whatsNew", "a"*4001)["ok"])


if __name__ == "__main__":
    unittest.main()
