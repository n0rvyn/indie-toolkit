"""Read-only Apple Ads Platform API discovery. No campaign or account mutations."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import time
from urllib import parse, request, error

ROOT = "https://api.ads.apple.com/v1/"
PATHS = {"accounts": "acls", "keywords": "suggestions/keywords/query",
         "phrases": "suggestions/phrases/query",
         "popularity": "insights/apps/search-term-popularity/query"}


class StopRequests(RuntimeError):
    """Access denied or rate limited. Preserve collected data and stop."""


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def send(req):
    try:
        with request.build_opener(NoRedirect).open(req, timeout=30) as response:
            return json.load(response)
    except error.HTTPError as exc:
        exc.close()
        if exc.code in (401, 403, 429):
            raise StopRequests(f"HTTP {exc.code}") from None
        raise RuntimeError(f"HTTP {exc.code}") from None
    except (OSError, ValueError):
        raise RuntimeError("transport or JSON failure") from None


def token():
    from aso_config import configure
    configure("ads")
    existing = os.getenv("APPLE_ADS_ACCESS_TOKEN")
    if existing:
        return existing
    import jwt
    folder = Path(os.environ["APPLE_ADS_KEY_DIR"]).expanduser()
    files = list(folder.glob("*.md"))
    if len(files) != 1:
        raise ValueError("expected one client metadata file")
    ids = dict(re.findall(r"(?m)^\s*(clientId|teamId|keyId)\s*[:=：]\s*(\S+)\s*$",
                          files[0].read_text(encoding="utf8")))
    now = int(time.time())
    signed = jwt.encode(dict(iss=ids["teamId"], sub=ids["clientId"], iat=now,
                             exp=now + 300, aud="https://appleid.apple.com"),
                        (folder / "private-key.pem").read_bytes(),
                        algorithm="ES256", headers={"kid": ids["keyId"]})
    body = parse.urlencode(dict(client_id=ids["clientId"], client_secret=signed,
                                grant_type="client_credentials", scope="searchadsorg"))
    return send(request.Request("https://appleid.apple.com/auth/oauth2/token",
                                data=body.encode()))["access_token"]


def query(auth, kind, account=None, payload=None):
    if (kind == "accounts") != (account is None and payload is None):
        raise ValueError("invalid request scope")
    headers = {"Authorization": "Bearer " + auth, "Content-Type": "application/json"}
    if account is not None:
        if not str(account).isdigit() or not isinstance(payload, dict):
            raise ValueError("invalid account or query")
        headers["X-AP-Context"] = f"adAccountId={account}"
    data = json.dumps(payload).encode() if payload is not None else None
    return send(request.Request(ROOT + PATHS[kind], data=data, headers=headers))


def account_id(auth):
    acls = query(auth, "accounts")["result"]["acls"]
    choices = {str(row["adAccount"]["id"]) for row in acls}
    chosen = os.getenv("APPLE_ADS_ACCOUNT_ID")
    if chosen in choices:
        return chosen
    if not chosen and choices and len({r["adAccount"]["orgId"] for r in acls}) == 1:
        return sorted(choices)[0]
    raise RuntimeError(f"{len(choices)} accounts, set APPLE_ADS_ACCOUNT_ID to an accessible account")


def filt(field, value, operator="EQUALS"):
    return dict(field=field, operator=operator, value=value)


def build(kind, app=None, country=None, terms=(), genre=None, start=None):
    if kind == "popularity":
        filters = [filt("countryOrRegion", country), filt("genre", genre)]
        if terms:
            filters.append(filt("searchTerm", list(terms), "IN"))
        return dict(filters=filters, timeRange=dict(start=str(start), end=str(start+dt.timedelta(days=6)),
                    granularity="WEEKLY_SUN_SAT"), pagination=dict(offset=0, pageSize=100))
    if kind == "phrases":
        return dict(filters=[filt("queryType", ["SEARCH"]), filt("phrase", list(terms), "IN")])
    filters = [filt("promotedObjectId", [str(app)]), filt("promotedObjectType", ["APPSTORE_APP"]),
               filt("countriesOrRegions", [country], "IN")]
    if terms:
        filters.append(filt("terms", list(terms), "IN"))
    return dict(filters=filters)


METRICS = ("searchPopularity1to100", "searchPopularityInGenre", "rankInGenre", "searchPopularity1to5")


def snapshot(auth, account, country, genre, week, terms, app=None, phrases=False, roots=()):
    if week.weekday() != 6 or week + dt.timedelta(days=7) > dt.datetime.now(dt.timezone.utc).date():
        raise ValueError("choose a completed UTC Sunday week")
    terms = list(dict.fromkeys(t.strip() for t in terms if t.strip()))
    if not terms:
        raise ValueError("provide queries")
    def fetch(items, root=None):
        payload = build("popularity", country=country, genre=genre, start=week, terms=items)
        if root:
            payload["filters"].append(filt("searchTerm", root, "CONTAINS"))
        rows = query(auth, "popularity", account, payload)["result"]["rows"]
        found = {}
        for r in rows:
            key = r["searchTerm"]
            if (r["countryOrRegion"], r["genre"], r["week"]) != (country, genre, str(week)):
                raise ValueError("wrong market or week")
            if key in found or not 1 <= r["searchPopularity1to100"] <= 100:
                raise ValueError("invalid index")
            found[key] = {k: r.get(k) for k in METRICS}
        return found
    sample = fetch([])
    if not sample:
        raise RuntimeError("no discovery control")
    control = next(iter(sample))
    exact = {}
    for i in range(0, len(terms), 40):
        batch = terms[i:i+40]
        rows = fetch(list(dict.fromkeys([control, *batch])))
        if rows.get(control) != sample[control]:
            raise RuntimeError("exact filter control failed")
        exact.update({t: rows.get(t) for t in batch})
    out = dict(country=country, genre=genre, week=str(week), control=control,
               collected=dt.datetime.now(dt.timezone.utc).isoformat(), discovery=sample,
               exact=exact, errors={})
    out["roots"] = {}
    for root in dict.fromkeys(roots):
        try:
            out["roots"][root] = fetch([], root)
        except RuntimeError as exc:
            out["errors"]["root "+root] = str(exc)
            if isinstance(exc, StopRequests):
                return out
    for kind, enabled, field in [('phrases', phrases, 'phrase'), ('keywords', app, 'text')]:
        if not enabled:
            continue
        try:
            if kind == 'keywords':
                req = request.Request(ROOT + 'search/apps?returnOwnedApps=true',
                      headers={'Authorization': 'Bearer '+auth, 'X-AP-Context': 'adAccountId='+str(account)})
                if not any(str(r['adamId']) == str(app) for r in send(req)['result']):
                    out[kind] = 'not observed in owned sample'
                    continue
            payload = build(kind, app=app, country=country, terms=terms if kind == 'phrases' else [])
            rows = query(auth, kind, account, payload)['result']
            out[kind] = [{field: r[field], 'popularity': r.get('popularity')} for r in rows]
        except (RuntimeError, KeyError, TypeError) as exc:
            out['errors'][kind] = str(exc) if isinstance(exc, RuntimeError) else 'schema failure'
            if isinstance(exc, StopRequests):
                return out
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("country", type=str.upper)
    parser.add_argument("--week", type=dt.date.fromisoformat, required=True)
    parser.add_argument("--genre", required=True)
    parser.add_argument("--app", type=int)
    parser.add_argument("--phrases", action="store_true")
    parser.add_argument("--roots", nargs="+", default=[])
    parser.add_argument("--terms", nargs="+", required=True)
    try:
        args = parser.parse_args()
        auth = token()
        result = snapshot(auth, account_id(auth), **vars(args))
        print(json.dumps(result, ensure_ascii=False))
        if result['errors']:
            raise SystemExit(2)
    except Exception as exc:
        raise SystemExit(str(exc) if isinstance(exc, RuntimeError) else
                         type(exc).__name__ + ": check credentials, dependencies, week and response schema") from None
