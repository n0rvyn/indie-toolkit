#!/usr/bin/env python3
"""Read phase recovery state, unresolved decisions and plan checks.

resume-point compares the saved step with the first unfinished phase.
sweep-dps scans selected plans and verification reports for open decisions.
unit-signals inspects one plan for verdict, checkpoints, files and decisions.
All commands return JSON. Missing inputs are errors, never a clean result.
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "execute-plan", "scripts"))
import phase  # noqa: E402
from compute_checkpoints import parse_tasks  # noqa: E402

DECISIONS_HEADING_RE = re.compile(r"^## Decisions\s*$", re.MULTILINE)
VERIFICATION_HEADING_RE = re.compile(r"^## Verification\s*$", re.MULTILINE)
HEADING2_RE = re.compile(r"^## ", re.MULTILINE)
# `### [DP-001] … -- Already resolved` (the verifier's reference form) has no
# severity suffix and is deliberately not matched: it is not a live DP.
DP_HEADING_RE = re.compile(r"^### \[(DP-\d+)\] (.+) \((blocking|recommended)\)\s*$", re.MULTILINE)
ANY_H3_OR_H2_RE = re.compile(r"^#{2,3} ", re.MULTILINE)
CHOSEN_RE = re.compile(r"^\*\*Chosen:\*\*", re.MULTILINE)
# verify-plan Step 4 writes `- **Verdict:** Approved`; its completion criteria
# add `Verdict: Revised` and a "partial" verdict. Real plans carry both the
# bulleted-bold and the plain form.
VERDICT_RE = re.compile(r"^\s*(?:-\s*)?(?:\*\*)?Verdict:(?:\*\*)?\s*(Approved|Revised|partial)\b",
                        re.MULTILINE | re.IGNORECASE)


def _section_after(text, heading_re):
    """Text from a heading match to the next `## ` heading (or EOF). None when
    the heading itself is absent."""
    m = heading_re.search(text)
    if not m:
        return None
    tail = text[m.end():]
    m2 = HEADING2_RE.search(tail)
    return tail[: m2.start()] if m2 else tail


def _read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _abs(root, path):
    """Resolve a path argument against the project root, never against cwd."""
    if path is None:
        return None
    return os.path.normpath(path if os.path.isabs(path) else os.path.join(root, path))


def _norm_title(title):
    return " ".join(title.split()).casefold()


# ---------------------------------------------------------------------------
# DP parsing (shared by sweep-dps, unit-signals)


def _dp_blocks(text):
    """[(match, body_start, body_end)] for every live DP heading inside the
    `## Decisions` section (offsets into `text`). [] when there is no such
    section. A block ends at the next `##`/`###` heading."""
    m = DECISIONS_HEADING_RE.search(text)
    if not m:
        return []
    sec_start = m.end()
    m2 = HEADING2_RE.search(text, sec_start)
    sec_end = m2.start() if m2 else len(text)
    out = []
    for hm in DP_HEADING_RE.finditer(text, sec_start, sec_end):
        nxt = ANY_H3_OR_H2_RE.search(text, hm.end(), sec_end)
        out.append((hm, hm.end(), nxt.start() if nxt else sec_end))
    return out


def _parse_decisions(text):
    """[{id, title, severity, resolved}] from a `## Decisions` section."""
    dps = []
    for hm, b0, b1 in _dp_blocks(text):
        dps.append({
            "id": hm.group(1),
            "title": hm.group(2).strip(),
            "severity": hm.group(3),
            "resolved": bool(CHOSEN_RE.search(text, b0, b1)),
        })
    return dps


# ---------------------------------------------------------------------------
# sweep-dps


def _state_plan_path(root, dev_guide):
    """state.plan_file (absolute), only when its phase equals `locate`'s phase."""
    st = phase.status(root)
    state = st.get("state") if isinstance(st.get("state"), dict) else None
    if not state or not state.get("plan_file"):
        return None
    loc, _code = phase.cmd_locate(dev_guide)
    if loc.get("ok") and loc.get("phase") and loc["phase"].get("n") == state.get("current_phase"):
        return _abs(root, state["plan_file"])
    return None


