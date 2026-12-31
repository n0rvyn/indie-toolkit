"""Local candidate search for /kb and automatic recall. No index or dependencies."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

TOKEN = re.compile(r"[a-zA-Z0-9_]{3,}|[\u4e00-\u9fff]+")
COMMON = set("""the this that you your with from for and are into when will how what why can
not use using has have was about please check help find search look error failed failure
warning test tests testing swift swiftui xcode app ios macos codex claude code git build
run file line output exit status prompt tool null true false new fix bug issue result
import func let var return string response command tools user name read write python python3
json markdown docs path swiftdata api data logs log version project""".split())
FIELDS = re.compile(r"^([\w-]+):[ \t]*(.*)$", re.M)


def tokens(text):
    for word in TOKEN.findall(text.lower()):
        if word.isascii():
            yield word
        else:
            for i in range(len(word) - 1):
                yield word[i:i+2]


def project_root(cwd):
    for path in (cwd, *cwd.parents):
        if (path / ".git").exists() or (path / "docs/09-lessons-learned").is_dir():
            return path
    return cwd


def notes(root, automatic):
    if not root.is_dir() or root.is_symlink():
        return
    root = root.resolve()
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        if "_sources" in rel.parts or any(part.startswith(".") for part in rel.parts):
            continue
        try:
            if not path.is_file() or path.is_symlink() or root not in path.resolve().parents:
                continue
            with path.open(errors="replace", encoding="utf8") as f:
                text = f.read(131072 if automatic else -1)
        except (OSError, RuntimeError):
            continue
        meta = {}
        if text.startswith("---\n"):
            head, sep, rest = text[4:].partition("\n---")
            if sep:
                meta = {k: v.strip().strip("\"'") for k, v in FIELDS.findall(head)}
                text = rest
        h = re.search(r"^#\s+(.+)$", text, re.M)
        title = meta.get("title") or (h[1] if h else path.stem)
        date = meta.get("date") or (path.name[:10] if re.match(r"\d{4}-\d\d-\d\d", path.name) else "")
        project = meta.get("source_project", "")
        legacy = re.search(r"(?m)^\*\*项目\*\*[：:]\s*(\S+)", text)
        if not project and legacy:
            project = legacy[1]
        yield dict(path=str(path), title=title[:140], date=date[:10],
                   project=project[:50],
                   category=meta.get("category", rel.parts[0] if len(rel.parts)>1 else ""),
                   status=meta.get("status"), successor=meta.get("superseded_by"),
                   verified_on=meta.get("verified_on"), keywords=meta.get("keywords", "")), text


def resolve(item, names):
    replaced = []
    while item["status"] == "superseded":
        targets = names.get(item["successor"], [])
        if len(targets) != 1 or len(replaced) >= 3 or item["path"] in replaced:
            return dict(item, broken=True, replaced=replaced)
        replaced.append(item["path"])
        item = targets[0]
    return dict(item, replaced=replaced)


def search(query, cwd, category=None, automatic=False):
    words = list(tokens(query))
    terms = set(words)
    phrases = {a + " " + b for a, b in zip(words, words[1:])
               if a.isascii() and b.isascii() and a not in COMMON and b not in COMMON}
    if not terms or (automatic and not terms - COMMON):
        return []
    project = project_root(Path(cwd).resolve())
    roots = [project / "docs/09-lessons-learned",
             Path.home() / ".agents/knowledge"]
    matches, frequency = [], Counter()
    diagnostic = re.findall(r"(?:error|exception|fatal):\s*([^\n]{12,120})", query.lower())
    codes = set(re.findall(r"(?i)\b(?:http|error|status|code)\s*[:=]?\s*(\d{3,})\b", query))
    for root in roots:
        if root == roots[0] and (project / "docs").is_symlink():
            continue
        names = {}
        for item, body in notes(root, automatic):
            path = Path(item["path"])
            names.setdefault(path.name, []).append(item)
            if category and category != (item["category"] if root == roots[0] else path.parent.name):
                continue
            header = " ".join((item["title"], item["keywords"], path.stem))
            primary = terms.intersection(tokens(header))
            body = body.lower()
            hits = primary | {
                t for t in terms if t in body
                and (not t.isdigit() or re.search(r"(?<!\d)" + t + r"(?!\d)", body))
            }
            exact = any(line.strip() in body for line in diagnostic if len(line.strip()) >= 12)
            if hits or exact:
                frequency.update(hits)
                phrase = any(pair in body for pair in phrases)
                matches.append((item, names, primary, hits, exact, phrase))

    ranked = {}
    for item, names, primary, hits, exact, phrase in matches:
        rare = {t for t in hits - COMMON if frequency[t] <= 8 and (not t.isdigit() or t in codes)}
        strong = {t for t in rare if len(t) >= 6 and frequency[t] <= 3}
        # One distinctive title/API, or corroborating terms from the same note.
        # Avoid counting adjacent Chinese bigrams alone as independent signals.
        confident = (exact or strong & primary or (codes & primary & rare) or
                     (rare & primary and len(rare) >= 2 and len(set("".join(rare))) >= 4)
                     or (strong and len(rare) >= 2))
        if automatic and not confident:
            continue
        result = resolve(item, names)
        if automatic and result.get("broken"):
            continue
        score = 40 * exact + 20 * phrase + sum((4 if t in primary else 1) *
                                 (3 if t in rare else 1) for t in hits)
        key = result["path"]
        previous = ranked.get(key, {})
        result["replaced"] = sorted(set(result["replaced"] + previous.get("replaced", [])))
        ranked[key] = dict(result, score=max(previous.get("score", 0), score))
    return sorted(ranked.values(), key=lambda r: -r["score"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--category")
    parser.add_argument("query")
    args = parser.parse_args()
    print(json.dumps(search(args.query, Path.cwd(), args.category)[:20], ensure_ascii=False, indent=2))
