"""Count reference documents, literal inbound filenames and broken relative links."""
from collections import Counter, defaultdict
from resolver import section
from pathlib import Path
import re
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]


def audit():
    shared = Path.home() / ".agents/references"
    docs = sorted(shared.rglob("*.md"))
    entries = [(Path.home()/host/name).read_text() for host, name in
               [(".codex", "AGENTS.md"), (".claude", "CLAUDE.md")]]
    print("Shared", len(docs))
    for f in docs:
        name = str(f.relative_to(shared))
        print(name, sum(name in e for e in entries), "entrypoints")
    assert docs and all("apple/development.md" in e for e in entries)
    plugins = [m.parent.parent for m in ROOT.glob("*/.claude-plugin/plugin.json")]
    refs = [f for plugin in plugins for f in plugin.rglob("*.md")
            if "references" in f.relative_to(plugin).parts]
    print("Manifests", len(plugins), "references", len(refs))
    print(Counter(str(f.relative_to(ROOT)).split("/references/")[0] for f in refs))
    links = 0
    broken = []
    hits = defaultdict(set)
    for plugin in plugins:
        for f in plugin.rglob("*"):
            if f.suffix not in (".md", ".sh", ".js", ".py") or not f.is_file():
                continue
            parts = f.relative_to(plugin).parts
            if any(s in parts for s in ("evals", "tests", "node_modules")):
                continue
            text = f.read_text(errors="replace")
            if f.suffix == ".md":
                for target in re.findall(r"\]\(([^ )#]+)(?:#[^ )]+)?\)", text):
                    if "references/" not in target or not target.startswith(("./", "../")):
                        continue
                    links += 1
                    if not (f.parent / unquote(target)).exists():
                        broken.append((str(f.relative_to(ROOT)), target))
            if parts[0] in ("skills", "agents", "hooks", "scripts") and "references" not in parts and f.name != "eval.md":
                for name in re.findall(r"[\w.-]+\.md\b", text):
                    hits[name].add(str(f.relative_to(ROOT)))
    print("Relative reference links", links, "missing", broken[:15])
    assert links and hits["ui-design-principles.md"]
    for f in sorted(refs):
        if f.parent.parent in plugins:
            print(str(f.relative_to(ROOT)), len(hits[f.name]))
    router = section((ROOT / "apple-dev/references/apple-swift-rules.md").read_text(),
                     "Topic Router (Local References)")
    paths = re.findall(r"`([^`]+)`", "\n".join(s for s in router.splitlines() if s.startswith("|")))
    routed = {ROOT / "apple-dev/references" / path for path in paths}
    print("Router targets", len(routed))
    assert routed and all(p.exists() for p in routed)
    print("Missing literal filename in entrypoints and topic index",
          sum(not hits[f.name] and f not in routed for f in refs))
    normalized = defaultdict(list)
    for f in refs + docs:
        text = re.sub(r"(?m)^(timestamp: |_Source: vabole/).*", "", f.read_text()).strip()
        normalized[text].append(str(f))
    print("Same body ignoring extraction metadata", [v for v in normalized.values() if len(v)>1])
    if broken:
        raise SystemExit("Broken relative links")


if __name__ == "__main__":
    audit()
