# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Behavioral tests. Run with python -B -m unittest discover -s tools/asset_quality."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

from tools.asset_quality import defect_log as log


def event(**changes):
    base = dict(task="A", family="attachment-fit", case_id="01", build="v1",
                first_detector="reviewer", area="sill", evidence=["current.png"],
                finding="Rod protrudes through support", check="end margin",
                check_outcome="missed", escape_reason="No end-on view", state="open",
                retest="Inspect both end seats", skill_version="test-1")
    return dict(base, **changes)


class HistoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "defects.jsonl"

    def test_one_case_and_reopening(self):
        action = event(build="v2", state="fixed", check_outcome="caught")
        passed = event(build="v2", evidence=["new.png"], state="verified", check_outcome="passed")
        log.append(self.path, [event(), action, passed], [])
        rows = log.read_log(self.path)
        self.assertEqual(log.summarize(rows)["cases"], 1)
        self.assertFalse(log.summarize(rows)["recurring_families"])
        self.assertFalse(log.summarize(rows)["active"])
        self.assertEqual(log.brief(rows)[0]["original_evidence"], ["current.png"])
        self.assertEqual(log.brief(rows)[0]["evidence"], ["new.png"])
        with self.assertRaises(ValueError):
            log.append(self.path, [event(build="v3")], [])
        result = log.append(self.path, [event(build="v3", state="reopened", check_outcome="caught")], [])
        self.assertEqual(result["new_signals"][0]["state"], "reopened")
        self.assertEqual(len(log.summarize(log.read_log(self.path))["active"]), 1)

    def test_multiple_tasks(self):
        q = log.append(self.path, [event(task="B", case_id="01", area="guard")], [event()])
        self.assertEqual(q["new_repeats"], ["attachment-fit"])
        self.assertEqual(q["new_signals"][0]["task"], "B")
        self.assertEqual(log.brief([event(), event(task="B")])[1]["recurring"], True)
        with self.assertRaises(ValueError):
            log.collect([self.path, self.path])

    def test_topics_do_not_merge_different_mechanisms(self):
        report = log.summarize([event(), event(task="B", family="construction")])
        self.assertEqual(report["shared_topics"]["construction"], {"A": ["01"], "B": ["01"]})
        self.assertEqual(report["first_detectors"], {"reviewer": 2})
        self.assertFalse(report["recurring_families"])

    def test_do_not_turn_a_false_alarm_into_a_recurrence(self):
        false = event(case_id="02", state="dismissed", check_outcome="false_positive")
        question = event(case_id="03", state="unverified", check_outcome="inconclusive")
        result = log.append(self.path, [event(), false, question], [])
        self.assertEqual(result["new_repeats"], [])
        self.assertEqual(result["new_signals"][-1]["check_outcome"], "false_positive")
        rows = log.brief(log.read_log(self.path))
        self.assertFalse(any(r["recurring"] for r in rows))
        self.assertEqual(rows[-1]["action"], "check detector against control")

    def test_failed_batch_and_existing_lock_leave_bytes_intact(self):
        log.append(self.path, [event()], [])
        before = self.path.read_bytes()
        for change in ({"build": "v1"}, {"family": "drift"}, {"task": "other"},
                       {"state": "verified"}, {"evidence": []}, {"first_detector": "rewritten"}):
            with self.assertRaises(ValueError):
                log.append(self.path, [event(case_id="02"), event(**change)], [])
            self.assertEqual(before, self.path.read_bytes())
        lock = self.path.with_name(self.path.name + ".lock")
        lock.touch()
        with self.assertRaises(FileExistsError):
            log.append(self.path, [event(case_id="02")], [])
        self.assertTrue(lock.exists())
        self.assertEqual(before, self.path.read_bytes())

    def test_windows_encoding_and_physical_lines(self):
        text = "ОПАСНО → Л 1\u2028and a literal separator"
        raw = json.dumps(event(finding=text, retest=text), ensure_ascii=False).encode("utf-8")
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        result = subprocess.run([sys.executable, "-B", log.__file__, "append", str(self.path),
                                 "--event", "-"], input=raw, capture_output=True, env=env, check=True)
        self.assertEqual(json.loads(result.stdout)["appended"], 1)
        self.assertEqual(log.read_log(self.path)[0]["finding"], text)
        result = subprocess.run([sys.executable, "-B", log.__file__, "check", str(self.path)],
                                capture_output=True, env=env, check=True)
        self.assertEqual(json.loads(result.stdout)["cases"], 1)
        with self.assertRaises(ValueError):
            log.decode('{"state":"open","state":"verified"}')


if __name__ == "__main__":
    unittest.main()