def _sweep(root, dev_guide=None, plans=None, reports=None):
    missing = []
    plan_paths = []
    if dev_guide:
        dg = _abs(root, dev_guide)
        if not os.path.isfile(dg):
            missing.append(dg)
        else:
            sp = _state_plan_path(root, dg)
            if sp:
                plan_paths.append(sp)
    for p in plans or []:
        ap = _abs(root, p)
        if ap not in plan_paths:
            plan_paths.append(ap)
    report_paths = []
    for r in reports or []:
        ar = _abs(root, r)
        if ar not in report_paths:
            report_paths.append(ar)

    dps = []
    # (id, normalized title) -> plan path that resolved it. Title alone is not
    # enough: a new blocking DP that reuses an old title must stay open.
    resolved_titles = {}
    plans_swept = 0
    for p in plan_paths:
        if not os.path.isfile(p):
            missing.append(p)
            continue
        plans_swept += 1
        for d in _parse_decisions(_read_text(p)):
            dps.append({**d, "file": p, "source": "plan"})
            if d["resolved"]:
                resolved_titles.setdefault((d["id"], _norm_title(d["title"])), p)

    reports_swept = 0
    for r in report_paths:
        if not os.path.isfile(r):
            missing.append(r)
            continue
        reports_swept += 1
        for d in _parse_decisions(_read_text(r)):
            entry = {**d, "file": r, "source": "verify-report"}
            key = (d["id"], _norm_title(d["title"]))
            if not d["resolved"] and key in resolved_titles:
                entry["resolved"] = True
                entry["resolved_via"] = resolved_titles[key]
            dps.append(entry)

    return {
        "ok": not missing,
        "plans_swept": plans_swept,
        "reports_swept": reports_swept,
        "open_blocking": sum(1 for d in dps if d["severity"] == "blocking" and not d["resolved"]),
        "open_recommended": sum(1 for d in dps if d["severity"] == "recommended" and not d["resolved"]),
        "resolved": sum(1 for d in dps if d["resolved"]),
        "dps": dps,
        "missing": missing,
    }


def cmd_sweep_dps(root, dev_guide=None, plans=None, reports=None):
    out = _sweep(root, dev_guide, plans, reports)
    return out, (3 if out["missing"] else 0)


# ---------------------------------------------------------------------------
# unit-signals


def _verdict(text):
    section = _section_after(text, VERIFICATION_HEADING_RE)
    if section is None:
        return None
    m = VERDICT_RE.search(section)
    return m.group(1).lower() if m else None


def cmd_unit_signals(root, plan, reports=None):
    plan_abs = _abs(root, plan)
    if not os.path.isfile(plan_abs):
        return {"ok": False, "errors": [f"no such file: {plan_abs}"], "missing": [plan_abs]}, 3
    text = _read_text(plan_abs)
    verdict = _verdict(text)
    verified = verdict in ("approved", "revised")

    sweep = _sweep(root, dev_guide=None, plans=[plan_abs], reports=reports)
    if sweep["missing"]:
        return {"ok": False, "errors": [f"no such file: {m}" for m in sweep["missing"]],
                "missing": sweep["missing"]}, 3
    open_dps = {k: sweep[k] for k in ("plans_swept", "reports_swept", "open_blocking",
                                      "open_recommended", "resolved", "dps")}

    tasks = parse_tasks(text)
    checkpoint_markers = [t["id"] for t in tasks if t["has_marker"]]
    files = []
    for t in tasks:
        for f in phase._task_file_paths(t["body"]):
            if f not in files:
                files.append(f)

    stop_rows = []
    blocking = [{"file": d["file"], "id": d["id"], "title": d["title"]}
                for d in sweep["dps"] if d["severity"] == "blocking" and not d["resolved"]]
    if blocking:
        stop_rows.append({"row": "blocking-dp", "fires": "now", "dps": blocking})
    if not verified:
        stop_rows.append({"row": "verify-missing", "fires": "before execute", "verdict": verdict})
    if checkpoint_markers:
        stop_rows.append({"row": "author-checkpoint", "tasks": checkpoint_markers,
                          "fires": "at the segment boundary after these tasks' batch completes"})

    return {
        "ok": True,
        "verdict": verdict,
        "verified": verified,
        "open_dps": open_dps,
        "checkpoint_markers": checkpoint_markers,
        "files": files,
        "stop_rows": stop_rows,
    }, 0


