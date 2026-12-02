"""Run with: python -m unittest discover -s skills/engineering-lead/scripts -p "test_*.py" """

import argparse
import contextlib
import datetime
import hashlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import workers

HERE = pathlib.Path(__file__).parent


def run_watch(*args):
    out = subprocess.run(
        [sys.executable, str(HERE / "watch.py"), *args],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    return out.returncode, json.loads(out.stdout)


def py_cmd(code):
    return f'"{sys.executable}" -c "{code}"'


class FakeHerdr:
    def __init__(self, statuses=(), agents=(), screen_text=""):
        self.calls = []
        self.statuses = list(statuses)
        self.agents = list(agents)
        self.screen_text = screen_text

    def __call__(self, *args, timeout=60):
        self.calls.append(args)
        if args[:2] == ("agent", "get"):
            current = (
                self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
            )
            current, seq = current if isinstance(current, tuple) else (current, 1)
            return json.dumps(
                {
                    "result": {
                        "agent": {"agent_status": current, "state_change_seq": seq}
                    }
                }
            )
        if args[:2] == ("agent", "list"):
            return json.dumps({"result": {"agents": self.agents}})
        if args[:2] == ("agent", "read"):
            return self.screen_text
        if args[:2] in (("worktree", "create"), ("workspace", "create")):
            return json.dumps(
                {"result": {"workspace": {"panes": [{"pane_id": "w9:p1"}]}}}
            )
        return "{}"


def call(fn, args):
    buf = io.StringIO()
    with (
        contextlib.redirect_stdout(buf),
        mock.patch.object(workers.time, "sleep"),
        self_raises() as code,
    ):
        fn(args)
    return code.value, json.loads(buf.getvalue())


class self_raises:
    def __enter__(self):
        return self

    def __exit__(self, kind, err, tb):
        if kind is SystemExit:
            self.value = err.code
            return True
        return False


class WatchTest(unittest.TestCase):
    def test_null_reviews_still_reports_a_push(self):
        cmd = py_cmd('print(\'{\\"head\\": \\"b\\", \\"reviews\\": null}\')')
        code, event = run_watch(
            "pr", "--cmd", cmd, "--head", "a", "--seen", "0", "--interval", "0"
        )
        self.assertEqual((code, event["event"], event["reviews"]), (0, "pushed", 0))

    def test_a_pair_is_quiet_only_when_both_workers_are(self):
        import watch

        self.assertFalse(
            watch.all_quiet({"t1-coder": "idle", "t1-reviewer": "working"})
        )
        self.assertTrue(watch.all_quiet({"t1-coder": "idle", "t1-reviewer": "done"}))
        self.assertFalse(watch.all_quiet({}))

    def test_a_broken_pr_command_is_reported_not_waited_out(self):
        cmd = py_cmd("print('not json')")
        code, event = run_watch(
            "pr",
            "--cmd",
            cmd,
            "--head",
            "a",
            "--seen",
            "0",
            "--interval",
            "0",
            "--timeout",
            "30",
        )
        self.assertEqual((code, event["event"]), (1, "unreadable"))

    def test_an_approval_already_on_the_head_is_reported_at_start(self):
        cmd = py_cmd(
            'print(\'{\\"head\\": \\"a\\", \\"reviews\\": [{\\"commit\\": \\"a\\", \\"state\\": \\"APPROVED\\"}]}\')'
        )
        code, event = run_watch(
            "pr", "--cmd", cmd, "--head", "a", "--seen", "1", "--interval", "0"
        )
        self.assertEqual(
            (code, event["event"], event["already"]), (0, "reviewed", True)
        )

    def test_an_approval_of_an_older_head_is_not_reported_at_start(self):
        cmd = py_cmd(
            'print(\'{\\"head\\": \\"a\\", \\"reviews\\": [{\\"commit\\": \\"old\\", \\"body\\": \\"Verdict: approve old\\"}]}\')'
        )
        code, event = run_watch(
            "pr",
            "--cmd",
            cmd,
            "--head",
            "a",
            "--seen",
            "1",
            "--interval",
            "0",
            "--timeout",
            "1",
        )
        self.assertEqual((code, event["event"]), (1, "timeout"))

    def test_changes_requested_already_seen_is_not_reported_again(self):
        cmd = py_cmd(
            'print(\'{\\"head\\": \\"a\\", \\"reviews\\": [{\\"commit\\": \\"a\\", \\"body\\": \\"Verdict: changes requested\\"}]}\')'
        )
        code, event = run_watch(
            "pr",
            "--cmd",
            cmd,
            "--head",
            "a",
            "--seen",
            "1",
            "--interval",
            "0",
            "--timeout",
            "1",
        )
        self.assertEqual((code, event["event"]), (1, "timeout"))

    def test_the_next_watch_waits_for_a_log_line_after_an_event(self):
        import os

        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "retros.md")
            pathlib.Path(log).write_text("start\n", encoding="utf-8")
            result = os.path.join(d, "coder-1.md")
            pathlib.Path(result).write_text("done\n", encoding="utf-8")
            code, event = run_watch(
                "file", "--path", result, "--log", log, "--interval", "0"
            )
            self.assertEqual((code, event["event"]), (0, "written"))
            code, event = run_watch(
                "file", "--path", result, "--log", log, "--interval", "0"
            )
            self.assertEqual((code, event["event"]), (1, "unlogged"))
            other = os.path.join(d, "other-coder-1.md")
            pathlib.Path(other).write_text("done\n", encoding="utf-8")
            code, event = run_watch(
                "file", "--path", other, "--log", log, "--interval", "0"
            )
            self.assertEqual(
                (code, event["event"]), (0, "written"), "another task is not blocked"
            )
            with open(log, "a", encoding="utf-8") as f:
                f.write("- round 1 done\n")
            code, event = run_watch(
                "file", "--path", result, "--log", log, "--interval", "0"
            )
            self.assertEqual(
                (code, event["event"]),
                (0, "written"),
                "a line written in the same second counts",
            )

    def test_a_push_does_not_ask_for_a_log_line(self):
        import os

        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "retros.md")
            pathlib.Path(log).write_text("start\n", encoding="utf-8")
            cmd = py_cmd('print(\'{\\"head\\": \\"b\\", \\"reviews\\": []}\')')
            _code, event = run_watch(
                "pr",
                "--cmd",
                cmd,
                "--head",
                "a",
                "--seen",
                "0",
                "--log",
                log,
                "--interval",
                "0",
            )
            self.assertEqual(event["event"], "pushed")
            _code, event = run_watch(
                "pr",
                "--cmd",
                cmd,
                "--head",
                "a",
                "--seen",
                "0",
                "--log",
                log,
                "--interval",
                "0",
            )
            self.assertEqual(event["event"], "pushed")

    def test_an_acked_approval_lets_the_watcher_wait(self):
        cmd = py_cmd(
            'print(\'{\\"head\\": \\"a\\", \\"reviews\\": [{\\"commit\\": \\"a\\", \\"state\\": \\"APPROVED\\"}]}\')'
        )
        code, event = run_watch(
            "pr",
            "--cmd",
            cmd,
            "--head",
            "a",
            "--seen",
            "1",
            "--acked",
            "a",
            "--interval",
            "0",
            "--timeout",
            "1",
        )
        self.assertEqual((code, event["event"]), (1, "timeout"))

    def test_stamps_live_in_one_file_beside_the_log(self):
        import os

        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "retros.md")
            pathlib.Path(log).write_text("start\n", encoding="utf-8")
            for name in ("coder-1.md", "coder-2.md"):
                result = os.path.join(d, name)
                pathlib.Path(result).write_text("done\n", encoding="utf-8")
                run_watch("file", "--path", result, "--log", log, "--interval", "0")
            stamps = json.loads(
                pathlib.Path(d, ".watch-stamps.json").read_text(encoding="utf-8")
            )
            self.assertEqual(len(stamps), 2)
            self.assertTrue(all(k.startswith("retros.md:") for k in stamps))
            self.assertEqual(
                sorted(os.listdir(d)),
                [".watch-stamps.json", "coder-1.md", "coder-2.md", "retros.md"],
            )

    def test_an_old_stamp_file_is_moved_into_the_shared_one(self):
        import os

        import watch

        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "retros.md")
            pathlib.Path(log).write_text("start\n", encoding="utf-8")
            result = os.path.join(d, "coder-1.md")
            pathlib.Path(result).write_text("done\n", encoding="utf-8")
            legacy = watch.LogGate(log, result).legacy
            pathlib.Path(legacy).write_text(
                f"{os.path.getsize(log)}\n", encoding="utf-8"
            )
            code, event = run_watch(
                "file", "--path", result, "--log", log, "--interval", "0"
            )
            self.assertEqual(
                (code, event["event"]), (1, "unlogged"), "the old stamp still gates"
            )
            self.assertFalse(os.path.exists(legacy))
            self.assertIn(
                watch.LogGate(log, result).key,
                json.loads(
                    pathlib.Path(d, ".watch-stamps.json").read_text(encoding="utf-8")
                ),
            )

    def test_a_newer_old_stamp_replaces_the_shared_one(self):
        import watch

        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "retros.md")
            pathlib.Path(log).write_text("a\n", encoding="utf-8")
            gate = watch.LogGate(log, "target")
            gate.close_stage()
            with open(log, "a", encoding="utf-8") as f:
                f.write("b\n")
            pathlib.Path(gate.legacy).write_text(
                f"{os.path.getsize(log)}\n", encoding="utf-8"
            )
            self.assertFalse(gate.logged())
            self.assertFalse(os.path.exists(gate.legacy))

    def test_an_unreadable_old_stamp_is_dropped(self):
        import watch

        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "retros.md")
            pathlib.Path(log).write_text("a\n", encoding="utf-8")
            gate = watch.LogGate(log, "target")
            pathlib.Path(gate.legacy).write_text("garbage\n", encoding="utf-8")
            self.assertTrue(gate.logged())
            self.assertFalse(os.path.exists(gate.legacy))

    def test_every_old_marker_beside_the_log_is_swept(self):
        import watch

        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "retros.md")
            pathlib.Path(log).write_text("a\n", encoding="utf-8")
            for i in range(3):
                pathlib.Path(watch.LogGate(log, f"other-{i}").legacy).write_text(
                    "1\n", encoding="utf-8"
                )
            self.assertTrue(watch.LogGate(log, "target").logged())
            self.assertEqual(sorted(os.listdir(d)), [".watch-stamps.json", "retros.md"])

    def test_a_stamp_is_dropped_once_its_stage_is_logged(self):
        import watch

        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "retros.md")
            pathlib.Path(log).write_text("a\n", encoding="utf-8")
            gate = watch.LogGate(log, "target")
            gate.close_stage()
            self.assertFalse(gate.logged())
            with open(log, "a", encoding="utf-8") as f:
                f.write("- round 1\n")
            self.assertTrue(gate.logged())
            self.assertNotIn(gate.key, gate.read())


