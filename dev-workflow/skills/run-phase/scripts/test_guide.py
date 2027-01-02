"""Tests for guide.py. Run: python3 -m unittest test_guide -v (from this directory).

GUIDE_PY may point at another copy of guide.py (used to prove these tests can fail —
same pattern as run-phase/scripts/test_phase.py)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "guide-fixtures")
GUIDE_PY = os.environ.get("GUIDE_PY", os.path.join(HERE, "guide.py"))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))



def _fixture(name):
    return os.path.join(FIXTURES, name)


def _fixture_text(name):
    with open(_fixture(name), "r", encoding="utf-8") as f:
        return f.read()


def run_guide(args, cwd=None):
    """Runs guide.py from `cwd` (default: a directory that is NOT the project
    root, so relative-path handling is exercised, never inherited from cwd)."""
    return subprocess.run([sys.executable, GUIDE_PY, *args], capture_output=True, text=True,
                          cwd=cwd or tempfile.gettempdir())


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


class TmpRoot:
    """A temp project root with a .claude dir."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        os.makedirs(os.path.join(self.root, ".claude"), exist_ok=True)

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def copy_fixture(self, name, rel):
        dest = self.path(rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy(_fixture(name), dest)
        return dest

    def write_state(self, plan_file, current_phase=1, phase_step="execute"):
        state = json.loads(_fixture_text("state.json"))
        state["plan_file"] = plan_file
        state["current_phase"] = current_phase
        state["phase_step"] = phase_step
        with open(self.path(".claude", "dev-workflow-state.json"), "w", encoding="utf-8") as f:
            json.dump(state, f)
        return state

    def close(self):
        self.tmp.cleanup()


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.roots = []

    def tearDown(self):
        for r in self.roots:
            r.close()

    def mkroot(self):
        r = TmpRoot()
        self.roots.append(r)
        return r

    # ---- sweep-dps ----

    def test_sweep_dps_plan_a_alone_one_blocking_one_recommended(self):
        out = run_guide(["sweep-dps", "--plans", _fixture("plan-a.md")])
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["plans_swept"], 1)
        self.assertEqual(data["open_blocking"], 1)
        self.assertEqual(data["open_recommended"], 1)
        self.assertEqual(data["resolved"], 0)

    def test_sweep_dps_plan_b_fully_resolved(self):
        out = run_guide(["sweep-dps", "--plans", _fixture("plan-b.md")])
        data = json.loads(out.stdout)
        self.assertEqual(data["open_blocking"], 0)
        self.assertEqual(data["open_recommended"], 0)
        self.assertEqual(data["resolved"], 1)

    def test_sweep_dps_via_state_sweeps_a_never_c(self):
        root = self.mkroot()
        root.write_state(_fixture("plan-a.md"), current_phase=1)
        out = run_guide(["sweep-dps", "--root", root.root, "--dev-guide", _fixture("dev-guide.md")])
        data = json.loads(out.stdout)
        self.assertEqual(data["plans_swept"], 1)
        self.assertEqual(data["open_blocking"], 1)
        self.assertEqual(data["open_recommended"], 1)
        files_seen = {d["file"] for d in data["dps"]}
        self.assertEqual(files_seen, {_fixture("plan-a.md")})

    def test_sweep_dps_with_plans_flag_adds_c_too(self):
        root = self.mkroot()
        root.write_state(_fixture("plan-a.md"), current_phase=1)
        out = run_guide(["sweep-dps", "--root", root.root, "--dev-guide", _fixture("dev-guide.md"),
                          "--plans", _fixture("plan-c.md")])
        data = json.loads(out.stdout)
        self.assertEqual(data["plans_swept"], 2)
        self.assertEqual(data["open_blocking"], 2)  # A's one + C's one

    def test_sweep_dps_skips_state_plan_on_phase_mismatch(self):
        root = self.mkroot()
        # locate() resolves phase 1 (the dev-guide's first incomplete phase);
        # state parked on phase 2 must not contribute its plan_file.
        root.write_state(_fixture("plan-a.md"), current_phase=2)
        out = run_guide(["sweep-dps", "--root", root.root, "--dev-guide", _fixture("dev-guide.md")])
        data = json.loads(out.stdout)
        self.assertEqual(data["plans_swept"], 0)

    def test_sweep_dps_no_dev_guide_no_plans_is_empty(self):
        out = run_guide(["sweep-dps"])
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data, {"ok": True, "plans_swept": 0, "reports_swept": 0, "open_blocking": 0,
                                 "open_recommended": 0, "resolved": 0, "dps": [], "missing": []})

    def test_sweep_dps_plan_without_decisions_section_contributes_nothing(self):
        out = run_guide(["sweep-dps", "--plans", _fixture("plan-noverdict.md")])
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["plans_swept"], 1)
        self.assertEqual(data["dps"], [])

    def test_sweep_dps_nonexistent_plan_is_missing_and_exit_3(self):
        out = run_guide(["sweep-dps", "--plans", _fixture("plan-a.md"), _fixture("nope.md")])
        self.assertEqual(out.returncode, 3)
        data = json.loads(out.stdout)
        self.assertEqual(data["missing"], [_fixture("nope.md")])
        self.assertFalse(data["ok"])
        # the plan that does exist is still swept — the exit code is the signal
        self.assertEqual(data["open_blocking"], 1)

    def test_sweep_dps_nonexistent_verify_report_is_missing_and_exit_3(self):
        out = run_guide(["sweep-dps", "--verify-report", _fixture("no-report.md")])
        self.assertEqual(out.returncode, 3)
        self.assertEqual(json.loads(out.stdout)["missing"], [_fixture("no-report.md")])

    def test_sweep_dps_state_plan_file_missing_on_disk_is_missing(self):
        root = self.mkroot()
        root.write_state("docs/06-plans/gone.md", current_phase=1)
        out = run_guide(["sweep-dps", "--root", root.root, "--dev-guide", _fixture("dev-guide.md")])
        self.assertEqual(out.returncode, 3)
        self.assertEqual(json.loads(out.stdout)["missing"], [root.path("docs", "06-plans", "gone.md")])

    def test_sweep_dps_relative_paths_resolve_against_root_not_cwd(self):
        root = self.mkroot()
        root.copy_fixture("dev-guide.md", "docs/06-plans/dev-guide.md")
        root.copy_fixture("plan-a.md", "docs/06-plans/plan-a.md")
        root.copy_fixture("plan-c.md", "docs/06-plans/plan-c.md")
        root.copy_fixture("report-a.md", ".claude/reviews/report-a.md")
        root.write_state("docs/06-plans/plan-a.md", current_phase=1)
        out = run_guide(["sweep-dps", "--root", root.root, "--dev-guide", "docs/06-plans/dev-guide.md",
                          "--plans", "docs/06-plans/plan-c.md",
                          "--verify-report", ".claude/reviews/report-a.md"], cwd="/")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["plans_swept"], 2)
        self.assertEqual(data["reports_swept"], 1)
        self.assertEqual(data["missing"], [])

    def test_sweep_dps_dedups_state_plan_and_plans_flag_same_file(self):
        root = self.mkroot()
        root.copy_fixture("plan-a.md", "docs/06-plans/plan-a.md")
        root.write_state("docs/06-plans/plan-a.md", current_phase=1)
        out = run_guide(["sweep-dps", "--root", root.root, "--dev-guide", _fixture("dev-guide.md"),
                          "--plans", root.path("docs", "06-plans", "plan-a.md")])
        data = json.loads(out.stdout)
        self.assertEqual(data["plans_swept"], 1)
        self.assertEqual(data["open_blocking"], 1)

    def test_sweep_dps_dev_guide_with_no_state_file(self):
        root = self.mkroot()
        out = run_guide(["sweep-dps", "--root", root.root, "--dev-guide", _fixture("dev-guide.md")])
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["plans_swept"], 0)

    def test_sweep_dps_dev_guide_with_null_plan_file(self):
        root = self.mkroot()
        root.write_state(None, current_phase=1, phase_step="plan")
        out = run_guide(["sweep-dps", "--root", root.root, "--dev-guide", _fixture("dev-guide.md")])
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["plans_swept"], 0)
        self.assertEqual(data["missing"], [])

    def test_sweep_dps_verify_report_blocks_are_parsed(self):
        out = run_guide(["sweep-dps", "--verify-report", _fixture("report-a.md")])
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["reports_swept"], 1)
        # DP-001 is the "-- Already resolved" reference form: not a live DP
        self.assertEqual(sorted(d["id"] for d in data["dps"]), ["DP-003", "DP-004"])
        self.assertEqual(data["open_blocking"], 1)
        self.assertEqual(data["open_recommended"], 1)
        self.assertEqual({d["source"] for d in data["dps"]}, {"verify-report"})

    def test_sweep_dps_report_dp_resolved_by_chosen_or_by_plan_title(self):
        out = run_guide(["sweep-dps", "--plans", _fixture("plan-b.md"),
                          "--verify-report", _fixture("report-b.md")])
        data = json.loads(out.stdout)
        self.assertEqual(data["open_blocking"], 0)
        self.assertEqual(data["open_recommended"], 0)
        by_key = {(d["source"], d["id"]): d for d in data["dps"]}
        self.assertTrue(by_key[("verify-report", "DP-002")]["resolved"])   # **Chosen:** in the report
        self.assertEqual(by_key[("verify-report", "DP-001")]["resolved_via"], _fixture("plan-b.md"))

    def test_sweep_dps_new_blocking_dp_reusing_resolved_title_stays_open(self):
        plan_b = _fixture_text("plan-b.md")
        import re as _re
        m = _re.search(r"^### \[(DP-\d+)\] (.+?)(?: \((?:blocking|recommended)\))?$", plan_b, _re.M)
        title = m.group(2).strip()
        with tempfile.TemporaryDirectory() as d:
            rep = os.path.join(d, "report.md")
            with open(rep, "w", encoding="utf-8") as f:
                f.write("## Decisions\n\n### [DP-099] " + title + " (blocking)\n\n"
                        "**Context:** a different concern\n**Options:**\n- A: x\n- B: y\n"
                        "**Recommendation:** A\n")
            out = run_guide(["sweep-dps", "--plans", _fixture("plan-b.md"), "--verify-report", rep])
            data = json.loads(out.stdout)
            self.assertEqual(data["open_blocking"], 1)

    def test_sweep_dps_same_id_in_plan_and_report_are_distinct(self):
        out = run_guide(["sweep-dps", "--plans", _fixture("plan-a.md"),
                          "--verify-report", _fixture("report-b.md")])
        data = json.loads(out.stdout)
        dp1 = [d for d in data["dps"] if d["id"] == "DP-001"]
        self.assertEqual(len(dp1), 2)
        self.assertEqual({d["file"] for d in dp1}, {_fixture("plan-a.md"), _fixture("report-b.md")})

    def test_sweep_dps_real_path_run_phase_plan_resolved(self):
        plan = os.path.join(REPO, "docs", "06-plans", "2026-09-24-run-phase-state-script-plan.md")
        if not os.path.isfile(plan):
            self.skipTest("real-path plan not present in this checkout")
        out = run_guide(["sweep-dps", "--plans", plan])
        data = json.loads(out.stdout)
        self.assertEqual(data["open_blocking"], 0)
        self.assertEqual(data["open_recommended"], 0)
        dp1 = next(d for d in data["dps"] if d["id"] == "DP-001")
        self.assertTrue(dp1["resolved"])

    def test_sweep_dps_real_path_verifier_report_resolved_via_plan(self):
        plan = os.path.join(REPO, "docs", "06-plans", "2026-09-24-afk-absorbs-self-pacing-plan.md")
        report = os.path.join(REPO, ".claude", "reviews", "plan-verifier-2026-09-24-140253.md")
        if not (os.path.isfile(plan) and os.path.isfile(report)):
            self.skipTest("real-path plan/report not present in this checkout")
        out = run_guide(["sweep-dps", "--plans", plan, "--verify-report", report])
        data = json.loads(out.stdout)
        # The report still carries DP-002 with **Recommendation:** — it was answered
        # in the plan (same title), so it must not surface as open.
        self.assertEqual(data["open_blocking"], 0, data)
        rep = [d for d in data["dps"] if d["source"] == "verify-report"]
        self.assertEqual([d["id"] for d in rep], ["DP-002"])
        self.assertEqual(rep[0]["resolved_via"], plan)

    # ---- unit-signals ----

    def test_unit_signals_plan_b_verified_one_marker(self):
        out = run_guide(["unit-signals", "--plan", _fixture("plan-b.md")])
        data = json.loads(out.stdout)
        self.assertTrue(data["verified"])
        self.assertEqual(data["verdict"], "approved")
        self.assertEqual(data["checkpoint_markers"], ["1"])

    def test_unit_signals_plan_a_not_verified_reports_open_dps(self):
        out = run_guide(["unit-signals", "--plan", _fixture("plan-a.md")])
        data = json.loads(out.stdout)
        self.assertFalse(data["verified"])
        self.assertEqual(data["checkpoint_markers"], [])
        self.assertEqual(data["open_dps"]["open_blocking"], 1)
        self.assertEqual(data["open_dps"]["open_recommended"], 1)
        self.assertIn("src/foundation.py", data["files"])

    def test_unit_signals_revised_counts_as_verified(self):
        data = json.loads(run_guide(["unit-signals", "--plan", _fixture("plan-revised.md")]).stdout)
        self.assertEqual(data["verdict"], "revised")
        self.assertTrue(data["verified"])

    def test_unit_signals_partial_is_not_verified_and_ignores_verdict_outside_section(self):
        data = json.loads(run_guide(["unit-signals", "--plan", _fixture("plan-partial.md")]).stdout)
        self.assertEqual(data["verdict"], "partial")
        self.assertFalse(data["verified"])

    def test_unit_signals_verification_section_without_verdict(self):
        data = json.loads(run_guide(["unit-signals", "--plan", _fixture("plan-noverdict.md")]).stdout)
        self.assertIsNone(data["verdict"])
        self.assertFalse(data["verified"])
        self.assertEqual(data["open_dps"]["dps"], [])

    def test_unit_signals_files_dedup_across_tasks_in_order(self):
        data = json.loads(run_guide(["unit-signals", "--plan", _fixture("plan-revised.md")]).stdout)
        self.assertEqual(data["files"], ["src/shared.py", "src/one.py", "src/two.py"])

    def test_unit_signals_missing_plan_fails(self):
        out = run_guide(["unit-signals", "--plan", _fixture("does-not-exist.md")])
        self.assertEqual(out.returncode, 3)

    def test_unit_signals_verify_report_dps_count(self):
        out = run_guide(["unit-signals", "--plan", _fixture("plan-b.md"),
                          "--verify-report", _fixture("report-a.md")])
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["open_dps"]["open_blocking"], 1)
        self.assertEqual(data["open_dps"]["reports_swept"], 1)

    def test_unit_signals_missing_verify_report_fails(self):
        out = run_guide(["unit-signals", "--plan", _fixture("plan-b.md"),
                          "--verify-report", _fixture("no-report.md")])
        self.assertEqual(out.returncode, 3)

    def test_unit_signals_relative_plan_resolves_against_root(self):
        root = self.mkroot()
        root.copy_fixture("plan-b.md", "docs/06-plans/plan-b.md")
        out = run_guide(["unit-signals", "--root", root.root, "--plan", "docs/06-plans/plan-b.md"], cwd="/")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertTrue(json.loads(out.stdout)["verified"])

    # ---- unit-signals: stop_rows ----

    def _rows(self, args):
        out = run_guide(["unit-signals", *args])
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return {r["row"]: r for r in json.loads(out.stdout)["stop_rows"]}

    def test_stop_rows_clean_plan_has_none(self):
        self.assertEqual(self._rows(["--plan", _fixture("plan-revised.md")]), {})

    def test_stop_rows_open_blocking_dp_fires_now(self):
        rows = self._rows(["--plan", _fixture("plan-a.md")])
        self.assertEqual(rows["blocking-dp"]["fires"], "now")
        self.assertEqual([d["id"] for d in rows["blocking-dp"]["dps"]], ["DP-001"])

    def test_stop_rows_open_recommended_dp_is_not_a_stop(self):
        rows = self._rows(["--plan", _fixture("plan-a.md")])
        self.assertEqual(set(rows), {"blocking-dp", "verify-missing"})

    def test_stop_rows_verify_missing_and_partial(self):
        self.assertIn("verify-missing", self._rows(["--plan", _fixture("plan-noverdict.md")]))
        self.assertEqual(self._rows(["--plan", _fixture("plan-partial.md")])["verify-missing"]["verdict"],
                         "partial")

    def test_stop_rows_author_checkpoint_fires_after_its_task_not_now(self):
        row = self._rows(["--plan", _fixture("plan-b.md")])["author-checkpoint"]
        self.assertEqual(row["tasks"], ["1"])
        self.assertNotEqual(row["fires"], "now")

    # ---- resume-point ----

    def _resume(self, root, dev_guide=None):
        if not dev_guide:
            dev_guide = root.copy_fixture("dev-guide.md", "dev-guide.md")
        out = run_guide(["resume-point", "--root", root.root, "--dev-guide", dev_guide])
        return out.returncode, json.loads(out.stdout)

    def test_resume_point_wrong_guide_same_phase(self):
        root = self.mkroot()
        root.write_state("p.md", phase_step="done")
        other = root.copy_fixture("dev-guide.md", "other.md")
        self.assertEqual(self._resume(root, other)[1]["branch"], "guide-mismatch")

    def test_resume_missing_report_requires_verification(self):
        root = self.mkroot()
        self._state_with_report(root, "verify", "approved — missing.md")
        self.assertEqual(self._resume(root)[1]["enter_at"], "verify")

    def test_resume_point_no_state_is_init_at_locate_phase(self):
        root = self.mkroot()
        code, data = self._resume(root)
        self.assertEqual(code, 0)
        self.assertEqual(data["branch"], "init")
        self.assertEqual(data["locate_phase"]["n"], 1)
        self.assertEqual(data["remaining_phases"], 2)

    def test_resume_point_same_phase_in_progress_is_resume(self):
        root = self.mkroot()
        root.write_state("p.md", current_phase=1, phase_step="review")
        _, data = self._resume(root)
        self.assertEqual(data["branch"], "resume")
        self.assertEqual(data["phase_step"], "review")

    def test_resume_point_other_phase_in_progress_is_mismatch(self):
        root = self.mkroot()
        root.write_state("p.md", current_phase=2, phase_step="execute")
        _, data = self._resume(root)
        self.assertEqual(data["branch"], "phase-mismatch")
        self.assertEqual(data["state_phase"], 2)

    def test_resume_point_done_but_phase_unchecked_is_check_off_never_init(self):
        root = self.mkroot()
        root.write_state("p.md", current_phase=1, phase_step="done")
        _, data = self._resume(root)
        self.assertEqual(data["branch"], "check-off")

    def test_resume_point_done_and_checked_off_is_init_next(self):
        root = self.mkroot()
        guide = root.copy_fixture("dev-guide.md", "dev-guide.md")
        run_guide(["--root", root.root, "resume-point", "--dev-guide", guide])  # smoke: global --root form
        subprocess.run([sys.executable, os.path.join(REPO, "dev-workflow", "skills", "run-phase", "scripts",
                                                     "phase.py"), "check-off", "--dev-guide", guide,
                        "--phase", "1"], check=True, capture_output=True)
        root.write_state("p.md", current_phase=1, phase_step="done")
        _, data = self._resume(root, guide)
        self.assertEqual(data["branch"], "init")
        self.assertEqual(data["locate_phase"]["n"], 2)

    def test_resume_point_unusable_state_defers_to_run_phase(self):
        root = self.mkroot()
        with open(root.path(".claude", "dev-workflow-state.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        _, data = self._resume(root)
        self.assertEqual(data["branch"], "state-error")

    def _state_with_report(self, root, step, verification_report):
        state = root.write_state("p.md", current_phase=1, phase_step=step)
        state["verification_report"] = verification_report
        with open(root.path(".claude", "dev-workflow-state.json"), "w", encoding="utf-8") as f:
            json.dump(state, f)

    def test_resume_point_verify_finished_enters_at_pre_execute_gate(self):
        root = self.mkroot()
        rep = root.copy_fixture("report-a.md", ".claude/reviews/plan-verifier-x.md")
        self._state_with_report(root, "verify", "must-revise — .claude/reviews/plan-verifier-x.md")
        _, data = self._resume(root)
        self.assertEqual(data["branch"], "resume")
        # verify-plan already ran: re-dispatching it would break its one-round rule and
        # re-raise the DP the user just answered in the report
        self.assertEqual(data["enter_at"], "pre-execute-gate")
        self.assertEqual(data["verify_report"], rep)

    def test_resume_point_verify_not_finished_enters_at_verify(self):
        root = self.mkroot()
        self._state_with_report(root, "verify", None)
        _, data = self._resume(root)
        self.assertEqual(data["enter_at"], "verify")
        self.assertIsNone(data["verify_report"])

    def test_resume_point_later_step_carries_verify_report(self):
        root = self.mkroot()
        rep = root.copy_fixture("report-a.md", ".claude/reviews/plan-verifier-x.md")
        self._state_with_report(root, "review", "approved — " + rep)
        _, data = self._resume(root)
        self.assertEqual(data["enter_at"], "review")
        self.assertEqual(data["verify_report"], rep)

    def test_resume_point_all_complete(self):
        root = self.mkroot()
        guide = root.copy_fixture("dev-guide.md", "dev-guide.md")
        phase_py = os.path.join(REPO, "dev-workflow", "skills", "run-phase", "scripts", "phase.py")
        for n in ("1", "2"):
            subprocess.run([sys.executable, phase_py, "check-off", "--dev-guide", guide, "--phase", n],
                           check=True, capture_output=True)
        _, data = self._resume(root, guide)
        self.assertEqual(data["branch"], "all-complete")


if __name__ == "__main__":
    unittest.main()