def cmd_resume_point(root, dev_guide):
    dg = _abs(root, dev_guide)
    out = {"ok": True, "dev_guide": dg}

    st = phase.status(root)
    if st.get("exists") and not st.get("ok"):
        return {**out, "branch": "state-error", "errors": st.get("errors", [])}, 0
    if st.get("source") == "yaml" or st.get("legacy_leftover"):
        out["migrate_first"] = True  # run-phase Step 1 item 1: `phase.py migrate`

    state = st.get("state") or {}
    recorded = state.get("dev_guide")
    if recorded and os.path.realpath(_abs(root, recorded)) != os.path.realpath(dg):
        return {**out, "branch": "guide-mismatch", "recorded": recorded}, 0

    ph = phase.phases(dg)
    if not ph.get("ok"):
        return {**out, "ok": False, "branch": "no-target",
                "errors": [ph.get("unparseable_reason", "dev-guide unreadable")]}, 3
    remaining = [p for p in ph["phases"] if not p["complete"]]
    out["remaining_phases"] = len(remaining)
    if not remaining:
        return {**out, "branch": "all-complete", "locate_phase": None}, 0
    loc = remaining[0]
    out["locate_phase"] = {k: loc[k] for k in ("n", "name", "checked", "total")}

    state = st.get("state") if st.get("exists") else None
    if not state:
        return {**out, "branch": "init"}, 0
    step = st.get("step")
    out["state_phase"] = state.get("current_phase")
    out["phase_step"] = step
    same_phase = state.get("current_phase") == loc["n"]
    if step in ("done", "finalized"):
        if step == "done" and same_phase:
            return {**out, "branch": "check-off"}, 0
        return {**out, "branch": "init"}, 0
    vr = state.get("verification_report")
    out["verify_report"] = _report_path_from(root, vr)
    # verify-plan already ran for this phase (item 2 records "<verdict> — <Report path>"):
    # enter at the pre-execute gate, not at verify — a second verify round breaks
    # verify-plan's one-round rule, and a fresh verifier re-raises the DP the user
    # just answered in the report (it reads resolved DPs from the plan only).
    out["enter_at"] = "pre-execute-gate" if step == "verify" and out["verify_report"] else step
    return {**out, "branch": "resume" if same_phase else "phase-mismatch"}, 0


def _report_path_from(root, verification_report):
    """The legacy report path stored in state.verification_report as
    "<verdict> — <path>"; None when absent or not on disk."""
    if not isinstance(verification_report, str) or " — " not in verification_report:
        return None
    p = _abs(root, verification_report.rsplit(" — ", 1)[1].strip().strip("`"))
    return p if os.path.isfile(p) else None


# ---------------------------------------------------------------------------
# CLI


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_root(parser):
        parser.add_argument("--root", default=argparse.SUPPRESS)

    p_res = sub.add_parser("resume-point")
    add_root(p_res)
    p_res.add_argument("--dev-guide", required=True, dest="dev_guide")

    p_sweep = sub.add_parser("sweep-dps")
    add_root(p_sweep)
    p_sweep.add_argument("--dev-guide", dest="dev_guide")
    p_sweep.add_argument("--plans", nargs="*", action="extend", default=[])
    p_sweep.add_argument("--verify-report", dest="reports", action="append", default=[])

    p_unit = sub.add_parser("unit-signals")
    add_root(p_unit)
    p_unit.add_argument("--plan", required=True)
    p_unit.add_argument("--verify-report", dest="reports", action="append", default=[])
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)

    try:
        if args.cmd == "resume-point":
            out, code = cmd_resume_point(root, args.dev_guide)
        elif args.cmd == "sweep-dps":
            out, code = cmd_sweep_dps(root, args.dev_guide, args.plans, args.reports)
        elif args.cmd == "unit-signals":
            out, code = cmd_unit_signals(root, args.plan, args.reports)
        else:
            return 1
    except Exception as e:  # never let a bad input escape as a traceback
        print(json.dumps({"ok": False, "errors": [f"internal error: {e}"]}, ensure_ascii=False))
        return 3

    print(json.dumps(out, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