class WorkersTest(unittest.TestCase):
    def args(self, **kw):
        return argparse.Namespace(**kw)

    def test_refuses_the_home_folder(self):
        fake = FakeHerdr()
        with mock.patch.object(workers, "herdr", fake):
            code, event = call(
                workers.spawn, self.args(repo=str(pathlib.Path.home()), max=None)
            )
        self.assertEqual(fake.calls, [])
        self.assertEqual((code, event["event"]), (2, "refused"))

    def test_refuses_a_folder_that_is_not_a_repository(self):
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", FakeHerdr()),
        ):
            _code, event = call(workers.spawn, self.args(repo=d, max=None))
        self.assertEqual(event["reason"], "not a Git repository")

    def test_refuses_to_start_past_the_cap(self):
        fake = FakeHerdr(agents=[{"name": "a"}, {"name": "b"}])
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
        ):
            (pathlib.Path(d) / ".git").mkdir()
            code, event = call(workers.spawn, self.args(repo=d, max=2))
        self.assertEqual((code, event["event"]), (1, "over_cap"))
        self.assertNotIn("worktree", [c[0] for c in fake.calls])

    def test_spawn_passes_a_forward_slash_path_and_starts_the_named_agent(self):
        fake = FakeHerdr(statuses=["idle"])
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
        ):
            (pathlib.Path(d) / ".git").mkdir()
            code, event = call(
                workers.spawn,
                self.args(
                    repo=d,
                    branch="t",
                    base="main",
                    label="t1",
                    name="t1-coder",
                    max=None,
                ),
            )
        create = next(c for c in fake.calls if c[0] == "worktree")
        self.assertNotIn("\\", create[create.index("--cwd") + 1])
        self.assertIn(
            ("agent", "start", "t1-coder", "--kind", "claude", "--pane", "w9:p1"),
            fake.calls,
        )
        self.assertEqual((code, event["event"]), (0, "started"))

    def test_spawn_reports_a_prompt_only_the_user_may_answer(self):
        fake = FakeHerdr(statuses=["blocked"], screen_text="Do you trust this folder?")
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
        ):
            (pathlib.Path(d) / ".git").mkdir()
            code, event = call(
                workers.spawn,
                self.args(
                    repo=d,
                    branch="t",
                    base="main",
                    label="t1",
                    name="t1-coder",
                    max=None,
                ),
            )
        self.assertEqual((code, event["event"]), (1, "blocked"))
        self.assertIn("trust", event["screen"])

    def test_brief_text_reaches_herdr_unchanged(self):
        fake = FakeHerdr(statuses=["working"])
        brief = "Read C:/work/$id-brief.md and /metrics/config first."
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
        ):
            f = pathlib.Path(d) / "brief.md"
            f.write_text(brief, encoding="utf-8")
            code, event = call(
                workers.send,
                self.args(
                    worker="t1-coder", brief_file=str(f), slash="poteto-mode", settle=1
                ),
            )
        self.assertIn(
            ("agent", "prompt", "t1-coder", "/poteto-mode " + brief), fake.calls
        )
        self.assertEqual((code, event["event"]), (0, "working"))

    def send_with(self, fake, brief, started):
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
            mock.patch.object(workers, "wait_started", side_effect=started),
        ):
            f = pathlib.Path(d) / "brief.md"
            f.write_text(brief, encoding="utf-8")
            return call(
                workers.send,
                self.args(
                    worker="t1-coder", brief_file=str(f), slash="poteto-mode", settle=1
                ),
            )

    def enters(self, fake):
        return sum(1 for c in fake.calls if c[:2] == ("agent", "send-keys"))

    @staticmethod
    def claude_screen(transcript, input_line):
        rule = "\u2500" * 40
        return f"{transcript}\n\n{rule}\n\u276f {input_line}\n{rule}\n  auto mode on"

    def test_a_brief_left_in_the_input_box_gets_one_more_enter(self):
        fake = FakeHerdr(
            statuses=[("done", 7)],
            screen_text=self.claude_screen(
                "Earlier output", "/poteto-mode Fix the retry that doubles rows"
            ),
        )
        _code, event = self.send_with(
            fake,
            "Fix the retry that doubles rows",
            [("done", False), ("working", True)],
        )
        self.assertEqual((self.enters(fake), event["event"]), (2, "working"))

    def test_a_brief_only_in_the_transcript_gets_no_extra_enter(self):
        screen_text = self.claude_screen(
            "\u276f /poteto-mode Fix the retry that doubles rows\nWorking on it...", ""
        )
        fake = FakeHerdr(statuses=[("done", 7)], screen_text=screen_text)
        code, event = self.send_with(
            fake, "Fix the retry that doubles rows", [("done", False)]
        )
        self.assertEqual(
            (self.enters(fake), code, event["event"]), (1, 1, "not_started")
        )

    def test_a_long_brief_shown_as_pasted_text_gets_one_more_enter(self):
        fake = FakeHerdr(
            statuses=[("done", 7)],
            screen_text=self.claude_screen("", "[Pasted text #1 +40 lines]"),
        )
        _code, event = self.send_with(
            fake,
            "Fix the retry\nthen run the suite",
            [("done", False), ("working", True)],
        )
        self.assertEqual((self.enters(fake), event["event"]), (2, "working"))

    def test_a_suggestion_in_the_input_box_gets_no_enter(self):
        fake = FakeHerdr(
            statuses=[("done", 7)],
            screen_text=self.claude_screen("", "run the tests again"),
        )
        _code, event = self.send_with(fake, "Fix the retry", [("done", False)])
        self.assertEqual((self.enters(fake), event["event"]), (1, "not_started"))

    def test_a_missing_state_counter_stops_before_sending(self):
        fake = FakeHerdr(statuses=[("done", None)])
        code, event = self.send_with(fake, "Fix the retry", [])
        self.assertEqual((code, event["event"]), (1, "failed"))
        self.assertNotIn("prompt", [c[1] for c in fake.calls if len(c) > 1])

    def test_a_turn_finished_after_the_send_counts_as_started(self):
        fake = FakeHerdr(statuses=[("done", 7)])
        code, event = self.send_with(fake, "Fix the retry", [("done", True)])
        self.assertEqual((self.enters(fake), code, event["event"]), (1, 0, "working"))

    def test_done_from_the_previous_round_is_not_taken_as_started(self):
        fake = FakeHerdr(statuses=[("done", 7)])
        with (
            mock.patch.object(workers, "herdr", fake),
            mock.patch.object(workers.time, "sleep"),
            mock.patch.object(workers.time, "time", side_effect=[0, 0, 100]),
        ):
            self.assertEqual(workers.wait_started("t1-coder", 7, 1), ("done", False))

    def test_done_after_a_new_state_change_is_taken_as_started(self):
        fake = FakeHerdr(statuses=[("done", 8)])
        with mock.patch.object(workers, "herdr", fake):
            self.assertEqual(workers.wait_started("t1-coder", 7, 1), ("done", True))

    def test_an_empty_brief_is_refused_before_anything_is_sent(self):
        fake = FakeHerdr()
        code, event = self.send_with(fake, "  \n", [])
        self.assertEqual((code, event["event"], fake.calls), (2, "refused", []))

    def test_spawn_without_a_live_agent_reports_failure(self):
        fake = FakeHerdr(statuses=[None])
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
            mock.patch.object(workers, "wait_for", return_value=None),
        ):
            (pathlib.Path(d) / ".git").mkdir()
            code, event = call(
                workers.spawn,
                self.args(
                    repo=d,
                    branch="t",
                    base="main",
                    label="t1",
                    name="t1-coder",
                    max=None,
                ),
            )
        self.assertEqual((code, event["event"]), (1, "failed"))

    def test_an_unreadable_agent_list_fails_closed(self):
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", lambda *a, **k: '{"result": null}'),
        ):
            (pathlib.Path(d) / ".git").mkdir()
            code, event = call(workers.spawn, self.args(repo=d, max=4))
        self.assertEqual((code, event["event"]), (1, "failed"))

    def test_list_does_not_match_a_longer_task_id(self):
        agents = [{"name": "t1-coder"}, {"name": "t10-coder"}, {"name": "t1"}]
        with mock.patch.object(workers, "herdr", FakeHerdr(agents=agents)):
            _code, out = call(workers.list_workers, self.args(task="t1", max=None))
        self.assertEqual(sorted(w["name"] for w in out["workers"]), ["t1", "t1-coder"])

    def test_list_shows_only_the_task_workers_and_flags_the_cap(self):
        agents = [
            {"name": "t1-coder", "agent_status": "idle"},
            {"name": "t2-coder"},
            {"agent_status": "working"},
        ]
        with mock.patch.object(workers, "herdr", FakeHerdr(agents=agents)):
            code, out = call(workers.list_workers, self.args(task="t1", max=2))
        self.assertEqual([w["name"] for w in out["workers"]], ["t1-coder"])
        self.assertEqual((code, out["live"]), (1, 3))

    def test_handoff_refuses_a_linked_worktree(self):
        fake = FakeHerdr()
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
        ):
            (pathlib.Path(d) / ".git").write_text(
                "gitdir: /repo/.git/worktrees/x\n", encoding="utf-8"
            )
            code, event = call(
                workers.handoff,
                self.args(
                    repo=d,
                    name="lead-2",
                    resume=".pm/state.md",
                    previous=None,
                    settle=1,
                ),
            )
        self.assertEqual((code, event["event"], fake.calls), (2, "refused", []))
        self.assertIn("linked worktree", event["reason"])

    def test_handoff_refuses_a_folder_that_is_not_a_repository(self):
        fake = FakeHerdr()
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
        ):
            code, event = call(
                workers.handoff,
                self.args(
                    repo=d,
                    name="lead-2",
                    resume=".pm/state.md",
                    previous=None,
                    settle=1,
                ),
            )
        self.assertEqual(
            (code, event["reason"], fake.calls), (2, "not a Git repository", [])
        )

    def test_handoff_starts_the_lead_in_the_main_checkout_with_the_resume_command(self):
        fake = FakeHerdr(statuses=[("idle", 1), ("idle", 1), ("working", 2)])
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
        ):
            (pathlib.Path(d) / ".git").mkdir()
            code, event = call(
                workers.handoff,
                self.args(
                    repo=d,
                    name="lead-2",
                    resume=".pm/state.md",
                    previous="lead-1",
                    settle=1,
                ),
            )
        create = next(c for c in fake.calls if c[:2] == ("workspace", "create"))
        self.assertEqual(
            create[create.index("--cwd") + 1], pathlib.Path(d).resolve().as_posix()
        )
        self.assertIn(
            ("agent", "start", "lead-2", "--kind", "claude", "--pane", "w9:p1"),
            fake.calls,
        )
        self.assertIn(
            (
                "agent",
                "prompt",
                "lead-2",
                "/engineering-lead resume .pm/state.md --previous lead-1",
            ),
            fake.calls,
        )
        self.assertEqual((code, event["event"]), (0, "started"))

    def test_handoff_reports_a_prompt_only_the_user_may_answer(self):
        fake = FakeHerdr(statuses=["blocked"], screen_text="Do you trust this folder?")
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
        ):
            (pathlib.Path(d) / ".git").mkdir()
            code, event = call(
                workers.handoff,
                self.args(
                    repo=d,
                    name="lead-2",
                    resume=".pm/state.md",
                    previous=None,
                    settle=1,
                ),
            )
        self.assertEqual((code, event["event"]), (1, "blocked"))
        self.assertNotIn("prompt", [c[1] for c in fake.calls if len(c) > 1])

    def test_handoff_reports_a_resume_that_did_not_start(self):
        fake = FakeHerdr(statuses=[("idle", 1)])
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(workers, "herdr", fake),
            mock.patch.object(workers, "wait_started", return_value=("idle", False)),
        ):
            (pathlib.Path(d) / ".git").mkdir()
            code, event = call(
                workers.handoff,
                self.args(
                    repo=d,
                    name="lead-2",
                    resume=".pm/state.md",
                    previous=None,
                    settle=1,
                ),
            )
        self.assertEqual((code, event["event"]), (1, "not_started"))


