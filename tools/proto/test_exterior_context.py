# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only routing on older directed worktrees."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".agents/skills/exterior-director/scripts"))
import aircraft_context as ctx


class ResumeTest(unittest.TestCase):
    def test_select_branch_instead_of_primary_or_prefix_match(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            primary, current = base / "old", base / "new main"
            primary.mkdir()
            current.mkdir()
            records = (f"worktree {primary}\0HEAD a\0branch refs/heads/main-old\0\0"
                       f"worktree {current}\0HEAD b\0branch refs/heads/main\0\0")
            with patch.object(ctx.subprocess, "run") as run:
                run.return_value.stdout = records.encode()
                self.assertEqual(ctx.main_checkout(primary), current.resolve())
                run.return_value.stdout = records.split("\0\0")[0].encode()
                self.assertTrue(ctx.context(primary, primary, "old")["errors"])

    def test_current_skills_with_local_task_history_only(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            task, main = base / "old", base / "skills"
            task.mkdir()
            for name in (*ctx.AUTHOR, *ctx.REVIEW):
                folder = main / ".agents" / "skills" / name
                folder.mkdir(parents=True)
                (folder / "SKILL.md").write_text(name)
            log = task / "defects.jsonl"
            log.write_text("untouched")
            history = dict(logs={"plane": str(log), "other": str(base / "another.jsonl")}, errors=[])
            summary = dict(cases=2, active=[{"case_id": "P-01"}], signals=[{}, {}],
                           recurring_families={"fit": []})
            with patch.object(ctx, "main_checkout", return_value=main), patch.object(
                    ctx, "read_report", side_effect=[history, summary]) as report:
                data = ctx.context(task, task, "plane")
                self.assertFalse(data["errors"])
                self.assertEqual(data["maintenance"]["active"], summary["active"])
                self.assertEqual(report.call_args.args, (main, "tools/asset_quality/defect_log.py",
                                                        "maintenance", str(log)))
                self.assertEqual(len(data["skills"]), 4)
                self.assertTrue(all(Path(r["path"]).is_relative_to(main) for r in data["skills"].values()))
            self.assertEqual(log.read_text(), "untouched")
            self.assertEqual(list(task.iterdir()), [log])
            with patch.object(ctx, "main_checkout", return_value=main), patch.object(
                    ctx, "read_report", return_value=dict(logs={}, errors=["conflicting histories"])):
                data = ctx.context(task, task, "plane")
                self.assertIn("conflicting histories", data["errors"])
                self.assertNotIn("maintenance", data)


if __name__ == "__main__":
    unittest.main()
