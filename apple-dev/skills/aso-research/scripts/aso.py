#!/usr/bin/env python3
"""App Store real-data puller for ASO research.

Only returns data actually pulled from Apple's endpoints. No estimates, no
search-volume or difficulty scores — those require a paid panel this has no
access to, and inventing them makes users act on fiction.

Endpoint details and gotchas: ../references/appstore-data-apis.md

Library use:
    import aso
    aso.live(bundle_id="com.example.App", store="cn")
    aso.search("garmin", "cn")             # ranked results
    aso.hydrate(r, "cn", limit=25)         # <-- names past rank 8; see below
    aso.details("6760798981", "cn")        # authoritative name + subtitle
    aso.hints("garmin", "us")              # Apple autocomplete
    aso.rank_of("6760798981", aso.search("garmin", "cn"))

CLI use:
    python3 aso.py live com.example.App cn [--platform mac|ios]
    python3 catalog.py mac us --control TERM KNOWN_ID --watch TARGET_ID TERM ...
    python3 aso.py search 佳明 cn --id 6760798981
    python3 aso.py details 6760798981 cn
    python3 aso.py hints garmin us
    python3 aso.py matrix 6760798981 cn 佳明 佳明同步 活动同步
    python3 aso.py check name "佳同步 - 国区国际版活动记录互传"

Two things that bite anyone using the library directly rather than the CLI:

  1. `search()` returns the full ranked list, but Apple only hydrates the
     FIRST 8 entries — ranks 9+ come back with name/subtitle/artist empty
     and `hydrated: False`. That is the endpoint, not a bug. Call
     `hydrate(results, store, limit=N)` to fill the rest via viewSoftware.
     The CLI's `search` does this for you (ASO_TOP, default 25); the library
     does not.
  2. Responses are cached to ./cache with a TTL (CACHE_TTL, default 6h).
     Re-running the same terms after a metadata change inside that window
     replays the OLD ranks and looks exactly like a fresh pull. Use
     ASO_FRESH=1 for a recheck, or ASO_CACHE_TTL=0 to disable caching.
"""
import json
import os
import plistlib
from xml.parsers.expat import ExpatError
import subprocess
import sys
import time
import urllib.parse

# Storefront ids: US 143441, CN 143465, JP 143462, GB 143444, DE 143443.
# Format is <storefrontId>-<language>,<platform>. Add rows as needed.
STOREFRONTS = {
    "us": "143441-1,29",
    "cn": "143465-19,29",
    "jp": "143462-1,29",
    "gb": "143444-2,29",
    "de": "143443-1,29",
}

# Browser UAs get 302/503 from the MZ* endpoints. This one works.
UA = ("AppStore/2.0 iOS/17.0 model/iPhone14,2 hwp/t8110 "
      "build/21A329 (6; dt:200)")

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")

# Seconds. Long enough that one research session doesn't re-hit Apple for
# every term; short enough that tomorrow's recheck is a real pull.
CACHE_TTL = 6 * 3600


def _sf(store):
    try:
        return STOREFRONTS[store]
    except KeyError:
        raise SystemExit(
            f"unknown storefront {store!r}; known: {', '.join(STOREFRONTS)}. "
            "Add its id to STOREFRONTS.")


def _get(url, store, tag, ext="json"):
    """Fetch with storefront header, disk cache, and retry. -L is mandatory:
    several of these endpoints 301 first and return an empty body without it.

    The cache EXPIRES, deliberately. An unbounded cache silently breaks the
    one workflow this tool exists for: re-run the same terms after changing
    metadata and compare ranks. A stale hit is indistinguishable from a fresh
    one, so the recheck would report "nothing moved" without reaching Apple.
    ASO_FRESH=1 bypasses; ASO_CACHE_TTL overrides (0 = never cache).
    """
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"{tag}.{ext}")
    ttl = float(os.environ.get("ASO_CACHE_TTL", CACHE_TTL))
    if (os.environ.get("ASO_FRESH") != "1" and ttl > 0
            and os.path.exists(path) and os.path.getsize(path) > 100
            and time.time() - os.path.getmtime(path) < ttl):
        return open(path, encoding="utf-8").read()
    for attempt in range(3):
        p = subprocess.run(
            ["curl", "-fsSL", "--max-time", "20", "-H", f"X-Apple-Store-Front: {_sf(store)}",
             "-A", UA, url],
            capture_output=True, text=True)
        body = p.stdout
        ok = body.lstrip().startswith("{" if ext == "json" else "<")
        if ok and p.returncode == 0:
            open(path, "w", encoding="utf-8").write(body)
            return body
        time.sleep(1.5 * (attempt + 1))
    return None