def run_lesson(*args):
    out = subprocess.run(
        [sys.executable, str(HERE / "lesson.py"), *args],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    return out.returncode, out.stdout


class LessonTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.log = os.path.join(self.dir.name, "retros.md")

    def tearDown(self):
        self.dir.cleanup()

    def text(self):
        return pathlib.Path(self.log).read_text(encoding="utf-8")

    def add(self, *extra):
        return run_lesson(
            "add",
            "--log",
            self.log,
            "--task",
            "t1",
            "--where",
            "a script",
            "--change",
            "check it",
            "--text",
            "It broke.",
            *extra,
        )

    def test_add_numbers_after_the_highest_lesson(self):
        pathlib.Path(self.log).write_text(
            "2026-01-01 t0 lesson 7: Old. Next action: none / x / open\nfree text",
            encoding="utf-8",
        )
        code, _ = self.add("--repeats", "7")
        self.assertEqual(code, 0)
        last = self.text().splitlines()[-1]
        self.assertRegex(
            last,
            r"^\d{4}-\d\d-\d\d t1 lesson 8: Repeats lesson 7\. It broke\. Next action: a script / check it / open$",
        )
        self.assertIn("free text\n", self.text(), "the existing log is kept")

    def test_the_first_lesson_is_one(self):
        self.add()
        self.assertIn(" t1 lesson 1: It broke. Next action:", self.text())

    def test_an_empty_destination_is_refused(self):
        code, _ = run_lesson(
            "add",
            "--log",
            self.log,
            "--task",
            "t1",
            "--where",
            " ",
            "--change",
            "x",
            "--text",
            "y",
        )
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(self.log))

    def test_round_line(self):
        run_lesson(
            "round",
            "--log",
            self.log,
            "--task",
            "t1",
            "--round",
            "2",
            "--verdict",
            "approved",
            "--sha",
            "abc123",
        )
        self.assertRegex(
            self.text(), r"^\d{4}-\d\d-\d\d t1 round 2: approved on abc123\n$"
        )

    def test_done_closes_one_open_lesson_and_open_lists_the_rest(self):
        self.add()
        self.add()
        self.assertEqual(
            run_lesson("done", "--log", self.log, "--n", "1", "--ref", "#12")[0], 0
        )
        lines = self.text().splitlines()
        self.assertTrue(
            lines[0].endswith("Next action: a script / check it / done #12")
        )
        self.assertTrue(lines[1].endswith("/ open"))
        self.assertEqual(
            run_lesson("open", "--log", self.log)[1], "2\tt1\ta script\tcheck it\n"
        )

    def test_done_on_a_missing_or_closed_lesson_fails(self):
        self.add()
        run_lesson("done", "--log", self.log, "--n", "1", "--ref", "#12")
        before = self.text()
        self.assertEqual(
            run_lesson("done", "--log", self.log, "--n", "1", "--ref", "#13")[0], 1
        )
        self.assertEqual(
            run_lesson("done", "--log", self.log, "--n", "5", "--ref", "#13")[0], 1
        )
        self.assertEqual(self.text(), before)


