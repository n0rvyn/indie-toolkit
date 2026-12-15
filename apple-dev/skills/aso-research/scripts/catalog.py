"""Fresh Apple catalog observations. Positions describe one response only."""
import argparse
import datetime
import json
import subprocess
import sys
import time
import urllib.parse

KINDS = {"mac": ("macSoftware", "mac-software"), "ios": ("software", "software")}


def observe(store, platform, term, watch, limit):
    entity, kind = KINDS[platform]
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
        dict(term=term, country=store, entity=entity, limit=limit))
    row = dict(store=store, platform=platform, term=term, url=url,
               utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    try:
        raw = subprocess.run(["curl", "-fsSL", "--max-time", "20", url],
                             check=True, capture_output=True)
        response = json.loads(raw.stdout)
        items = response["results"]
        if not isinstance(items, list) or len(items) != response["resultCount"]:
            raise ValueError("unexpected catalog shape")
        selected = []
        for i, item in enumerate(items, 1):
            if not isinstance(item, dict) or not item.get("kind"):
                raise ValueError("missing kind")
            if item["kind"] == kind:
                if not item.get("trackId") or not item.get("trackName"):
                    raise ValueError("incomplete app identity")
                selected.append(dict(id=str(item["trackId"]), name=item["trackName"],
                                     raw=i, position=len(selected)+1))
        if items and not selected:
            raise ValueError("no matching platform in nonempty response")
        positions = {x["id"]: x["position"] for x in reversed(selected)}
        row.update(status="ok", returned=len(items), matching=len(selected),
                   positions={str(n): positions.get(str(n)) for n in watch}, apps=selected)
    except (ValueError, KeyError, TypeError, subprocess.SubprocessError, OSError) as exc:
        row.update(status="failed", error=str(exc))
    return row


def main(args):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=KINDS)
    parser.add_argument("store")
    parser.add_argument("--control", nargs=2, required=True, metavar=("TERM", "KNOWN_ID"))
    parser.add_argument("--watch", action="append", default=[])
    parser.add_argument("--limit", type=int, choices=range(1, 201), default=50, metavar="1..200")
    parser.add_argument("terms", nargs="+")
    opts = parser.parse_args(args)
    control, known = opts.control
    watch = list(dict.fromkeys([known] + opts.watch))
    failed = False
    for i, term in enumerate(dict.fromkeys([control] + opts.terms)):
        if i:
            time.sleep(3.1)
        row = observe(opts.store, opts.platform, term, watch, opts.limit)
        row["control"] = i == 0
        if i == 0 and not row.get("positions", {}).get(known):
            print("Control failed for " + known, file=sys.stderr)
            row["status"] = "control_failed"
        print(json.dumps(row, ensure_ascii=False), flush=True)
        if row["status"] == "control_failed":
            return 2
        failed |= row["status"] != "ok"
    return 2 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
