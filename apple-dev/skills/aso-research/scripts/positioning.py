"""Compare localized field sets against the same buyer evidence. No ranking model."""
import argparse
import json
import re
import unicodedata
from pathlib import Path

import aso
import compare


def norm(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def contains(text, phrase):
    """Match Latin words with boundaries and explicitly supplied CJK substrings."""
    term = norm(phrase)
    if not term:
        raise ValueError("empty phrase")
    # Prevent 'art' in 'cart' without missing USB硬盘 or 读取PDF.
    edge = r"[a-z0-9\u00c0-\u024f]"
    left = f"(?<!{edge})" if re.match(edge, term[0]) else ""
    right = f"(?!{edge})" if re.match(edge, term[-1]) else ""
    return bool(re.search(left + re.escape(term) + right, norm(text)))


def required(obj, key):
    value = obj[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"expected nonempty {key}")
    return value


def observations(brief, paths):
    if not paths:
        return {}, set()
    a, b = map(compare.load, paths)
    target = str(brief["target"])
    for rows in (a, b):
        controls = [r for r in rows.values() if r["control"]]
        if len(controls) != 1 or not any(controls[0].get("positions", {}).values()):
            raise ValueError("unverified catalog control")
    if next(iter(a)) != next(iter(b)):
        raise ValueError("different catalog controls")
    if any(k[:2] != (brief["store"], brief["platform"]) for k in a):
        raise ValueError("catalog market or platform differs from brief")
    peers = {str(p["id"]) for p in brief["peers"]}
    if target in peers:
        raise ValueError("target included among peers")
    names = {app["name"] for rows in (a, b) for row in rows.values()
             for app in row["apps"] if app["id"] != target}
    return {r["term"]: r for r in compare.compare(a, b, target, peers, 10)}, names


def inspect_variant(v, brief, other_names, baseline):
    title = required(v, "name")
    sub = v["subtitle"]
    kw = v["keywords"]
    if not isinstance(sub, str) or (kw is None and not baseline):
        raise ValueError("supply explicit proposed fields")
    issues, warnings = [], []
    fields = {"name": title, "subtitle": sub, "keywords": kw or ""}
    lengths = {k: aso.check(k, text)["len"] for k, text in fields.items()}
    if kw is None:
        lengths["keywords"] = None
    for k, n in lengths.items():
        if n is not None and n > aso.LIMITS[k]:
            issues.append(f"{k} exceeds {aso.LIMITS[k]}")
    if len(title.strip()) < 2:
        issues.append("name below two characters")
    if any(norm(title) == norm(n) for n in other_names):
        issues.append("same name observed for another app")
    for peer in brief["peers"]:
        if contains(title, peer["name"]) and norm(title) != norm(peer["name"]):
            warnings.append("contains peer name: " + peer["name"])
    for term in brief.get("exclude", []):
        if any(contains(text, term) for text in fields.values()):
            issues.append("excluded term: " + term)
    if not isinstance(kw, str) and kw is not None:
        raise ValueError("keywords must be comma-separated text or null")
    if not sub:
        warnings.append("no subtitle")
    if kw == "":
        issues.append("empty keywords")
    if kw is None:
        warnings.append("stored keywords unknown")
    seen = set()
    sources = {norm(k): v for k, v in brief["keywordEvidence"].items()}
    tokens = kw.split(",") if kw else []
    for token in tokens:
        key = norm(token)
        if not key or token.strip() != token or "，" in token:
            issues.append("check keyword separator or whitespace")
        if not key:
            continue
        if key in seen:
            issues.append("duplicate keyword: " + token)
        seen.add(key)
        if any(contains(text, token) for text in [title, sub, *brief.get("reserved", [])]):
            warnings.append("keyword overlaps visible or reserved text: " + token)
        if len(token) < 3:
            warnings.append("short keyword, verify ASC acceptance: " + token)
        if not isinstance(sources.get(key), str) or not sources[key].strip():
            warnings.append("no keyword evidence: " + token)
    matches = {}
    for label, aliases in brief["concepts"].items():
        if not isinstance(aliases, list) or not aliases:
            raise ValueError("supply explicit variants for " + label)
        hits = [k for k, text in fields.items() if any(contains(text, a) for a in aliases)]
        matches[label] = hits
        if len(hits) > 1:
            warnings.append("repeated concept: " + label)
    return dict(id=required(v, "id"), fields=fields, lengths=lengths,
                issues=issues, warnings=warnings, matches=matches, tokens=tokens)


def analyze(brief, paths=None):
    observations_by_term, names = observations(brief, paths)
    names.update(required(p, "name") for p in brief["peers"])
    baseline = inspect_variant(brief["baseline"], brief, names, True)
    options = [baseline]
    for v in brief["alternatives"]:
        alt = inspect_variant(v, brief, names, False)
        if any(alt["id"] == o["id"] for o in options):
            raise ValueError("duplicate option id")
        def pair(o):
            return tuple(re.sub(r"[\W_]+", "", norm(o["fields"][k]))
                         for k in ("name", "subtitle"))
        if any(pair(alt) == pair(o) for o in options):
            alt["warnings"].append("same visible wording after punctuation normalization")
        options.append(alt)
    if len(options) == 1 or not brief["queries"]:
        raise ValueError("provide alternatives and buyer queries")
    for option in options:
        keys = {norm(t) for t in option["tokens"]}
        before = {norm(t) for t in baseline["tokens"]}
        if baseline["lengths"]["keywords"] is not None:
            option["keywordChanges"] = dict(added=sorted(keys - before), removed=sorted(before - keys))
        option["queries"] = {}
        for q in brief["queries"]:
            term = required(q, "term")
            required(q, "source")
            if q["intent"] not in ("primary", "secondary", "exclude"):
                raise ValueError("unknown query intent: " + term)
            if not isinstance(q["needs"], list) or not q["needs"] or term in option["queries"]:
                raise ValueError("empty needs or repeated query: " + term)
            hits = option["matches"]
            missing = [key for key in q["needs"] if not hits[key]]
            visible_gap = [key for key in q["needs"]
                           if not set(hits[key]).intersection(("name", "subtitle"))]
            unchanged = [key for key in visible_gap if "keywords" not in baseline["matches"][key]]
            option["queries"][term] = dict(missing=missing, visibleGap=visible_gap,
                                            fixedGap=unchanged, intent=q["intent"])
            if q["intent"] == "exclude" and not missing:
                option["warnings"].append("excluded intent fully matched: " + term)
        for field in ("name", "subtitle", "keywords"):
            def covered(o):
                return {k for k, hits in o["matches"].items() if field in hits}
            if field == "keywords" and baseline["lengths"][field] is None:
                option[field + "Delta"] = None
            else:
                option[field + "Delta"] = dict(
                    gained=sorted(covered(option) - covered(baseline)),
                    lost=sorted(covered(baseline) - covered(option)))
    return options, observations_by_term


def render(brief, paths=None):
    options, observations_by_term = analyze(brief, paths)
    lines = [f"# {brief['locale']} · {brief['store']} · {brief['platform']}",
             "", "Observed positions describe the existing listing only. "
             "Concepts are editorial matches, not proof of indexing.", ""]
    for q in brief["queries"]:
        t = q["term"]
        row = observations_by_term.get(t)
        evidence = "No paired observation"
        if row:
            def pos(r):
                return f"{r['position'] or 'absent'}/{r['matching']}"
            evidence = (f"Catalog {pos(row['first'])} and {pos(row['second'])}. "
                        f"Shared peers in first ten: {', '.join(row['sharedPeers']) or 'none'}")
        lines.append(f"- **{t}** ({q['intent']}) · {q['source']} · {evidence}")
    def join(values):
        return ", ".join(values) or "none"
    pairs = {(norm(o["fields"]["name"]), norm(o["fields"]["subtitle"])) for o in options}
    if len(pairs) < 4:
        lines.append("\n**Review** Fewer than four distinct visible pairs. Explain any constraint.")
    baseline_unknown = options[0]["lengths"]["keywords"] is None
    for o in options:
        lines.extend(["", "## " + o["id"], ""])
        for k, text in o["fields"].items():
            n = o["lengths"][k]
            unit = "UTF-8 bytes" if k == "keywords" else "characters"
            count = "unknown" if n is None else f"{n}/{aso.LIMITS[k]} {unit}"
            if n is not None and n <= aso.LIMITS[k]:
                count += f", {aso.LIMITS[k] - n} remaining"
            lines.append(f"- {k} ({count}) · {text}")
            d = o[k + "Delta"]
            if d and (d["gained"] or d["lost"]):
                lines.append(f"  - Concepts gained: {join(d['gained'])}. Lost: {join(d['lost'])}.")
        change = o.get("keywordChanges")
        if change and (change["added"] or change["removed"]):
            lines.append(f"- Keyword changes · added {join(change['added'])} · removed {join(change['removed'])}")
        for term, r in o["queries"].items():
            missing = join(r["missing"])
            if o["lengths"]["keywords"] is None and r["missing"]:
                missing = "unknown"
            fixed = join(r["fixedGap"])
            if baseline_unknown and r["fixedGap"]:
                fixed = "unknown"
            lines.append(f"- {term} ({r['intent']}) · missing from visible pair: {join(r['visibleGap'])}"
                         f" · with original keywords: {fixed} · missing across all fields: {missing}")
        lines.extend("- **Fix** " + m for m in o["issues"])
        lines.extend("- **Review** " + m for m in o["warnings"])
    lines.extend(["", "## Keyword evidence supplied by the researcher", ""])
    lines.extend(f"- {k} · {v}" for k, v in brief["keywordEvidence"].items())
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("--samples", nargs=2, metavar=("FIRST", "SECOND"))
    args = parser.parse_args()
    try:
        print(render(json.loads(args.brief.read_text(encoding="utf8")), args.samples))
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as error:
        parser.error(str(error))
