"""Public storefront offer and first page of recent reviews, without author IDs."""
import argparse
import datetime
import json
import subprocess
import time

from catalog import KINDS


def fetch(url):
    return json.loads(subprocess.run(["curl", "-fsSL", "--max-time", "20", url],
                                     check=True, capture_output=True).stdout)


def profile(store, platform, app_id):
    entity, kind = KINDS[platform]
    lookup = f"https://itunes.apple.com/lookup?id={app_id}&country={store}&entity={entity}"
    url = f"https://itunes.apple.com/{store}/rss/customerreviews/id={app_id}/sortBy=mostRecent/json"
    row = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
               store=store, platform=platform, id=app_id, lookup=lookup, feed=url)
    try:
        items = fetch(lookup)["results"]
        app = next((x for x in items if x.get("kind") == kind
                    and str(x.get("trackId")) == str(app_id)), None)
        if not app:
            return dict(row, status="no_matching_listing")
        keys = ("trackName", "trackViewUrl", "version", "formattedPrice", "minimumOsVersion",
                "description", "releaseNotes", "averageUserRating", "userRatingCount",
                "screenshotUrls", "genres", "currentVersionReleaseDate")
        row.update(status="ok", listing={k: app.get(k) for k in keys})
        feed = fetch(url)["feed"]
        if not isinstance(feed, dict) or not feed.get("id"):
            raise ValueError("unexpected reviews feed")
        entries = feed.get("entry", [])
        if isinstance(entries, dict):
            entries = [entries]  # Apple collapses single-entry feeds.
        if not isinstance(entries, list):
            raise ValueError("unexpected reviews format")
        reviews = []
        for e in entries:
            if not isinstance(e, dict) or not e.get("content") or not e.get("im:rating"):
                raise ValueError("unexpected review")
            reviews.append({k: e.get(k, {}).get("label") for k in
                            ("title", "content", "updated", "im:version", "im:rating")})
        row.update(reviews=reviews, reviewStatus="sample" if reviews else "no_entries")
    except (ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError, OSError) as exc:
        row.setdefault("status", "failed")
        row.update(reviewStatus="unavailable", error=str(exc))
    return row


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("platform", choices=KINDS)
    p.add_argument("store")
    p.add_argument("ids", nargs="+", type=int)
    args = p.parse_args()
    failed = False
    for i, n in enumerate(dict.fromkeys(args.ids)):
        if i:
            time.sleep(3.1)
        result = profile(args.store, args.platform, n)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        failed |= result["status"] != "ok" or result.get("reviewStatus") == "unavailable"
    raise SystemExit(2 if failed else 0)