def _slug(term):
    return urllib.parse.quote(term, safe="")


# --------------------------------------------------------------------------
# 1. Live listing metadata (public endpoint, no header needed)
# --------------------------------------------------------------------------

def live(bundle_id=None, track_id=None, store="us", entity="software"):
    """Live listing as Apple serves it. Combines lookup (metadata) with
    viewSoftware (subtitle, which lookup does not return).

    entity: 'software' for iOS, 'macSoftware' for Mac. Wrong entity = no hit.
    """
    if bundle_id:
        q = f"bundleId={urllib.parse.quote(bundle_id)}"
    elif track_id:
        q = f"id={track_id}"
    else:
        raise ValueError("need bundle_id or track_id")
    url = (f"https://itunes.apple.com/lookup?{q}&country={store}"
           f"&entity={entity}")
    p = subprocess.run(["curl", "-fsSL", "--max-time", "20", url], capture_output=True, text=True)
    try:
        results = json.loads(p.stdout).get("results", [])
    except json.JSONDecodeError:
        return None
    if not results:
        return None
    expected = {"macSoftware": "mac-software", "software": "software"}[entity]
    a = next((r for r in results if r.get("kind") == expected and
              (r.get("bundleId") == bundle_id if bundle_id else
               str(r.get("trackId")) == str(track_id))), None)
    if not a or p.returncode:
        return None
    out = {
        "trackId": a.get("trackId"),
        "kind": expected, "price": a.get("formattedPrice"),
        "name": a.get("trackName"),
        "seller": a.get("sellerName"),
        "genres": a.get("genres"),
        "version": a.get("version"),
        "released": (a.get("releaseDate") or "")[:10],
        "versionReleased": (a.get("currentVersionReleaseDate") or "")[:10],
        "rating": a.get("averageUserRating"),
        "ratingCount": a.get("userRatingCount"),
        "languages": a.get("languageCodesISO2A"),
        "minimumOsVersion": a.get("minimumOsVersion"),
        "screenshots": len(a.get("screenshotUrls") or []),
        "description": a.get("description", ""),
        "releaseNotes": a.get("releaseNotes", ""),
        "subtitle": None,
        "keywords": "NOT READABLE — Apple exposes no public endpoint",
    }
    d = details(out["trackId"], store)
    if d:
        out["subtitle"] = d["subtitle"]
        out["storeName"] = d["name"]
    return out


# --------------------------------------------------------------------------
# 2. Authoritative name + subtitle, per storefront
# --------------------------------------------------------------------------

def details(app_id, store):
    url = ("https://itunes.apple.com/WebObjects/MZStore.woa/wa/viewSoftware"
           f"?id={app_id}")
    raw = _get(url, store, f"sw_{store}_{app_id}")
    if not raw:
        return None
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        return None
    for sec in d.get("storePlatformData", {}).values():
        for v in sec.get("results", {}).values():
            if str(v.get("id")) == str(app_id):
                return {"id": str(app_id),
                        "name": v.get("name", ""),
                        "subtitle": v.get("subtitle") or "",
                        "artist": v.get("artistName", ""),
                        "genres": v.get("genreNames", [])}
    return None


# --------------------------------------------------------------------------
# 3. Ranked search results
# --------------------------------------------------------------------------

