"""Tests for `studio.py review --second`. Standard library only.

Run from the repo root:
    python3 -I -m unittest discover -s plugins/studio/tests

Each test builds a throwaway git repo and puts fake `claude`, `codex` and
`agy` scripts first on PATH, so no real model runs.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parent.parent / "shared" / "scripts" / "studio.py"

# The fake claude and codex exit 9 unless stdin holds a brief with the diff, so a reviewer that gets no brief fails.
FAKE_CLAUDE = """#!/bin/sh
case "$(cat)" in *"## Diff"*) ;; *) exit 9 ;; esac
printf 'issue (blocking): claude found a bug\\nCite:  C1 "thing works"\\nRepro: app.py line 1\\n'
"""

FAKE_CODEX = """#!/bin/sh
out=""
while [ $# -gt 0 ]; do
  if [ "$1" = "-o" ]; then out="$2"; shift; fi
  shift
done
case "$(cat)" in *"## Diff"*) ;; *) exit 9 ;; esac
printf 'issue (blocking): codex found a bug\\nCite:  C1 "thing works"\\nRepro: app.py line 1\\n' > "$out"
if [ "$FAKE_CODEX_MODE" = "failafter" ]; then exit 1; fi
"""

# FAKE_AGY_MODE: ok, empty, fail, error, slow, notjson, null, listresp. Records its arguments for the test to read.
FAKE_AGY = """#!/usr/bin/env python3
import json, os, sys
open(os.environ["FAKE_AGY_ARGS"], "w").write(json.dumps(sys.argv[1:]))
mode = os.environ.get("FAKE_AGY_MODE", "ok")
if mode == "fail":
    sys.exit(3)
if mode == "slow":
    import time
    time.sleep(5)
if mode == "notjson":
    print("agy crashed")
    sys.exit(0)
if mode == "null":
    print("null")
    sys.exit(0)
if mode == "listresp":
    print(json.dumps({"status": "SUCCESS", "response": ["x"]}))
    sys.exit(0)
if mode == "error":
    print(json.dumps({"status": "ERROR", "response": "quota exhausted"}))
    sys.exit(0)
