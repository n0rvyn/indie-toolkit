import re
import unittest
from resolver import HERE, section, routes, LIMIT

ROOT = HERE.parents[1]
APPLE = ROOT / "apple-dev"
REF = APPLE / "references"
RULES = (REF / "apple-swift-rules.md").read_text()
SKILL = (APPLE / "skills/apple-swift-context/SKILL.md").read_text()


class ReferenceTests(unittest.TestCase):
    def test_router(self):
        table = section(RULES, "Topic Router (Local References)")
        self.assertIn("apple-swift-rules.md#topic-router-local-references", SKILL)
        self.assertNotIn("| Topic | Guide |", SKILL)
        for name in ("profiling-guide.md", "testing-guide.md", "localization-guide.md",
                     "apple-ui-checklist.md", "ui-design-principles.md", "xc-ui-test-guide.md"):
            self.assertIn(name, table)
        paths = re.findall(r"`([^`]+)`", "\n".join(s for s in table.splitlines() if s.startswith("|")))
        self.assertTrue(paths)
        self.assertEqual([p for p in paths if not (REF / p).exists()], [])

    def test_guidance(self):
        body = section(RULES, "SwiftUI Correctness Checklist (vendored from vabole/apple-skills:ios-dev)")
        self.assertEqual(body.count("- [ ]"), 13)
        self.assertNotIn("- [ ]", SKILL)
        self.assertIn("#swiftui-correctness-checklist-vendored-from-vaboleapple-skillsios-dev", SKILL)
        folder = REF / "external/ios-liquid-glass"
        self.assertIn("](view-glasseffect.md)", (folder / "glasseffect.md").read_text())
        self.assertIn("**Available on:**", (folder / "view-glasseffect.md").read_text())

    def test_heading_links(self):
        dev = ROOT / "dev-workflow"
        files = [APPLE / "README.md", APPLE / "skills/apple-swift-context/SKILL.md",
                 dev / "README.md", dev / "references/refactoring-ui.md",
                 dev / "references/refactoring-ui-distilled.md",
                 dev / "skills/brainstorm/SKILL.md", dev / "skills/design-decision/SKILL.md"]
        checked = 0
        for f in files:
            for path, anchor in re.findall(r"\]\(([^ )#:]+\.md)#([^ )]+)\)", f.read_text()):
                if not path.endswith(("apple-swift-rules.md", "refactoring-ui.md", "refactoring-ui-distilled.md")):
                    continue
                headings = re.findall(r"^#+ (.*)$", (f.parent / path).read_text(), re.M)
                self.assertIn(anchor, [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings])
                checked += 1
        self.assertGreaterEqual(checked, 10)

    def test_selected_sources(self):
        for refs in routes()["sections"].values():
            for ref in refs:
                name, _, title = ref.partition("#")
                if name.startswith("apple-dev/"):
                    self.assertTrue(section((REF / name.split("/")[1]).read_text(), title))