def search(term, store):
    """Mobile search response order. Returns [] on a genuinely empty result
    set, None when the fetch itself failed — do not conflate the two.

    Apple caps the response around 250 entries (undocumented; observed
    246-250). Record the actual count in each sample.
    """
    url = ("https://search.itunes.apple.com/WebObjects/MZSearch.woa/wa/search"
           "?clientApplication=Software&term=" + urllib.parse.quote(term))
    raw = _get(url, store, f"srch_{store}_{_slug(term)}")
    if not raw:
        return None
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        return None
    # Ordering lives in pageData.bubbles, NOT in the lockup section — that one
    # has no resultIds and hydrates only the first 8 entries.
    if not isinstance(d, dict) or not isinstance(d.get("pageData"), dict):
        return None
    bubbles = d["pageData"].get("bubbles")
    if not isinstance(bubbles, list) or not bubbles or not isinstance(bubbles[0], dict):
        return None
    results = bubbles[0].get("results")
    if not isinstance(results, list) or any(not isinstance(x, dict) or
            not x.get("entity") or (x["entity"] == "software" and not x.get("id"))
            for x in results):
        return None
    ids = [r["id"] for r in bubbles[0].get("results", [])
           if r.get("entity") == "software"]
    hydrated = (d.get("storePlatformData", {})
                 .get("native-search-lockup", {}).get("results", {}))
    out = []
    for i, k in enumerate(ids, 1):
        v = hydrated.get(k, {})
        out.append({"rank": i, "id": str(k),
                    "name": v.get("name", ""),
                    "subtitle": v.get("subtitle") or "",
                    "artist": v.get("artistName", ""),
                    "hydrated": bool(v)})
    return out


def rank_of(app_id, results):
    """Rank of app_id, or None if absent. None also when results is None —
    check `results is None` separately before reading anything into it."""
    for r in results or []:
        if r["id"] == str(app_id):
            return r["rank"]
    return None


def hydrate(results, store, limit=50, workers=8):
    """Fill in name/subtitle/artist past the first 8 via viewSoftware."""
    import concurrent.futures as cf
    subset = results[:limit]
    with cf.ThreadPoolExecutor(workers) as ex:
        det = list(ex.map(lambda x: details(x["id"], store), subset))
    for x, d in zip(subset, det):
        if d:
            x.update(name=d["name"], subtitle=d["subtitle"],
                     artist=d["artist"], hydrated=True)
    return subset


# --------------------------------------------------------------------------
# 4. Apple search autocomplete
# --------------------------------------------------------------------------

def hints(term, store):
    """Apple's own autocomplete, in Apple's own order. NOT search volume.
    An empty list means Apple surfaces no suggestion for this term."""
    url = ("https://search.itunes.apple.com/WebObjects/MZSearchHints.woa/wa/"
           "hints?clientApplication=Software&term=" + urllib.parse.quote(term))
    raw = _get(url, store, f"hint_{store}_{_slug(term)}", ext="xml")
    if raw is None:
        return None
    try:
        payload = plistlib.loads(raw.encode())
    except (ValueError, plistlib.InvalidFileException, ExpatError):
        return None
    entries = payload.get("hints") if isinstance(payload, dict) else payload
    if not isinstance(entries, list) or any(not isinstance(e, dict) or
            not isinstance(e.get("term"), str) for e in entries):
        return None
    return [e["term"] for e in entries]



# --------------------------------------------------------------------------
# 5. Field length check
# --------------------------------------------------------------------------

LIMITS = {"name": 30, "subtitle": 30, "keywords": 100,
          "promo": 170, "promotionalText": 170, "whatsNew": 4000, "description": 4000}


def check(field, text):
    limit = LIMITS[field]
    length = len(text.encode("utf-8")) if field == "keywords" else len(text)
    return {"field": field, "len": length, "limit": limit,
            "ok": length <= limit, "text": text}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

# Terms known to return results in each storefront. A single hardcoded probe
# is one delisting away from reporting "collector broken" forever, so try
# several and pass on the first hit.
PROBES = {
    "cn": ["微信", "支付宝", "garmin"],
    "us": ["facebook", "spotify", "garmin"],
    "jp": ["line", "spotify", "garmin"],
    "gb": ["spotify", "facebook", "garmin"],
    "de": ["spotify", "facebook", "garmin"],
}


