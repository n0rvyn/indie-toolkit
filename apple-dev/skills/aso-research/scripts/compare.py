"""Compare fresh catalog samples against a manually reviewed set of direct substitutes."""
import argparse
import json
import sys


def load(path):
    rows = {}
    with open(path, encoding="utf8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["status"] != "ok":
                raise ValueError("failed observation: " + row["term"])
            key = (row["store"], row["platform"], row["term"])
            if key in rows:
                raise ValueError("duplicate observation")
            rows[key] = row
    if not rows or not next(iter(rows.values()))["control"]:
        raise ValueError("missing positive control")
    return rows


def compare(first, second, target, peers, depth):
    if first.keys() != second.keys():
        raise ValueError("query sets differ")
    for key, a in first.items():
        b = second[key]
        if a["url"] != b["url"] or a["utc"] == b["utc"]:
            raise ValueError("need independent observations with identical parameters")
        def measure(row):
            apps = row["apps"]
            own = next((x for x in apps if x["id"] == target), {})
            top = apps[:depth]
            return dict(raw=own.get("raw"), position=own.get("position"),
                        returned=row["returned"], matching=row["matching"], depth=len(top),
                        peers=[x["id"] for x in top if x["id"] in peers])
        x, y = measure(a), measure(b)
        yield dict(store=key[0], platform=key[1], term=key[2], first=x, second=y,
                   sharedPeers=sorted(set(x["peers"]) & set(y["peers"])),
                   positionChanged=x["position"] != y["position"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("first")
    p.add_argument("second")
    p.add_argument("target")
    p.add_argument("peers", nargs="+")
    p.add_argument("--depth", type=int, default=10)
    args = p.parse_args()
    if args.depth < 1 or args.target in args.peers:
        p.error("use positive depth and exclude target from peers")
    try:
        results = list(compare(load(args.first), load(args.second),
                               args.target, set(args.peers), args.depth))
    except (KeyError, ValueError, OSError) as exc:
        sys.exit(str(exc))
    for result in results:
        print(json.dumps(result, ensure_ascii=False))