if __name__ == "__main__":
    unittest.main()


def run_retention(*args):
    out = subprocess.run(
        [sys.executable, str(HERE / "retention.py"), *args],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    return out.returncode, out.stdout


def tree_hash(root):
    h = hashlib.sha256()
    for r, ds, fs in sorted(os.walk(root)):
        ds.sort()
        for n in sorted(fs):
            p = os.path.join(r, n)
            st = os.lstat(p)
            h.update(f"{os.path.relpath(p, root)} {st.st_mtime_ns}".encode())
            if not os.path.islink(p):
                h.update(pathlib.Path(p).read_bytes())
    return h.hexdigest()


def tree(root):
    return sorted(
        os.path.relpath(os.path.join(r, n), root)
        for r, ds, fs in os.walk(root)
        for n in ds + fs
    )


SUMMARY = (
    "Goal",
    "Outcome",
    "Decisions",
    "Changes",
    "Lessons",
    "Unresolved",
    "Evidence",
)


class RetentionTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.pm = os.path.join(self.dir.name, ".pm")
        os.makedirs(self.pm)
        self.write("state.md", "# lead\n")
        self.write("retros.md", "log\n")
        self.write("retros.md.abc123.watched", "5\n")
        self.config("")

    def config(self, text):
        self.write("retention.yaml", "recent_hours: 0\n" + text)

    def tearDown(self):
        self.dir.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.pm, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        pathlib.Path(path).write_text(text, encoding="utf-8")
        return path

    def task(self, name, state, **files):
        self.write(f"{name}/state.md", f"# {name}: t\n\n{state}\n")
        for rel, text in files.items():
            self.write(f"{name}/{rel}", text)

    def closed(self, name, **files):
        self.task(
            name, "step: 8   status: closed\nCLOSED 2020-01-01 merged #1", **files
        )

    def plan(self):
        code, out = run_retention("plan", "--pm", self.pm, "--json")
        self.assertEqual(code, 0, out)
        return {os.path.relpath(i["path"], self.pm): i for i in json.loads(out)}

    def test_protections(self):
        self.task("active", "step: 4   status: active")
        self.task("unclear", "step: 8   status: active\nCLOSED 2020-01-01")
        self.closed("incident", **{"notes.md": "x"})
        self.write(
            "incident/state.md", "status: closed\nCLOSED 2020-01-01\nincident: open\n"
        )
        self.closed("marked", KEEP="")
        self.write("nostate/notes.md", "x")
        self.task("ready", "step: 7   status: merge-ready")
        self.task("nostatus", "step: 7")
        self.closed("recent")
        self.write(
            "recent/state.md",
            f"status: closed\nCLOSED {datetime.datetime.now().astimezone().date()}\n",
        )
        items = self.plan()
        for rel in (
            "state.md",
            "retros.md",
            "active",
            "unclear",
            "incident",
            "marked",
            "nostate",
            "recent",
            "ready",
            "nostatus",
        ):
            self.assertEqual(items[rel]["class"], "keep", rel)
        self.assertEqual(items["retros.md.abc123.watched"]["class"], "temp")
        self.assertIn("merge-ready", items["ready"]["reason"])
        self.assertIn("no state.md", items["nostate"]["reason"])
        self.assertIn("unreadable", items["nostatus"]["reason"])

    def test_a_path_a_running_process_uses_is_kept(self):
        self.closed("busy", **{"data.txt": "x"})
        busy = os.path.join(self.pm, "busy", "data.txt")
        proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)", busy]
        )
        try:
            self.assertIn("running process", self.plan()["busy"]["reason"])
        finally:
            proc.kill()
            proc.wait()

    def test_a_checkout_with_uncommitted_work_is_kept(self):
        self.closed("lane")
        repo = os.path.join(self.pm, "lane", "wt")
        subprocess.run(["git", "init", "-q", repo], check=True)
        pathlib.Path(repo, "f").write_text("x", encoding="utf-8")
        subprocess.run(["git", "-C", repo, "add", "f"], check=True)
        item = self.plan()["lane"]
        self.assertEqual(item["class"], "keep")
        self.assertIn("uncommitted", item["reason"])

    def test_temp_files_inside_a_checkout_are_left_to_git(self):
        self.closed("lane", **{"run.pid": "1"})
        repo = os.path.join(self.pm, "lane", "wt")
        subprocess.run(["git", "init", "-q", repo], check=True)
        pathlib.Path(repo, "x.tmp").write_text("x", encoding="utf-8")
        items = self.plan()
        self.assertEqual(items["lane/run.pid"]["class"], "temp")
        self.assertNotIn("lane/wt/x.tmp", items)

    def git_repo(self, path):
        subprocess.run(["git", "init", "-q", "-b", "main", path], check=True)
        for k, v in (("user.name", "t"), ("user.email", "t@example.com")):
            subprocess.run(["git", "-C", path, "config", k, v], check=True)

    def test_temp_files_under_a_keep_mark_stay(self):
        self.closed("t1", **{"ev/.keep": "", "ev/proof.tmp": "p", "run.tmp": "r"})
        items = self.plan()
        self.assertNotIn("t1/ev/proof.tmp", items)
        self.assertEqual(items["t1/run.tmp"]["class"], "temp")

    def test_incident_evidence_is_kept(self):
        self.closed("t1", **{"incident-timeline.md": "x"})
        self.config("keep_days: 0\n")
        self.write("archive/t1.md", "".join(f"## {h}\nx\n" for h in SUMMARY))
        run_retention("apply", "--pm", self.pm)
        self.assertTrue(
            os.path.exists(os.path.join(self.pm, "t1", "incident-timeline.md"))
        )

    def test_a_file_a_process_holds_open_is_kept(self):
        log = self.write("pf-port-forward.log", "")
        proc = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import sys, time; f = open(sys.argv[1], 'a'); time.sleep(30)",
                "x",
            ],
            stdin=subprocess.DEVNULL,
        )
        proc.kill()
        proc.wait()
        with open(log, "a") as held:
            proc = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(30)"], stdout=held
            )
            try:
                self.assertEqual(self.plan()["pf-port-forward.log"]["class"], "keep")
            finally:
                proc.kill()
                proc.wait()

    def test_a_relative_process_argument_is_matched(self):
        self.closed("busy", **{"r.md": "x"})
        proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)", ".pm/busy/r.md"],
            cwd=self.dir.name,
        )
        try:
            self.assertIn("running process", self.plan()["busy"]["reason"])
        finally:
            proc.kill()
            proc.wait()

    def test_a_stash_in_a_clone_is_kept(self):
        self.closed("lane")
        repo = os.path.join(self.pm, "lane", "wt")
        self.git_repo(repo)
        pathlib.Path(repo, "f").write_text("x", encoding="utf-8")
        subprocess.run(["git", "-C", repo, "add", "f"], check=True)
        subprocess.run(["git", "-C", repo, "commit", "-qm", "x"], check=True)
        pathlib.Path(repo, "f").write_text("y", encoding="utf-8")
        subprocess.run(["git", "-C", repo, "stash", "-q"], check=True)
        reason = self.plan()["lane"]["reason"]
        self.assertTrue("stash" in reason or "remote" in reason, reason)
        subprocess.run(["git", "-C", repo, "remote", "add", "o", repo], check=True)
        subprocess.run(["git", "-C", repo, "fetch", "-q", "o"], check=True)
        self.assertIn("stash", self.plan()["lane"]["reason"])

    def test_a_task_an_open_task_refers_to_is_kept(self):
        self.closed("base-fix")
        self.task("follow-up", "status: active\ndepends on base-fix")
        self.assertIn("follow-up", self.plan()["base-fix"]["reason"])

    def test_a_task_whose_branch_still_exists_is_kept(self):
        self.git_repo(self.dir.name)
        subprocess.run(
            ["git", "-C", self.dir.name, "commit", "-q", "--allow-empty", "-m", "x"],
            check=True,
        )
        subprocess.run(["git", "-C", self.dir.name, "branch", "fix/thing"], check=True)
        self.closed("t1")
        self.write(
            "t1/state.md",
            "status: closed\nbranch: fix/thing\nCLOSED 2020-01-01 merged #1\n",
        )
        self.assertIn("fix/thing", self.plan()["t1"]["reason"])

    def test_a_pending_pr_is_kept(self):
        self.closed("t1")
        self.write(
            "t1/state.md", "status: closed\nneeds #7 too\nCLOSED 2020-01-01 merged #1\n"
        )
        self.assertIn("unsure", self.plan()["t1"]["reason"])
        cmd = (
            py_cmd("import sys; print('OPEN' if sys.argv[1] == '7' else 'MERGED')")
            + " {n}"
        )
        self.config(f"pr_state_cmd: {cmd}\n")
        self.assertIn("7 is open", self.plan()["t1"]["reason"])
        cmd = py_cmd("print('MERGED')")
        self.config(f"pr_state_cmd: {cmd}\n")
        item = self.plan()["t1"]
        self.assertEqual(item["class"], "archive", item["reason"])

    def test_a_nested_lesson_log_is_kept(self):
        self.closed("t1", **{"retros.md": "lessons"})
        self.config("keep_days: 0\n")
        self.write("archive/t1.md", "".join(f"## {h}\nx\n" for h in SUMMARY))
        run_retention("apply", "--pm", self.pm)
        self.assertTrue(os.path.exists(os.path.join(self.pm, "t1", "retros.md")))

    def test_archived_files_expire_but_the_index_and_summaries_stay(self):
        self.write("archive/index.md", "# Archived tasks\n")
        self.write("archive/t0.md", "s")
        old = self.write("archive/snapshots/state-1.md", "s")
        kept = self.write("archive/evidence/KEEP", "")
        os.utime(old, (0, 0))
        os.utime(kept, (0, 0))
        for p in ("archive/index.md", "archive/t0.md"):
            os.utime(os.path.join(self.pm, p), (0, 0))
        items = self.plan()
        self.assertEqual(items["archive/snapshots/state-1.md"]["class"], "expired")
        self.assertNotIn("archive/index.md", items)
        self.assertNotIn("archive/evidence/KEEP", items)

    def test_apply_twice_changes_nothing_the_second_time(self):
        self.config("keep_days: 0\n")
        self.closed("done", **{"big.log": "x", "ev/KEEP": "", "ev/r.md": "r"})
        self.write("archive/done.md", "".join(f"## {h}\nx\n" for h in SUMMARY))
        code, out = run_retention("apply", "--pm", self.pm)
        self.assertEqual(code, 0, out)
        self.assertNotIn("nothing to do", out)
        before = tree_hash(self.pm)
        code, out = run_retention("apply", "--pm", self.pm)
        self.assertEqual((code, out.strip()), (0, "nothing to do"))
        self.assertEqual(tree_hash(self.pm), before)

    def test_plan_changes_nothing(self):
        self.closed("done", **{"big.log": "x" * 10})
        self.write("state-2020-01-01-before-x.md", "old")
        repo = os.path.join(self.pm, "done", "wt")
        self.git_repo(repo)
        pathlib.Path(repo, "f").write_text("x", encoding="utf-8")
        before = tree_hash(self.pm)
        code, out = run_retention("plan", "--pm", self.pm)
        self.assertEqual(code, 0)
        self.assertIn("temp (1", out)
        self.assertIn("uncommitted", out)
        self.assertEqual(tree_hash(self.pm), before)

    def test_apply_removes_temp_and_archives_only_a_summarized_task(self):
        self.closed(
            "done",
            **{
                "big.log": "x",
                "evidence/KEEP": "",
                "evidence/r.md": "r",
                "run.pid": "1",
            },
        )
        self.closed("unsummarized", **{"a.md": "a"})
        code, out = run_retention("summary", "--pm", self.pm, "--task", "done")
        self.assertEqual(code, 0, out)
        code, out = run_retention("apply", "--pm", self.pm)
        self.assertIn("still has TODO", out)
        self.assertTrue(os.path.exists(os.path.join(self.pm, "done", "big.log")))
        summary = os.path.join(self.pm, "archive", "done.md")
        text = (
            pathlib.Path(summary).read_text(encoding="utf-8").replace("TODO", "filled")
        )
        pathlib.Path(summary).write_text(text, encoding="utf-8")
        code, out = run_retention("apply", "--pm", self.pm)
        self.assertEqual(code, 0, out)
        left = tree(self.pm)
        self.assertNotIn("retros.md.abc123.watched", left)
        self.assertNotIn("done/big.log", left)
        self.assertIn("done/evidence/r.md", left)
        self.assertIn("unsummarized/a.md", left)
        self.assertIn("state.md", left)
        self.assertIn("retros.md", left)
        index = pathlib.Path(self.pm, "archive", "index.md").read_text(encoding="utf-8")
        self.assertIn("done: [summary](done.md)", index)
        self.assertIn("done/evidence", index)
        self.assertIn("## Removed", pathlib.Path(summary).read_text(encoding="utf-8"))

    def test_duplicates_are_checked_by_checksum(self):
        self.config("duplicate_min_kb: 0\n")
        self.closed("a", **{"keep/KEEP": "", "keep/x.bin": "same", "b.bin": "same"})
        self.closed("b", **{"c.bin": "same", "d.bin": "diff", "e.bin": "diff2"})
        self.task("active", "status: active")
        self.write("active/f.bin", "diff2")
        self.write("a/state.md", "status: closed\nCLOSED 2999-01-01\n")
        self.write("b/state.md", "status: closed\nCLOSED 2999-01-01\n")
        items = self.plan()
        dups = sorted(k for k, i in items.items() if "original" in i)
        self.assertEqual(dups, ["a/b.bin", "b/c.bin", "b/e.bin"])
        self.assertEqual(
            items["b/e.bin"]["original"], os.path.join(self.pm, "active/f.bin")
        )
        code, out = run_retention("apply", "--pm", self.pm)
        self.assertEqual(code, 0, out)
        left = tree(self.pm)
        self.assertIn("a/keep/x.bin", left)
        self.assertIn("active/f.bin", left)
        self.assertIn("b/d.bin", left)
        self.assertNotIn("b/c.bin", left)

    # Report-only by default

    def test_a_bare_invocation_changes_nothing(self):
        self.closed("done", **{"run.pid": "1"})
        before = tree_hash(self.pm)
        out = subprocess.run(
            [sys.executable, str(HERE / "retention.py")],
            capture_output=True,
            encoding="utf-8",
            cwd=self.dir.name,
            check=False,
        )
        self.assertEqual(out.returncode, 2, "a subcommand is required")
        self.assertEqual(tree_hash(self.pm), before)

    # Protections, one per case

    def test_an_active_batch_is_kept(self):
        self.task("batch", "step: 4   status: active", **{"run.pid": "1"})
        items = self.plan()
        self.assertEqual(items["batch"]["class"], "keep")
        self.assertNotIn("batch/run.pid", items)

    def test_a_running_monitor_watching_the_task_is_kept(self):
        self.closed("t1")
        self.write(
            "t1/state.md",
            "status: closed\nmonitor: watch.py file --path t1/coder-1.md\nCLOSED 2020-01-01 merged #1\n",
        )
        result = os.path.join(self.pm, "t1", "coder-1.md")
        proc = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import time; time.sleep(30)",
                "watch.py",
                "file",
                "--path",
                result,
            ]
        )
        try:
            item = self.plan()["t1"]
            self.assertEqual(item["class"], "keep")
            self.assertIn("running process", item["reason"])
        finally:
            proc.kill()
            proc.wait()

    def test_an_open_incident_or_rca_line_keeps_a_task(self):
        self.config("keep_days: 0\n")
        for name, line in (
            ("t-alpha", "incident: open"),
            ("t-beta", "RCA: unresolved"),
        ):
            self.write(
                f"{name}/state.md",
                f"status: closed\n{line}\nCLOSED 2020-01-01 merged #1\n",
            )
            self.write(f"{name}/notes.md", "n")
            self.write(f"archive/{name}.md", "".join(f"## {h}\nx\n" for h in SUMMARY))
        items = self.plan()
        for name in ("t-alpha", "t-beta"):
            self.assertEqual(items[name]["class"], "keep", name)
            self.assertIn("incident or RCA", items[name]["reason"])
        code, out = run_retention("apply", "--pm", self.pm)
        self.assertEqual(code, 0, out)
        for name in ("t-alpha", "t-beta"):
            self.assertTrue(
                os.path.exists(os.path.join(self.pm, name, "notes.md")), name
            )

    # Safe deletion boundaries

    def test_an_old_symlink_in_the_archive_is_not_expired(self):
        out = self.outside()
        before = tree_hash(out)
        link = os.path.join(self.pm, "archive", "snapshots", "old.md")
        os.makedirs(os.path.dirname(link))
        os.symlink(os.path.join(out, "file.tmp"), link)
        os.utime(link, (0, 0), follow_symlinks=False)
        self.config("archive_days: 0\n")
        self.assertNotIn("archive/snapshots/old.md", self.plan())
        run_retention("apply", "--pm", self.pm)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(tree_hash(out), before)

    def test_a_symlinked_duplicate_is_not_a_candidate(self):
        out = self.outside()
        big = pathlib.Path(out, "big.bin")
        big.write_bytes(b"z" * 4096)
        before = tree_hash(out)
        self.config("duplicate_min_kb: 1\n")
        self.closed("t1", **{"copy.bin": "z" * 4096})
        self.write("t1/state.md", "status: closed\nCLOSED 2999-01-01\n")
        link = os.path.join(self.pm, "t1", "link.bin")
        os.symlink(big, link)
        items = self.plan()
        self.assertNotIn("t1/link.bin", items)
        self.assertNotIn("t1/copy.bin", items, "a link is never taken as the original")
        run_retention("apply", "--pm", self.pm)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(tree_hash(out), before)

    def outside(self):
        out = os.path.join(self.dir.name, "outside")
        os.makedirs(os.path.join(out, "dir"), exist_ok=True)
        pathlib.Path(out, "file.tmp").write_bytes(b"outside file\x00\x01")
        pathlib.Path(out, "dir", "data.tmp").write_bytes(b"outside dir file")
        return out

    def test_symlinks_out_of_the_task_folder_are_not_followed(self):
        out = self.outside()
        before = tree_hash(out)
        self.config("keep_days: 0\n")
        self.closed("t1", **{"r.md": "r"})
        os.symlink(
            os.path.join(out, "file.tmp"), os.path.join(self.pm, "t1", "link.tmp")
        )
        os.symlink(os.path.join(out, "dir"), os.path.join(self.pm, "t1", "linkdir"))
        os.symlink(os.path.join(out, "file.tmp"), os.path.join(self.pm, "top.tmp"))
        self.write("archive/t1.md", "".join(f"## {h}\nx\n" for h in SUMMARY))
        code, out_text = run_retention("apply", "--pm", self.pm)
        self.assertEqual(code, 0, out_text)
        self.assertEqual(tree_hash(out), before, "targets are byte-identical")
        self.assertFalse(os.path.lexists(os.path.join(self.pm, "t1", "linkdir")))
        self.assertTrue(
            os.path.islink(os.path.join(self.pm, "top.tmp")),
            "a top-level symlink is kept",
        )

    def test_a_symlinked_task_folder_is_kept(self):
        out = self.outside()
        pathlib.Path(out, "dir", "state.md").write_text(
            "status: closed\nCLOSED 2020-01-01\n", encoding="utf-8"
        )
        before = tree_hash(out)
        os.symlink(os.path.join(out, "dir"), os.path.join(self.pm, "linked"))
        self.assertIn("symlink", self.plan()["linked"]["reason"])
        run_retention("apply", "--pm", self.pm)
        self.assertEqual(tree_hash(out), before)

    def test_temp_files_under_a_symlinked_parent_are_not_candidates(self):
        out = self.outside()
        before = tree_hash(out)
        self.closed("t1")
        os.symlink(os.path.join(out, "dir"), os.path.join(self.pm, "t1", "sub"))
        items = self.plan()
        self.assertFalse(any(k.startswith("t1/sub/") for k in items))
        run_retention("apply", "--pm", self.pm)
        self.assertEqual(tree_hash(out), before)

    def test_a_summary_path_outside_the_task_folder_is_refused(self):
        for task in ("../outside", "a/../../x", ".."):
            code, _ = run_retention("summary", "--pm", self.pm, "--task", task)
            self.assertEqual(code, 2, task)
        self.assertFalse(os.path.exists(os.path.join(self.dir.name, "archive")))

    # Configurable retention

    def test_defaults_without_a_config_file(self):
        import retention

        os.remove(os.path.join(self.pm, "retention.yaml"))
        cfg = retention.load_config(self.pm)
        self.assertEqual((cfg["keep_days"], cfg["archive_days"]), (14, 90))
        self.assertIn("*.pid", cfg["temp"])
        self.assertEqual(cfg["lesson_log"], ["retros.md"])

    def test_keep_days_from_the_config_changes_the_plan(self):
        self.closed("t1")
        self.write(
            "t1/state.md",
            f"status: closed\nCLOSED {datetime.date.fromordinal(datetime.datetime.now().astimezone().date().toordinal() - 5)}\n",
        )
        self.config("keep_days: 30\n")
        self.assertEqual(self.plan()["t1"]["class"], "keep")
        self.config("keep_days: 3\n")
        self.assertEqual(self.plan()["t1"]["class"], "archive")

    def test_archive_days_from_the_config_changes_the_plan(self):
        old = self.write("archive/snapshots/state-1.md", "s")
        ts = time.time() - 10 * 86400
        os.utime(old, (ts, ts))
        self.config("archive_days: 30\n")
        self.assertNotIn("archive/snapshots/state-1.md", self.plan())
        self.config("archive_days: 5\n")
        self.assertEqual(
            self.plan()["archive/snapshots/state-1.md"]["class"], "expired"
        )

    def test_temp_patterns_from_the_config_change_the_plan(self):
        self.write("scratch.bin", "x")
        self.assertEqual(self.plan()["scratch.bin"]["class"], "keep")
        self.config('temp:\n  - "*.bin"\n')
        items = self.plan()
        self.assertEqual(items["scratch.bin"]["class"], "temp")
        self.assertEqual(
            items["retros.md.abc123.watched"]["class"],
            "keep",
            "a listed key replaces the default",
        )

    # Summary preservation

    def test_the_summary_and_index_survive_later_applies(self):
        self.config("keep_days: 0\narchive_days: 0\n")
        self.closed("t1", **{"big.log": "x"})
        self.write(
            "archive/t1.md",
            "# t1\n\n## Goal\ng\n## Outcome\nmerged\n## Decisions\nD-001 by the owner, 2026-11-01\n"
            "## Changes\n#42 (abc1234)\n## Lessons\nl\n## Unresolved\nnone\n## Evidence\nnone kept\n",
        )
        code, out = run_retention("apply", "--pm", self.pm)
        self.assertEqual(code, 0, out)
        summary = pathlib.Path(self.pm, "archive", "t1.md")
        index = pathlib.Path(self.pm, "archive", "index.md")
        for p in (summary, index):
            os.utime(p, (0, 0))
        code, out = run_retention("apply", "--pm", self.pm)
        self.assertEqual((code, out.strip()), (0, "nothing to do"))
        text = summary.read_text(encoding="utf-8")
        for part in ("D-001 by the owner", "merged", "#42 (abc1234)", "## Removed"):
            self.assertIn(part, text)
        self.assertIn("t1: [summary](t1.md)", index.read_text(encoding="utf-8"))

    def test_summary_refuses_an_open_task(self):
        self.task("active", "status: active")
        code, out = run_retention("summary", "--pm", self.pm, "--task", "active")
        self.assertEqual(code, 1)
        self.assertIn("not closed", out)