resp = "" if mode == "empty" else 'issue (blocking): gemini found a bug\\nCite:  C1 "thing works"\\nRepro: app.py line 1\\n'
print(json.dumps({"status": "SUCCESS", "response": resp}))
"""


def run(cmd, cwd, env=None):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


class ReviewSecond(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.repo = t / "repo"
        self.bin = t / "bin"
        self.repo.mkdir()
        self.bin.mkdir()
        g = lambda *a: run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], self.repo)
        g("init", "-q", "-b", "main")
        (self.repo / ".studio").mkdir()
        (self.repo / ".studio" / "config.json").write_text(json.dumps({"branch": "main", "rules": []}))
        (self.repo / "app.py").write_text("x = 1\n")
        g("add", "-A")
        g("commit", "-qm", "base")
        g("switch", "-qc", "feat/x")
        (self.repo / "app.py").write_text("x = 2\n")
        g("commit", "-qam", "change")
        self.body = t / "body.md"
        self.body.write_text("## Why\nC1 thing works\n")
        for name, src in (("claude", FAKE_CLAUDE), ("codex", FAKE_CODEX), ("agy", FAKE_AGY)):
            p = self.bin / name
            p.write_text(src)
            p.chmod(0o755)
        (self.bin / "python3").symlink_to(sys.executable)
        self.args_file = t / "agy-args.json"

    def tearDown(self):
        self.tmp.cleanup()

    def review(self, *extra, agy_mode="ok", agy=True, rnd=1, tool="claude", timeout=None, codex_mode="ok"):
        if not agy:
            (self.bin / "agy").unlink(missing_ok=True)
        env = dict(os.environ, FAKE_AGY_MODE=agy_mode, FAKE_AGY_ARGS=str(self.args_file), FAKE_CODEX_MODE=codex_mode)
        # Only the fakes, a python3 link and the system dirs for git and sh, so no real agy, claude or codex.
        env["PATH"] = os.pathsep.join([str(self.bin), "/usr/bin", "/bin"])
        cmd = [sys.executable, "-I", str(STUDIO), "review", "--root", str(self.repo), "--tool", tool,
               "--base", "main", "--body", str(self.body), "--round", str(rnd), *extra]
        if timeout:
            cmd += ["--timeout", str(timeout)]
        return run(cmd, self.repo, env)

    def round_dir(self, rnd=1):
        return self.repo / ".studio" / "review" / f"round-{rnd}"

    # C1
    def test_gemini_writes_third_reply_and_reports_it(self):
        r = self.review("--second", "gemini")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        d = self.round_dir()
        for f in ("spec.md", "standards.md", "standards-gemini.md"):
            self.assertTrue((d / f).exists(), f"missing {f}\n{r.stdout}{r.stderr}")
        self.assertIn("gemini found a bug", (d / "standards-gemini.md").read_text())
        self.assertIn("=== standards (gemini) reviewer: 1 findings", r.stdout)
        self.assertIn("blocking findings: 3", r.stdout)
        args = json.loads(self.args_file.read_text())
        self.assertIn("gemini-4-neon-high", args)
        self.assertEqual(args[args.index("--mode") + 1], "plan")
        prompt = args[args.index("-p") + 1]
        self.assertIn("code health", prompt)
        self.assertIn("## Diff", prompt)
        self.assertIn("Do not run shell commands, even read-only ones", prompt)

    def test_codex_as_second(self):
        r = self.review("--second", "codex")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("codex found a bug", (self.round_dir() / "standards-codex.md").read_text())
        self.assertIn("=== standards (codex) reviewer: 1 findings", r.stdout)

    # C2
    def test_gemini_failures_fall_back(self):
        cases = {"empty": {}, "fail": {}, "error": {}, "notjson": {}, "null": {},
                 "slow": {"timeout": 1}, "missing": {"agy": False}}
        for n, (mode, kw) in enumerate(cases.items(), start=1):
            with self.subTest(mode=mode):
                r = self.review("--second", "gemini", agy_mode=mode, rnd=n, **kw)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("claude found a bug", r.stdout)
                self.assertNotIn("gemini found a bug", r.stdout)
                skips = [l for l in r.stdout.splitlines() if l.startswith("gemini reviewer skipped:")]
                self.assertEqual(len(skips), 1, r.stdout)
                self.assertIn("blocking findings: 2", r.stdout)

    def test_codex_main_tool_swaps_second_to_claude(self):
        r = self.review("--second", "codex", tool="codex")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("claude found a bug", (self.round_dir() / "standards-claude.md").read_text())
        self.assertIn("=== standards (claude) reviewer: 1 findings", r.stdout)

    def test_list_response_names_its_reason(self):
        r = self.review("--second", "gemini", agy_mode="listresp")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("blocking findings: 2", r.stdout)
        self.assertIn("gemini reviewer skipped: agy response is not text", r.stdout)

    def test_non_utf8_codex_reply_does_not_crash(self):
        (self.bin / "codex").write_text(FAKE_CODEX.replace(
            "printf 'issue (blocking): codex found a bug\\nCite:  C1 \"thing works\"\\nRepro: app.py line 1\\n'",
            "printf '\\377\\376'"))
        r = self.review("--second", "codex")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_codex_reply_dropped_when_it_exits_non_zero(self):
        r = self.review("--second", "codex", codex_mode="failafter")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("codex reviewer skipped: codex exited 1", r.stdout)
        self.assertNotIn("codex found a bug", r.stdout)
        self.assertFalse((self.round_dir() / "standards-codex.md").exists())

    def test_skip_line_names_main_tool(self):
        r = self.review("--second", "gemini", agy_mode="fail", tool="codex")
        self.assertIn("The Codex reviewers still ran", r.stdout)

    def test_rerun_drops_stale_second_reply(self):
        self.review("--second", "gemini")
        r = self.review("--second", "none")
        self.assertFalse((self.round_dir() / "standards-gemini.md").exists())
        self.assertNotIn("gemini found a bug", r.stdout)
        self.assertIn("blocking findings: 2", r.stdout)

    def test_huge_brief_skips_with_size_reason(self):
        (self.repo / "big.txt").write_text("y" * 1_000_000)
        run(["git", "add", "big.txt"], self.repo)
        run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "big"], self.repo)
        r = self.review("--second", "gemini")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("gemini reviewer skipped: brief is", r.stdout)
        self.assertFalse(self.args_file.exists())

    def test_brief_tool_ignores_second_and_clears_old_reply(self):
        self.review("--second", "gemini")
        self.args_file.unlink()
        st = self.repo / ".studio" / "state.json"
        st.unlink()
        r = self.review("--second", "gemini", tool="brief")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(self.args_file.exists())
        self.assertFalse((self.round_dir() / "standards-gemini.md").exists())
        self.assertFalse(st.exists())

    def test_bad_state_value_is_skipped(self):
        (self.repo / ".studio" / "state.json").write_text(json.dumps({"second_reviewer": "Gemini"}))
        r = self.review()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("second reviewer skipped: state.json holds 'Gemini'", r.stdout)
        self.assertIn("blocking findings: 2", r.stdout)

    # C3
    def test_choice_persists_to_later_rounds(self):
        self.review("--second", "gemini")
        st = json.loads((self.repo / ".studio" / "state.json").read_text())
        self.assertEqual(st.get("second_reviewer"), "gemini")
        r = self.review(rnd=2)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.round_dir(2) / "standards-gemini.md").exists(), r.stdout)

    # C4
    def test_none_and_unset_run_two(self):
        for n, extra in enumerate(((), ("--second", "none")), start=1):
            with self.subTest(extra=extra):
                r = self.review(*extra, rnd=n)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                d = self.round_dir(n)
                self.assertEqual([p.name for p in d.glob("standards-*.md") if p.name != "standards-brief.md"], [])
                self.assertFalse(self.args_file.exists())
                self.assertIn("blocking findings: 2", r.stdout)
                self.assertNotIn("skipped", r.stdout)


if __name__ == "__main__":
    unittest.main()