def _selftest(store, probe_fn=search):
    """Positive control. A zero result is only meaningful once the collector
    has been shown to return non-zero on a term known to match.

    Every command that can report an empty result set runs this first —
    search and hints included, not just matrix. Pre-launch research uses
    exactly those two (there is no track id to build a rank matrix from),
    so wiring the control only into matrix would leave the case that needs
    it most unguarded.
    """
    # The control must exercise the network path. A probe served from disk
    # proves the cache has a file in it, not that the collector still works —
    # which is the exact thing an empty result set is being checked against.
    prior = os.environ.get("ASO_FRESH")
    os.environ["ASO_FRESH"] = "1"
    try:
        probe, r = None, None
        for candidate in PROBES.get(store, ["garmin"]):
            probe, r = candidate, probe_fn(candidate, store)
            if r:
                break
    finally:
        if prior is None:
            os.environ.pop("ASO_FRESH", None)
        else:
            os.environ["ASO_FRESH"] = prior
    if not r:
        print(f"SELFTEST FAILED: {probe_fn.__name__}({probe!r}, {store!r}) returned "
              f"{r!r}. The collector is broken — do not read anything into "
              f"empty results until this passes.", file=sys.stderr)
        return False
    print(f"selftest ok: {probe_fn.__name__}({probe!r}, {store!r}) -> {len(r)} results",
          file=sys.stderr)
    return True


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    cmd = argv[1]
    if cmd == "live":
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("ident")
        parser.add_argument("store", nargs="?", default="us")
        parser.add_argument("--platform", choices=["mac", "ios"], default="ios")
        args = parser.parse_args(argv[2:])
        key = "track_id" if args.ident.isdigit() else "bundle_id"
        result = live(**{key: args.ident}, store=args.store,
                      entity="macSoftware" if args.platform == "mac" else "software")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if result is None:
            print("Lookup unavailable or no matching identity/platform. Verify with ASC.", file=sys.stderr)
            return 2
    elif cmd == "details":
        print(json.dumps(details(argv[2], argv[3]), ensure_ascii=False,
                         indent=2))
    elif cmd == "hints":
        if not _selftest(argv[3], hints):
            return 2
        h = hints(argv[2], argv[3])
        print(json.dumps(h, ensure_ascii=False, indent=2))
        if h is None:
            return 2
    elif cmd == "search":
        term, store = argv[2], argv[3]
        own = argv[argv.index("--id") + 1] if "--id" in argv else None
        if not _selftest(store):
            return 2
        r = search(term, store)
        if r is None:
            print("FETCH FAILED — not an empty result set", file=sys.stderr)
            return 2
        for x in hydrate(r, store, limit=int(os.environ.get("ASO_TOP", 25))):
            mark = "  <== TARGET" if own and x["id"] == own else ""
            print(f"{x['rank']:>3} | {x['name'][:34]:<34} | "
                  f"{x['subtitle'][:32]:<32} | {x['artist'][:20]}{mark}")
        print(f"total {len(r)} | target rank: {rank_of(own, r) if own else 'n/a'}")
    elif cmd == "check":
        # aso.py check name "佳同步 - 国区国际版活动记录互传"
        field = argv[2]
        if field not in LIMITS:
            print(f"unknown field {field!r}; known: {', '.join(LIMITS)}",
                  file=sys.stderr)
            return 2
        bad = 0
        for text in argv[3:]:
            r = check(field, text)
            flag = "OK  " if r["ok"] else "OVER"
            bad += 0 if r["ok"] else 1
            unit = "UTF-8 bytes" if field == "keywords" else "chars"
            print(f"[{flag}] {r['len']:>4}/{r['limit']} {unit}  {text}")
        return 1 if bad else 0
    elif cmd == "matrix":
        own, store, terms = argv[2], argv[3], argv[4:]
        if not _selftest(store):
            return 2
        print(f"{'term':<24}{'results':>9}{'rank':>7}")
        failed = False
        for t in terms:
            r = search(t, store)
            if r is None:
                failed = True
                print(f"{t:<24}{'FETCH FAIL':>9}{'?':>7}")
                continue
            rk = rank_of(own, r)
            print(f"{t:<24}{len(r):>9}{(str(rk) if rk else '—'):>7}")
        print("\n'—' = absent from this response, NOT 'not indexed'.")
        return 2 if failed else 0
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
