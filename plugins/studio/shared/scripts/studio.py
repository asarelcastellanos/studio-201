#!/usr/bin/env python3
"""Shared parts for the Studio flows (/fix, /feature, /build, /overhaul). Standard library only.

Lives in the plugin's shared/ folder. Skills call it as
<skill>/../../shared/scripts/studio.py, which resolves in Claude Code and
Codex plugin installs (both copy the whole plugin folder).

Subcommands:
  detect    find the adapter and commands, run them, write .studio/config.json
  state     read and update .studio/state.json (flow, size, hypotheses, fails)
  repro     run a repro command once or in a loop, here or at another commit
  bisect    git bisect run with the repro copied into every step
  qa        run the repro at base and at head, write evidence and the QA table
  review    build the two reviewer briefs and run them as fresh agents
  prcheck   check the PR body shape, title and diff for the current flow
  docscheck check docs/ against the allowed types, size caps and frozen specs
  ghcheck   check an issue or PR body and title, offline or through gh
  brief     fill a role brief (coder, helper) from the role templates
  compound  add a row to docs/mistakes.md and report when a class repeats
  widths    show or save the widths screen claims are proved at
  tracker   the version tracker in docs/versions/<version>.md (/build)
  tickets   the /build ticket table: plan, parallel picks, coder worktrees, merges
  wirecheck check the wireframe/ folder: pages, states, black and white, links
  release   release check and release notes from squash commits (/build)
  overhaul  /overhaul: read-only guard, baseline, scorecard, report, plan, cleanup and slim checks

Run `studio.py <subcommand> --help` for the flags. Every subcommand takes
`--root` (default: the git top level of the current folder).
"""

import argparse
import datetime as dt
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SHARED = Path(__file__).resolve().parent.parent
DEBUG_TAG = "STUDIO-DEBUG"
RULES_FILES = ["AGENTS.md", "CLAUDE.md", "CONTRIBUTING.md", "CODING_STANDARDS.md"]
PR_HEADINGS = ["Why", "Root cause", "What changed", "Claims", "Not doing", "QA"]
PR_REQUIRED = {"fix": ["Why", "Root cause", "What changed"], "feature": ["Why", "What changed"]}
TITLE_MAX = 50
BODY_MAX = {"pr": 40, "issue": 25}
DIFF_WARN = {"slice": 100, "small": 100, "medium": 300}
LABELS = {"feature", "bug", "prefactor"}
SLICE_HEADINGS = ["Slice", "Claims", "Proof", "Not doing"]
BUG_HEADINGS = ["Expected", "Actual", "Steps"]
WEB_FAIL_PATTERNS = [r"pageerror", r"console\.error", r"Unhandled(Promise)?Rejection", r"\bTypeError\b.*\n\s+at "]
BUILD_IGNORES = [".studio/state.json", ".studio/evidence/", ".studio/review/", ".studio/pr/", ".studio/issues/",
                 ".studio/briefs/", ".studio/worktrees/", ".studio/coders/", ".studio/release/"]
NPM_DEFAULT_TEST = 'echo "Error: no test specified" && exit 1'


# ---------- helpers ----------

def sh(cmd, cwd, timeout=600, env=None, check=False):
    """Run a shell command, return (code, combined output)."""
    try:
        p = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True,
                           timeout=timeout, env=env)
        out = (p.stdout or "") + (p.stderr or "")
        if check and p.returncode:
            sys.exit(f"command failed ({p.returncode}): {cmd}\n{out}")
        return p.returncode, out
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        return 124, out + f"\n[timed out after {timeout}s]"


def git(args, cwd, check=True):
    code, out = sh("git " + args, cwd, check=check)
    return out.strip()


def find_root(root):
    if root:
        return Path(root).resolve()
    code, out = sh("git rev-parse --show-toplevel", os.getcwd())
    if code:
        sys.exit("not inside a git repo. Pass --root.")
    return Path(out.strip())


def studio_dir(root):
    d = root / ".studio"
    d.mkdir(exist_ok=True)
    return d


def load_config(root, required=True):
    p = root / ".studio" / "config.json"
    if not p.exists():
        if required:
            sys.exit("no .studio/config.json. Run `studio.py detect --run` and get the owner's yes, then `--write`.")
        return None
    return json.loads(p.read_text())


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def count_tests(out):
    """Best-effort test count from common runners. Returns (ran, failed) or (None, None)."""
    pats = [
        (r"^# tests (\d+)", r"^# fail (\d+)"),                       # node --test
        (r"^ℹ tests (\d+)", r"^ℹ fail (\d+)"),                       # node --test, spec reporter
        (r"Tests:\s+(?:(\d+) failed, )?.*?(\d+) total", None),        # jest
        (r"Tests\s+(?:(\d+) failed \| )?.*?\((\d+)\)", None),         # vitest
        (r"(\d+) passed.*?(?:(\d+) failed)?", None),                  # playwright, pytest-like
    ]
    m1 = re.search(pats[0][0], out, re.M) or re.search(pats[1][0], out, re.M)
    if m1:
        f = re.search(pats[0][1], out, re.M) or re.search(pats[1][1], out, re.M)
        return int(m1.group(1)), int(f.group(1)) if f else 0
    m = re.search(pats[2][0], out)
    if m:
        return int(m.group(2)), int(m.group(1) or 0)
    m = re.search(pats[3][0], out)
    if m:
        return int(m.group(2)), int(m.group(1) or 0)
    m = re.search(r"^Ran (\d+) tests? in", out, re.M)                 # python unittest
    if m:
        f = re.search(r"^FAILED \((?:failures=(\d+))?(?:, )?(?:errors=(\d+))?", out, re.M)
        return int(m.group(1)), (int(f.group(1) or 0) + int(f.group(2) or 0)) if f else 0
    m = re.search(r"=+ (?:(\d+) failed, )?(\d+) passed", out)              # pytest
    if m:
        return int(m.group(2)) + int(m.group(1) or 0), int(m.group(1) or 0)
    return None, None


def match_fail_patterns(out, patterns, allow):
    hits = []
    for pat in patterns:
        for m in re.finditer(pat, out):
            line = out[max(0, out.rfind("\n", 0, m.start()) + 1): out.find("\n", m.end()) if out.find("\n", m.end()) != -1 else len(out)]
            if any(a.get("pattern") and re.search(a["pattern"], line) for a in allow):
                continue
            hits.append(line.strip()[:200])
    return hits


class Server:
    """Start the config's run command on a free port and wait until it answers."""

    def __init__(self, cfg, cwd, ready_path="/", timeout=60):
        self.cmd = cfg["commands"].get("run")
        self.cwd = cwd
        self.ready_path = ready_path
        self.timeout = timeout
        self.proc = None
        self.url = None
        self.log = ""

    def __enter__(self):
        if not self.cmd:
            sys.exit("--serve needs a `run` command in .studio/config.json")
        port = free_port()
        cmd = self.cmd.replace("<port>", str(port))
        env = dict(os.environ, PORT=str(port))
        self.logf = tempfile.TemporaryFile(mode="w+")
        self.proc = subprocess.Popen(cmd, shell=True, cwd=self.cwd, env=env, stdout=self.logf,
                                     stderr=subprocess.STDOUT, start_new_session=True)
        # Vite and others bind to "localhost", which can resolve to IPv6 ::1 only, so try both.
        urls = [f"http://127.0.0.1:{port}", f"http://[::1]:{port}"]
        self.url = urls[0]
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            if self.proc.poll() is not None:
                break
            for u in urls:
                try:
                    with urllib.request.urlopen(u + self.ready_path, timeout=2) as r:
                        if r.status < 500:
                            self.url = u
                            return self
                except urllib.error.HTTPError as e:
                    if e.code < 500:
                        self.url = u
                        return self
                except Exception:
                    pass
            time.sleep(0.3)
        self.__exit__(None, None, None)
        sys.exit(f"server did not become ready at {self.url}{self.ready_path}\n{self.log}")

    def __exit__(self, *a):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(5)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        self.logf.seek(0)
        self.log = self.logf.read()
        self.logf.close()


class Worktree:
    """A detached worktree at <rev> with overlay files copied in from the owner's checkout."""

    def __init__(self, root, rev, overlay=()):
        self.root, self.rev, self.overlay = root, rev, list(overlay)

    def __enter__(self):
        self.path = Path(tempfile.mkdtemp(prefix="studio-wt-"))
        self.path.rmdir()
        git(f"worktree add --detach {self.path} {self.rev}", self.root)
        nm = self.root / "node_modules"
        if nm.exists() and not (self.path / "node_modules").exists():
            (self.path / "node_modules").symlink_to(nm)
        for f in self.overlay:
            src = self.root / f
            dst = self.path / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        return self.path

    def __exit__(self, *a):
        sh(f"git worktree remove --force {self.path}", self.root)
        shutil.rmtree(self.path, ignore_errors=True)


def run_repro(cmd, cwd, cfg, serve, ready_path, timeout, extra_env=None):
    """Run the repro once. With serve, start the app first and export STUDIO_URL."""
    env = dict(os.environ, **(extra_env or {}))
    if serve:
        with Server(cfg, cwd, ready_path) as srv:
            env["STUDIO_URL"] = srv.url
            code, out = sh(cmd, cwd, timeout=timeout, env=env)
        return code, out, srv.log
    code, out = sh(cmd, cwd, timeout=timeout, env=env)
    return code, out, ""


RECOMMENDED_WIDTHS = [390, 768, 1280]


def qa_widths(cfg):
    """Widths for a screen claim. Returns (widths, note). Never assumes the owner's answer."""
    w = cfg.get("widths")
    if w:
        return [int(x) for x in w], None
    return [1280], ("widths not set in .studio/config.json, so QA used 1280 only. Ask the owner which widths "
                    "screen claims need, recommending responsive (390, 768, 1280), and save the answer with "
                    "`studio.py widths 390,768,1280`.")


# ---------- detect ----------

def detect_web(root):
    pkg = json.loads((root / "package.json").read_text())
    scripts = pkg.get("scripts", {})
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    locks = [("package-lock.json", "npm", "npm ci"),
             ("pnpm-lock.yaml", "pnpm", "pnpm install --frozen-lockfile"),
             ("yarn.lock", "yarn", "yarn install --immutable"),
             ("bun.lock", "bun", "bun install --frozen-lockfile"),
             ("bun.lockb", "bun", "bun install --frozen-lockfile")]
    pm, install, findings = "npm", None, []
    for f, name, cmd in locks:
        if (root / f).exists():
            pm, install = name, cmd
            break
    if not install:
        findings.append("no lockfile, so installs are not reproducible. Commit one.")

    def has(*globs):
        return any(list(root.glob(g)) for g in globs)

    profile = "other"
    if has("next.config.*"):
        profile = "next"
        for f in root.glob("next.config.*"):
            if re.search(r"output\s*:\s*['\"]export['\"]", f.read_text(errors="ignore")):
                profile = "next-export"
    elif has("svelte.config.*"):
        profile = "sveltekit"
    elif has("astro.config.*"):
        profile = "astro"
    elif has("angular.json"):
        profile = "angular"
    elif has("vite.config.*"):
        profile = "vite"
    elif "react-scripts" in deps:
        profile = "create-react-app"

    run_pm = "npm run" if pm == "npm" else pm + " run"
    cmds = {"install": install}
    cmds["build"] = f"{run_pm} build" if "build" in scripts else None
    if "typecheck" in scripts:
        cmds["check"] = f"{run_pm} typecheck"
    elif profile == "sveltekit":
        cmds["check"] = "npx sv check"
    elif profile == "astro":
        cmds["check"] = "npx astro check"
    elif (root / "tsconfig.json").exists():
        cmds["check"] = "npx vue-tsc --noEmit" if "vue" in deps else "npx tsc --noEmit"
    else:
        cmds["check"] = None
    cmds["lint"] = f"{run_pm} lint" if "lint" in scripts else None
    test = scripts.get("test")
    cmds["test"] = (f"{pm} test" if test and test.strip() != NPM_DEFAULT_TEST else None)
    if "start" in scripts:
        run = f"{run_pm} start"
    elif "preview" in scripts:
        run = f"{run_pm} preview -- --port <port>" if pm == "npm" else f"{run_pm} preview --port <port>"
    elif "dev" in scripts:
        run = f"{run_pm} dev"
        findings.append("no start or preview script, so QA runs the dev server.")
    else:
        run = None
    cmds["run"] = run
    return {"adapter": "web", "profile": profile, "package_manager": pm, "commands": cmds}, findings


def detect_static(root):
    return {"adapter": "web", "profile": "static", "package_manager": None,
            "commands": {"install": None, "build": None, "check": None, "lint": None, "test": None,
                         "run": "python3 -m http.server <port>"}}, []


def default_branch(root):
    code, out = sh("git symbolic-ref --short refs/remotes/origin/HEAD", root)
    if not code and out.strip():
        return out.strip().split("/", 1)[-1]
    for b in ("main", "master"):
        if not sh(f"git rev-parse --verify --quiet refs/heads/{b}", root)[0]:
            return b
    return git("branch --show-current", root)


def upstream(root):
    code, out = sh("git remote get-url origin", root)
    if code:
        return None, "no origin remote"
    code, out = sh("gh repo view --json viewerPermission -q .viewerPermission", root, timeout=30)
    if code:
        return None, "gh could not read the repo"
    return out.strip() not in ("ADMIN", "MAINTAIN", "WRITE"), f"viewer permission {out.strip()}"


def cmd_detect(a):
    root = find_root(a.root)
    existing = load_config(root, required=False)
    if existing and not a.redetect:
        print(json.dumps(existing, indent=2))
        print("\n.studio/config.json exists. Using it. Pass --redetect to detect again.")
        return
    if (root / "package.json").exists():
        cfg, findings = detect_web(root)
    elif (root / "index.html").exists():
        cfg, findings = detect_static(root)
    else:
        print("no adapter matched (no package.json or index.html).")
        print("Ask the owner for install, build, check, test and run commands, then write them with:")
        print("  studio.py detect --manual '{\"install\": ..., \"test\": ..., \"run\": ...}' --write")
        if not a.manual:
            sys.exit(3)
        cfg, findings = {"adapter": "manual", "profile": None, "package_manager": None,
                         "commands": json.loads(a.manual)}, []
    if a.manual and cfg["adapter"] != "manual":
        cfg["commands"].update(json.loads(a.manual))
    up, up_reason = upstream(root)
    cfg = {"mode": "build", **cfg,
           "docs": "docs/",
           "rules": [f for f in RULES_FILES if (root / f).exists()],
           "upstream": up,
           "branch": default_branch(root),
           "status": {}, "min_tests": None, "fail_allow": [],
           "widths": (existing or {}).get("widths")}
    took = {}
    if a.run:
        order = ["install", "build", "check", "lint", "test"]
        for k in order:
            c = cfg["commands"].get(k)
            if not c:
                cfg["status"][k] = "not found"
                continue
            t0 = time.time()
            code, out = sh(c, root, timeout=a.timeout)
            cfg["status"][k] = "passed" if code == 0 else f"failed (exit {code})"
            if k == "test" and code == 0:
                ran, _ = count_tests(out)
                cfg["min_tests"] = ran
            if code:
                tail = "\n".join(out.strip().splitlines()[-8:])
                findings.append(f"{k} failed: {c}\n    " + tail.replace("\n", "\n    "))
            took[k] = f" in {time.time() - t0:.1f}s"
        if cfg["commands"].get("run"):
            cfg_run = dict(cfg)
            try:
                t0 = time.time()
                with Server(cfg_run, root, timeout=a.timeout) as srv:
                    pass
                cfg["status"]["run"] = "passed"
                took["run"] = f", ready in {time.time() - t0:.1f}s"
            except SystemExit as e:
                cfg["status"]["run"] = "failed"
                findings.append(f"run failed: {e}")
        else:
            cfg["status"]["run"] = "not found"
    # Show
    print(f"adapter   {cfg['adapter']}  profile {cfg['profile']}  package manager {cfg['package_manager']}")
    for k in ["install", "build", "check", "lint", "test", "run"]:
        c = cfg["commands"].get(k) or "-"
        print(f"{k:<9} {c:<40} {cfg['status'].get(k, 'not run')}{took.get(k, '')}")
    print(f"tests     {cfg['min_tests'] if cfg['min_tests'] is not None else 'count unknown'}")
    if cfg["adapter"] == "web":
        print("widths    " + (", ".join(map(str, cfg["widths"])) if cfg["widths"] else
                               "not set. Ask the owner on the first screen claim, recommending 390, 768, 1280"))
    print(f"rules     {', '.join(cfg['rules']) or 'none'}")
    print(f"branch    {cfg['branch']}   upstream {cfg['upstream']} ({up_reason})")
    for f in findings:
        print("finding   " + f)
    if a.write:
        d = studio_dir(root)
        (d / "config.json").write_text(json.dumps(cfg, indent=2) + "\n")
        gi = root / ".gitignore"
        raw = gi.read_text() if gi.exists() else ""
        lines = raw.splitlines()
        want = BUILD_IGNORES
        add = [w for w in want if w not in lines]
        if add:
            with gi.open("a") as fh:
                if raw and not raw.endswith("\n"):
                    fh.write("\n")
                fh.write("\n".join(add) + "\n")
        print(f"\nwrote {d / 'config.json'}" + (f" and added {', '.join(add)} to .gitignore" if add else ""))
    else:
        print("\nNot written. Show this to the owner. After a yes, rerun with --write.")


# ---------- state ----------

def state_path(root):
    return root / ".studio" / "state.json"


def load_state(root):
    p = state_path(root)
    return json.loads(p.read_text()) if p.exists() else {}


def save_state(root, st):
    studio_dir(root)
    st["updated"] = dt.datetime.now().isoformat(timespec="seconds")
    state_path(root).write_text(json.dumps(st, indent=2) + "\n")


def cmd_state(a):
    root = find_root(a.root)
    st = load_state(root)
    now = dt.datetime.now().isoformat(timespec="seconds")
    if a.action == "init":
        if st.get("flow") and st.get("step") not in (None, "done") and not a.force:
            sys.exit(f"state.json already holds an open {st['flow']} run at step {st.get('step')}. "
                     "Resume it, or pass --force to start over.")
        if a.flow == "build":
            st = {"flow": "build", "version": a.slug, "step": "grill", "path": None, "widths": None,
                  "tickets": [], "history": [{"at": now, "event": "init"}]}
            save_state(root, st)
            gi = root / ".gitignore"
            raw = gi.read_text() if gi.exists() else ""
            add = [w for w in BUILD_IGNORES if w not in raw.splitlines()]
            if add:
                gi.write_text(raw + ("" if not raw or raw.endswith("\n") else "\n") + "\n".join(add) + "\n")
                print(f"added {', '.join(add)} to .gitignore. Commit it with the planning docs.")
            print(json.dumps(st, indent=2))
            return
        base = git(f"rev-parse {a.base or 'HEAD'}", root)
        prefix = {"fix": "fix", "feature": "feat"}[a.flow]
        st = {"flow": a.flow, "slug": a.slug, "issue": a.issue, "step": "intake",
              "branch": f"{prefix}/{a.slug}", "base": base, "size": None, "size_reason": None,
              "failed_fixes": 0, "pr": None, "history": [{"at": now, "event": "init"}]}
        if a.flow == "fix":
            st.update({"repro": None, "hypotheses": [], "escaped_from": None})
        else:
            st.update({"slice": bool(a.parent), "parent": a.parent, "spec": a.spec, "claims": [],
                       "slices": [], "ui": False})
    elif a.action == "set":
        if not st:
            sys.exit("no state.json. Run `state init` first.")
        val = a.value
        try:
            val = json.loads(val)
        except (json.JSONDecodeError, TypeError):
            pass
        st[a.key] = val
        st["history"].append({"at": now, "event": f"set {a.key}", "value": val})
    elif a.action == "hypo":
        if a.result is None:
            st["hypotheses"].append({"n": len(st["hypotheses"]) + 1, "text": a.text, "rank": a.rank,
                                     "result": "untested"})
        else:
            h = st["hypotheses"][int(a.n) - 1]
            h["result"] = a.result
            h["evidence"] = a.text
        st["history"].append({"at": now, "event": "hypothesis", "n": a.n, "result": a.result})
    elif a.action == "claim":
        if not st:
            sys.exit("no state.json. Run `state init` first.")
        cl = st.setdefault("claims", [])
        if a.n:
            c = next((c for c in cl if c["id"] == a.n), None)
            if not c:
                sys.exit(f"no claim {a.n}")
            c["verdict"] = a.result_claim
            c["evidence"] = a.text
        else:
            cid = f"C{len(cl) + 1}"
            cl.append({"id": cid, "text": a.text, "proof": a.proof, "needs": a.needs, "verdict": None})
        st["history"].append({"at": now, "event": "claim", "n": a.n, "verdict": a.result_claim})
    elif a.action == "fail":
        st["failed_fixes"] = st.get("failed_fixes", 0) + 1
        st["history"].append({"at": now, "event": "failed fix", "note": a.text})
        n = st["failed_fixes"]
        save_state(root, st)
        if n >= 3:
            print(f"failed fixes: {n}. STOP. Ask the owner, with the hypotheses tried and what each showed.")
        elif n == 2:
            print(f"failed fixes: {n}. Re-check the repro and every assumption before the next fix.")
        else:
            print(f"failed fixes: {n}.")
        return
    elif a.action == "show":
        pass
    if a.action != "show":
        save_state(root, st)
    print(json.dumps(st, indent=2))


# ---------- repro ----------

def cmd_repro(a):
    root = find_root(a.root)
    cfg = load_config(root, required=a.serve)
    results = []

    def once(cwd):
        return run_repro(a.cmd, cwd, cfg, a.serve, a.ready_path, a.timeout)

    if a.at:
        ctx = Worktree(root, a.at, a.overlay)
    else:
        ctx = None
    cwd = ctx.__enter__() if ctx else root
    try:
        last = ""
        for i in range(a.runs):
            code, out, log = once(cwd)
            results.append(code)
            last = out + (("\n--- server log ---\n" + log) if log else "")
    finally:
        if ctx:
            ctx.__exit__()
    fails = sum(1 for c in results if c != 0)
    where = f"at {a.at[:12]}" if a.at else "in the working tree"
    if a.runs > 1:
        print(f"repro {where}: fails {fails} of {a.runs}")
    else:
        print(f"repro {where}: {'FAILS' if fails else 'passes'} (exit {results[0]})")
    print("--- output of the last run ---")
    print(last.strip()[-4000:])
    want_fail = a.expect == "fail"
    ok = (fails > 0) if want_fail else (fails == 0)
    if a.expect:
        print(f"expected {a.expect}: {'yes' if ok else 'NO'}")
        sys.exit(0 if ok else 1)


# ---------- bisect ----------

def cmd_bisect(a):
    root = find_root(a.root)
    cfg = load_config(root, required=a.serve)
    bad = git(f"rev-parse {a.bad}", root)
    good = git(f"rev-parse {a.good}", root)
    tmp = Path(tempfile.mkdtemp(prefix="studio-bisect-"))
    saved = tmp / "overlay"
    for f in a.overlay:
        (saved / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / f, saved / f)
    runner = tmp / "step.py"
    runner.write_text(f"""import os, shutil, subprocess, sys, json
sys.path.insert(0, {str(Path(__file__).parent)!r})
import studio
from pathlib import Path
cwd = Path.cwd()
saved = Path({str(saved)!r})
overlay = {a.overlay!r}
for f in overlay:
    (cwd / f).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(saved / f, cwd / f)
try:
    if {a.setup!r}:
        c, o = studio.sh({a.setup!r}, cwd, timeout={a.timeout})
        if c:
            print("setup failed, skipping commit"); sys.exit(125)
    cfg = json.loads({json.dumps(json.dumps(cfg))})
    code, out, log = studio.run_repro({a.cmd!r}, cwd, cfg, {a.serve!r}, {a.ready_path!r}, {a.timeout})
    skip = {a.skip_pattern!r}
    import re
    if skip and re.search(skip, out):
        sys.exit(125)
    sys.exit(0 if code == 0 else 1)
finally:
    subprocess.run(["git", "checkout", "--", "."], cwd=cwd, capture_output=True)
    for f in overlay:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", f], cwd=cwd, capture_output=True)
        if r.returncode:
            try: os.remove(cwd / f)
            except FileNotFoundError: pass
""")
    with Worktree(root, bad) as wt:
        sh("git bisect reset", wt)
        code, out = sh(f"git bisect start {bad} {good}", wt)
        if code:
            sys.exit(out)
        code, out = sh(f"git bisect run {sys.executable} {runner}", wt, timeout=a.timeout * 50)
        sh("git bisect reset", wt)
    shutil.rmtree(tmp, ignore_errors=True)
    m = re.search(r"^([0-9a-f]{40}) is the first bad commit", out, re.M)
    if not m:
        print(out[-3000:])
        sys.exit("bisect did not name a commit. Check that --good passes and --bad fails.")
    sha = m.group(1)
    subject = git(f"log -1 --format=%s {sha}", root)
    author_date = git(f"log -1 --format=%ad --date=short {sha}", root)
    pr = None
    pm = re.search(r"\(#(\d+)\)\s*$", subject) or re.search(r"Merge pull request #(\d+)", subject)
    if pm:
        pr = int(pm.group(1))
    else:
        c, o = sh(f"gh pr list --state merged --search {sha} --json number -q '.[0].number'", root, timeout=30)
        if not c and o.strip().isdigit():
            pr = int(o.strip())
    steps = len(re.findall(r"^Bisecting:", out, re.M))
    print(f"first bad commit {sha[:12]} {author_date} {subject}")
    print(f"pull request    {('#' + str(pr)) if pr else 'none found'}")
    print(f"steps           {steps + 1}")
    print(f"show it with    git show {sha[:12]}")
    if a.save:
        st = load_state(root)
        if st:
            st["escaped_from"] = {"commit": sha, "subject": subject, "pr": pr}
            st["history"].append({"at": dt.datetime.now().isoformat(timespec="seconds"),
                                  "event": "bisect", "commit": sha, "pr": pr})
            save_state(root, st)
            print("saved to state.json as escaped_from")


# ---------- qa ----------

def cmd_qa(a):
    root = find_root(a.root)
    cfg = load_config(root)
    st = load_state(root)
    base = git(f"rev-parse {a.base or st.get('base') or cfg['branch']}", root)
    head = git("rev-parse HEAD", root)
    dirty = git("status --porcelain --untracked-files=no", root)
    if dirty:
        sys.exit("the working tree has uncommitted changes. QA tests commits. Commit first.\n" + dirty)
    slug = st.get("slug") or "run"
    cid = (a.id or "C1").upper()
    ev = root / ".studio" / "evidence" / slug / head[:7] / cid.lower()
    ev.mkdir(parents=True, exist_ok=True)
    patterns = WEB_FAIL_PATTERNS if cfg.get("adapter") == "web" else []
    allow = cfg.get("fail_allow", [])
    suite = cfg["commands"].get("test") if a.suite else None
    widths, width_note = qa_widths(cfg) if a.screen else ([None], None)
    total = len(widths) * a.runs
    sides = {}
    for side, rev in (("before", base), ("after", head)):
        with Worktree(root, rev, a.overlay if side == "before" else ()) as wt:
            log = []
            setup = a.setup or None
            if setup:
                c, o = sh(setup, wt, timeout=a.timeout)
                log.append(f"$ {setup}\nexit {c}")
            build = cfg["commands"].get("build")
            if build:
                c, o = sh(build, wt, timeout=a.timeout)
                log.append(f"$ {build}\nexit {c}")
            runs = []
            for w in widths:
                for _ in range(a.runs):
                    env = {"STUDIO_WIDTH": str(w)} if a.screen else None
                    code, out, srvlog = run_repro(a.cmd, wt, cfg, a.serve, a.ready_path, a.timeout, env)
                    if a.screen:
                        out = f"[width {w}]\n{out}"
                    runs.append((code, out, srvlog, w))
            code, out, srvlog, _ = next((r for r in runs if r[0] != 0), runs[-1])
            bad_w = sorted({r[3] for r in runs if r[0] != 0 and r[3]})
            fails = sum(1 for r in runs if r[0] != 0)
            (ev / f"{side}.txt").write_text(f"$ {a.cmd}\nexit {code}\n\n{out}"
                                            + (f"\n--- server log ---\n{srvlog}" if srvlog else ""))
            log.append(f"$ {a.cmd}  ({len(runs)} run{'s' if len(runs) > 1 else ''}"
                       + (f", widths {', '.join(map(str, widths))}" if a.screen else "")
                       + f")\nfails {fails} of {len(runs)}, exit {code}")
            hits = match_fail_patterns(out + srvlog, patterns, allow) if side == "after" else []
            tests = (None, None)
            if suite:
                c, o = sh(suite, wt, timeout=a.timeout)
                tests = count_tests(o)
                (ev / f"suite-{side}.txt").write_text(f"$ {suite}\nexit {c}\n\n{o}")
                log.append(f"$ {suite}\nexit {c}, tests {tests[0]} ran, {tests[1]} failed")
            sides[side] = {"rev": rev, "code": code, "fails": fails, "bad_w": bad_w, "out": out, "hits": hits,
                           "tests": tests, "log": log}
    (ev / "run.txt").write_text("\n\n".join(f"[{s} {v['rev'][:7]}]\n" + "\n".join(v["log"]) for s, v in sides.items()) + "\n")
    b, h = sides["before"], sides["after"]
    reasons = []
    if b["fails"] == 0:
        reasons.append("repro passes at base, so it does not show the bug")
    if h["fails"] != 0:
        reasons.append(f"repro fails at head ({h['fails']} of {total})")
    if h["hits"]:
        reasons.append("fail patterns at head: " + "; ".join(h["hits"][:3]))
    ran, failed = h["tests"]
    min_tests = cfg.get("min_tests")
    if suite:
        if ran is None:
            reasons.append("could not count tests at head")
        elif failed:
            reasons.append(f"suite at head: {failed} failed")
        elif min_tests and ran < min_tests:
            reasons.append(f"suite at head ran {ran} tests, fewer than min_tests {min_tests}")
        elif ran == 0:
            reasons.append("suite at head ran 0 tests")
    verdict = "VERIFIED" if not reasons else "NOT VERIFIED"

    def first(s):
        if s["code"] == 0:
            return "passes (exit 0)"
        lines = [l.strip() for l in s["out"].splitlines() if l.strip()]
        key = [l for l in lines if re.search(r"Error|expected|actual|assert", l) and not l.startswith(("at ", "\u2139"))]
        why = ""
        if key:
            why = key[0]
            i = lines.index(why)
            if why.endswith(":") and i + 1 < len(lines):
                why += " " + lines[i + 1]
            why = why[:90].replace("|", "/")
        return f"fails (exit {s['code']})" + (f": {why}" if why else "")

    claim = a.claim or "Repro"
    def rate(s):
        if total == 1:
            return first(s)
        at = f" (at {', '.join(map(str, s['bad_w']))})" if a.screen and s["bad_w"] else ""
        return f"fails {s['fails']} of {total}{at}"

    rate_b, rate_h = rate(b), rate(h)
    table = [
        "## QA",
        "",
        f"| Claim | Before ({base[:7]}) | After ({head[:7]}) | Verdict |",
        "| --- | --- | --- | --- |",
        f"| {cid} {claim} | {rate_b} | {rate_h} | {verdict} |",
        "",
        f"Repro: `{a.cmd}`" + (" (app started on a free port, URL in STUDIO_URL)" if a.serve else ""),
    ]
    if suite:
        tb = b["tests"][0]
        table.append(f"Tests: {ran} ran, {ran - (failed or 0) if ran is not None else '?'} passed (base {tb if tb is not None else '?'}, with the repro added).")
    if a.screen:
        table.append(f"Widths: {', '.join(map(str, widths))} (STUDIO_WIDTH set for each run).")
    table.append(f"Evidence: .studio/evidence/{slug}/{head[:7]}/{cid.lower()}/ (before.txt, after.txt, run.txt)")
    if reasons:
        table.append("")
        table.append("Why not verified: " + "; ".join(reasons) + ".")
    text = "\n".join(table) + "\n"
    (ev.parent / "qa.md").write_text(text)
    print(text)
    if width_note:
        print("NOTE " + width_note + "\n")
    print(f"--- before (base {base[:7]}) ---\n{b['out'].strip()[-1500:]}\n")
    print(f"--- after (head {head[:7]}) ---\n{h['out'].strip()[-1500:]}")
    if st:
        rec = {"verdict": verdict, "head": head, "base": base, "reasons": reasons}
        if st.get("flow") == "feature":
            qa = st.get("qa") if isinstance(st.get("qa"), dict) and "verdict" not in st.get("qa", {}) else {}
            qa[cid] = rec
            st["qa"] = qa
            for c in st.get("claims", []):
                if c["id"] == cid:
                    c["verdict"] = verdict
        else:
            st["qa"] = rec
        save_state(root, st)
    sys.exit(0 if verdict == "VERIFIED" else 1)


# ---------- review ----------

FINDING_RE = re.compile(r"^(issue|suggestion|question|nitpick)\s*(\((blocking|non-blocking)\))?\s*:", re.I | re.M)


def parse_findings(text):
    starts = [m.start() for m in FINDING_RE.finditer(text)]
    blocks = [text[s:e].strip() for s, e in zip(starts, starts[1:] + [len(text)])]
    kept, dropped = [], []
    for b in blocks:
        b = b.split("\n\n")[0] if "\nCite:" in b.split("\n\n")[0] else b
        (kept if re.search(r"^Cite:\s*\S", b, re.M) and re.search(r"^Repro:\s*\S", b, re.M) else dropped).append(b)
    return kept, dropped


def build_briefs(root, cfg, base, body_file, spec_file=None):
    ref = (SHARED / "references" / "review.md").read_text()
    sections = {}
    for m in re.finditer(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", ref, re.S | re.M):
        sections[m.group(1).strip()] = m.group(2).strip()
    diff = git(f"diff {base}...HEAD", root)
    stat = git(f"diff --stat {base}...HEAD", root)
    body = Path(body_file).read_text() if body_file else "(no PR body given)"
    if spec_file:
        body += f"\n\n## Spec ({spec_file}). The PR's claims come from here\n" + (root / spec_file).read_text()
    rules = []
    for f in cfg.get("rules", []):
        p = root / f
        if p.exists():
            rules.append(f"### {f}\n{p.read_text()[:20000]}")
    shared = (f"Repo: {root}\nBase: {base}\nYou may read files and run read-only commands "
              f"(tests, git log, git show). Do not edit files, commit or push.\n\n"
              f"## PR body (the claims)\n{body}\n\n## Diff stat\n{stat}\n\n## Diff\n```diff\n{diff}\n```\n")
    out = {}
    for name in ("Spec reviewer", "Standards reviewer"):
        extra = "\n\n## Project rules\n" + ("\n\n".join(rules) if rules else "none") if name == "Standards reviewer" else ""
        out[name] = (f"{sections['Shared']}\n\n{sections[name]}\n\n{sections['Finding format']}"
                     f"{extra}\n\n{shared}")
    return out


def cmd_review(a):
    root = find_root(a.root)
    cfg = load_config(root)
    st = load_state(root)
    base = git(f"rev-parse {a.base or st.get('base') or cfg['branch']}", root)
    rnd = a.round
    d = root / ".studio" / "review" / f"round-{rnd}"
    d.mkdir(parents=True, exist_ok=True)
    briefs = build_briefs(root, cfg, base, a.body, a.spec or st.get('spec'))
    files = {}
    for name, text in briefs.items():
        key = name.split()[0].lower()
        p = d / f"{key}-brief.md"
        p.write_text(text)
        files[key] = p
    if a.tool == "brief":
        for k, p in files.items():
            print(f"{k} brief: {p}")
        print("Give each brief to a fresh subagent that has not seen this conversation, in parallel.\n"
              f"Save each reply to {d}/<spec|standards>.md, then run `studio.py review --parse --round {rnd}`.")
        return

    def run(key):
        brief = files[key]
        reply = d / f"{key}.md"
        if a.tool == "claude":
            cmd = (f"claude -p --no-session-persistence --tools Read,Grep,Glob,Bash "
                   f"--allowedTools Read,Grep,Glob,Bash > {reply} < {brief}")
        else:
            cmd = (f"codex exec --ephemeral --skip-git-repo-check --sandbox read-only -C {root} "
                   f"-o {reply} - < {brief} > {d / (key + '.log')} 2>&1")
        code, out = sh(cmd, root, timeout=a.timeout)
        if out.strip():
            (d / f"{key}.log").open("a").write(out)
        return key, code

    with ThreadPoolExecutor(2) as ex:
        res = list(ex.map(run, files))
    for k, code in res:
        if code:
            print(f"{k} reviewer exited {code}. Output in {d / (k + '.md')}")
    report_review(d)


def report_review(d):
    blocking = 0
    for key in ("spec", "standards"):
        p = d / f"{key}.md"
        if not p.exists():
            print(f"{key}: no reply at {p}")
            continue
        kept, dropped = parse_findings(p.read_text())
        print(f"=== {key} reviewer: {len(kept)} findings, {len(dropped)} dropped (no Cite or Repro) ===")
        for f in kept:
            if re.match(r"^issue\s*\(blocking\)", f, re.I):
                blocking += 1
            print(f + "\n")
    print(f"blocking findings: {blocking}")


def cmd_review_parse(a):
    root = find_root(a.root)
    report_review(root / ".studio" / "review" / f"round-{a.round}")


# ---------- prcheck ----------

def pr_body_problems(body, flow, size, issue, spec_link_ok=True):
    """Shape checks on a PR body. Shared by prcheck and ghcheck."""
    problems = []
    lines = body.rstrip().splitlines()
    if len(lines) >= BODY_MAX["pr"]:
        problems.append(f"body is {len(lines)} lines. Keep it under {BODY_MAX['pr']}.")
    heads = re.findall(r"^## (.+?)\s*$", body, re.M)
    unknown = [h for h in heads if h not in PR_HEADINGS]
    if unknown:
        problems.append(f"unknown headings: {unknown}. Use: {PR_HEADINGS}")
    order = [PR_HEADINGS.index(h) for h in heads if h in PR_HEADINGS]
    if order != sorted(order):
        problems.append(f"headings out of order: {heads}. Order: {PR_HEADINGS}")
    for need in PR_REQUIRED.get(flow, PR_REQUIRED["fix"]):
        if need not in heads:
            problems.append(f"missing ## {need}")
    if flow == "feature" and "Root cause" in heads:
        problems.append("a feature PR has no ## Root cause")
    if issue and not re.search(rf"\bFixes #{issue}\b", body):
        problems.append(f"no 'Fixes #{issue}' line")
    if size in ("medium", "large"):
        if "Claims" not in heads:
            problems.append(f"{size} {flow} with no ## Claims")
        elif size == "large":
            claims = re.search(r"^## Claims\s*$(.*?)(?=^## |\Z)", body, re.S | re.M).group(1)
            if not (re.search(r"docs/specs/\S+\.md", claims) or re.search(r"^Proof:", claims, re.M)):
                problems.append("large work: ## Claims must link docs/specs/<feature>.md or carry Proof: lines")
        elif not re.search(r"^Proof:", body, re.M):
            problems.append("claims have no Proof: line")
        if "QA" not in heads:
            problems.append(f"{size} {flow} with no ## QA table yet (run studio.py qa)")
    return problems, lines, heads


def title_problems(title, kind="pr"):
    if title is None:
        return []
    t = title.strip()
    out = []
    if len(t) > TITLE_MAX:
        why = ", since it becomes the squash subject" if kind == "pr" else ""
        out.append(f"title is {len(t)} characters. Keep it at {TITLE_MAX} or fewer{why}.")
    if t.endswith("."):
        out.append("title ends with a period")
    return out


def diff_size_note(added, deleted, size, slice_run):
    total = added + deleted
    key = "slice" if slice_run else (size or "small")
    cap = DIFF_WARN.get(key)
    if cap and total > cap:
        return (f"diff is {total} changed lines (+{added} -{deleted}), over the {key} guide of about {cap}. "
                "If the work outgrew its size, stop, re-size and tell the owner.")
    return None


def numstat(base, root):
    out = git(f"diff --numstat {base}...HEAD", root, check=False)
    a = d = 0
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            a += int(parts[0]); d += int(parts[1])
    return a, d


def cmd_prcheck(a):
    root = find_root(a.root)
    cfg = load_config(root, required=False) or {}
    st = load_state(root)
    body = Path(a.body).read_text()
    flow = a.flow or st.get("flow") or "fix"
    size = a.size or st.get("size")
    issue = a.issue or st.get("issue")
    problems, lines, heads = pr_body_problems(body, flow, size, issue)
    problems += title_problems(a.title)
    base = a.base or st.get("base") or cfg.get("branch") or "main"
    diff = git(f"diff {base}...HEAD", root, check=False)
    added = [l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]
    tagged = [l.strip() for l in added if DEBUG_TAG in l]
    if tagged:
        problems.append(f"{len(tagged)} added lines still carry {DEBUG_TAG}: " + " | ".join(tagged[:3]))
    only = [l.strip() for l in added if re.search(r"\b(test|it|describe)\.only\(", l)]
    if only:
        problems.append("focused test left in: " + " | ".join(only[:3]))
    code, out = sh(f"git grep -n {DEBUG_TAG} -- . ':!*.md'", root)
    if out.strip():
        problems.append(f"{DEBUG_TAG} still in the tree:\n    " + out.strip().replace("\n", "\n    "))
    note = diff_size_note(*numstat(base, root), size, bool(st.get("slice")))
    if problems:
        print("PR check failed:")
        for p in problems:
            print(" - " + p)
        if note:
            print(" ! " + note)
        sys.exit(1)
    print(f"PR check passed: {len(lines)} lines, headings {heads}, no {DEBUG_TAG} lines, no focused tests"
          + (", title ok" if a.title else "") + ".")
    if note:
        print(" ! " + note)


# ---------- docscheck ----------

DOC_RULES = [
    # (regex relative to the docs folder, label, line cap or None)
    (r"product\.md", "product", 60),
    (r"specs/[a-z0-9][a-z0-9-]*\.md", "spec", 80),
    (r"adr/\d{4}-[a-z0-9-]+\.md", "adr", None),
    (r"versions/v?\d+(\.\d+){0,2}\.md", "tracker", 30),
    (r"glossary\.md", "glossary", None),
    (r"mistakes\.md", "mistakes", None),
    (r"handoff\.md", "handoff", 60),
    (r"audits\.md", "audits", None),
]
PRODUCT_HEADINGS = ["Problem", "For", "MVP", "Journeys", "Later", "Constraints", "Done when", "Decisions"]
SPEC_HEADINGS = ["Goal", "Claims", "Not doing", "Decisions", "Open questions"]
README_MAX = 150
SKIP_DIRS = {"node_modules", ".git", ".studio", "dist", "build", ".next", "out", "vendor", ".venv", ".ui-run"}


def adr_sentences(text):
    body = "\n".join(l for l in text.splitlines()
                     if l.strip() and not l.startswith("#") and not re.match(r"^(Status|Superseded by|Gate):", l))
    return [x for x in re.split(r"(?<=[.!?])\s+", body.strip()) if x.strip()]


def spec_problems(rel, text, ready=False):
    out = []
    if not re.search(r"^Status:\s*\S", text, re.M):
        out.append(f"{rel}: no Status: line (building, or done in vX with the PRs)")
    heads = re.findall(r"^## (.+?)\s*$", text, re.M)
    missing = [h for h in SPEC_HEADINGS if h not in heads]
    if missing:
        out.append(f"{rel}: missing headings {missing}")
    for m in re.finditer(r"^### (C\d+)\..*?(?=^### |^## |\Z)", text, re.S | re.M):
        if not re.search(r"^Proof:\s*\S", m.group(0), re.M):
            out.append(f"{rel}: claim {m.group(1)} has no Proof: line")
        if not re.search(r"^Needs:\s*(live|test|static|read|said)\b", m.group(0), re.M):
            out.append(f"{rel}: claim {m.group(1)} has no Needs: line (live, test, static, read or said)")
    if ready:
        oq = re.search(r"^## Open questions\s*$(.*?)(?=^## |\Z)", text, re.S | re.M)
        if oq and oq.group(1).strip().lower() not in ("", "none", "none."):
            out.append(f"{rel}: open questions must be empty before building starts")
    return out


def cmd_docscheck(a):
    root = find_root(a.root)
    cfg = load_config(root, required=False) or {}
    docs_rel = (cfg.get("docs") or "docs/").rstrip("/")
    docs = root / docs_rel
    allow = set(cfg.get("docs_allow", []))
    problems, seen = [], 0
    if docs.exists():
        for f in sorted(docs.rglob("*")):
            if f.is_dir() or f.name.startswith("."):
                continue
            rel = f.relative_to(docs).as_posix()
            seen += 1
            rule = next((r for r in DOC_RULES if re.fullmatch(r[0], rel)), None)
            if not rule:
                if f"{docs_rel}/{rel}" not in allow and rel not in allow:
                    problems.append(f"{docs_rel}/{rel}: not an allowed doc type. Add it to docs_allow in "
                                    ".studio/config.json only after the owner's yes")
                continue
            text = f.read_text(errors="replace")
            n = len(text.rstrip().splitlines())
            if rule[2] and n > rule[2]:
                hint = " Split the feature." if rule[1] == "spec" else ""
                problems.append(f"{docs_rel}/{rel}: {n} lines, cap {rule[2]}.{hint}")
            if rule[1] == "adr":
                k = len(adr_sentences(text))
                if k > 3:
                    problems.append(f"{docs_rel}/{rel}: {k} sentences, cap 3")
            if rule[1] == "product":
                heads = re.findall(r"^## (.+?)\s*$", text, re.M)
                miss = [h for h in PRODUCT_HEADINGS if not any(x.startswith(h) for x in heads)]
                if miss:
                    problems.append(f"{docs_rel}/{rel}: missing headings {miss}")
            if rule[1] == "spec":
                problems += [f"{docs_rel}/{p}" for p in spec_problems(rel, text, ready=(a.ready == rel or a.ready == f.name))]
    for f in root.rglob("*"):
        if any(part in SKIP_DIRS for part in f.relative_to(root).parts):
            continue
        if f.is_file() and f.name.lower() == "readme.md":
            n = len(f.read_text(errors="replace").rstrip().splitlines())
            if n > README_MAX:
                problems.append(f"{f.relative_to(root)}: {n} lines, cap {README_MAX}. Move the rest to the doc it belongs in")
        if f.is_file() and f.name.lower() == "changelog.md":
            problems.append(f"{f.relative_to(root)}: no hand-kept changelog. Release notes come from squash commits at tag time")
    base = a.base
    if base:
        changed = git(f"diff --name-only {base}...HEAD -- {docs_rel}/specs", root, check=False).split()
        for rel in changed:
            code, old = sh(f"git show {base}:{rel}", root)
            if code == 0 and re.search(r"^Status:\s*done\b", old, re.M | re.I):
                problems.append(f"{rel}: a done spec is frozen, but this branch changes it")
    if problems:
        print(f"docs check failed ({seen} files in {docs_rel}/):")
        for p in problems:
            print(" - " + p)
        sys.exit(1)
    print(f"docs check passed: {seen} files in {docs_rel}/, README and changelog rules ok"
          + (f", no frozen spec changed since {base}" if base else "") + ".")


# ---------- ghcheck ----------

def issue_problems(body, title, labels, kind):
    out = []
    lines = body.rstrip().splitlines()
    if len(lines) > BODY_MAX["issue"]:
        out.append(f"issue body is {len(lines)} lines. Keep it at {BODY_MAX['issue']} or fewer.")
    heads = re.findall(r"^## (.+?)\s*$", body, re.M)
    if kind == "slice":
        if not re.search(r"^Part of #\d+\.", body, re.M):
            out.append("a slice issue starts with 'Part of #N.' and the spec path")
        if not re.search(r"docs/specs/\S+\.md", body):
            out.append("a slice issue names its spec, docs/specs/<feature>.md")
        missing = [h for h in SLICE_HEADINGS if h not in heads]
        if missing:
            out.append(f"slice issue missing headings {missing}")
    elif kind == "bug":
        missing = [h for h in BUG_HEADINGS if h not in heads]
        if missing:
            out.append(f"bug issue missing headings {missing}")
    elif kind == "parent":
        if not re.search(r"docs/specs/\S+\.md", body):
            out.append("a feature parent issue links its spec, docs/specs/<feature>.md")
    bad = [l for l in labels if l not in LABELS]
    if bad:
        out.append(f"labels {bad} not allowed. Use only {sorted(LABELS)}")
    out += title_problems(title, kind)
    return out


def gh_json(cmd, root):
    code, out = sh(cmd, root)
    if code:
        sys.exit(f"gh failed ({code}): {cmd}\n{out}")
    return json.loads(out)


def cmd_ghcheck(a):
    root = find_root(a.root)
    st = load_state(root)
    labels = [x for x in (a.labels or "").split(",") if x]
    if a.pr:
        d = gh_json(f"gh pr view {a.pr} --json title,body,additions,deletions,labels", root)
        flow = a.flow or st.get("flow") or "feature"
        problems, lines, heads = pr_body_problems(d["body"], flow, a.size or st.get("size"), a.issue or st.get("issue"))
        problems += title_problems(d["title"])
        note = diff_size_note(d["additions"], d["deletions"], a.size or st.get("size"), a.kind == "slice")
        what = f"PR #{a.pr}"
    elif a.issue_number:
        d = gh_json(f"gh issue view {a.issue_number} --json title,body,labels", root)
        problems = issue_problems(d["body"], d["title"], [l["name"] for l in d["labels"]], a.kind)
        note, what = None, f"issue #{a.issue_number}"
    else:
        if not a.body:
            sys.exit("ghcheck needs --pr N, --issue-number N, or --body FILE (with --title)")
        body = Path(a.body).read_text()
        if a.kind == "pr":
            flow = a.flow or st.get("flow") or "feature"
            problems, lines, heads = pr_body_problems(body, flow, a.size or st.get("size"), a.issue or st.get("issue"))
            problems += title_problems(a.title)
        else:
            problems = issue_problems(body, a.title, labels, a.kind)
        note, what = None, f"{a.kind} body {a.body}"
    if problems:
        print(f"{what}: check failed")
        for p in problems:
            print(" - " + p)
        if note:
            print(" ! " + note)
        sys.exit(1)
    print(f"{what}: check passed")
    if note:
        print(" ! " + note)


# ---------- brief ----------

def cmd_brief(a):
    root = find_root(a.root)
    tpl = (SHARED / "references" / "roles" / f"{a.role}.md").read_text()
    m = re.search(r"^```markdown\n(.*?)^```", tpl, re.S | re.M)
    text = m.group(1) if m else tpl

    def read(p):
        return Path(p).read_text() if p else "(none)"

    cfg = load_config(root, required=False) or {}
    rules = "\n\n".join(f"### {f}\n{(root / f).read_text()[:20000]}" for f in cfg.get("rules", []) if (root / f).exists()) or "(none)"
    fill = {
        "issue": read(a.issue_body),
        "spec": read(a.spec),
        "design": read(a.design),
        "adrs": "\n\n".join(Path(p).read_text() for p in (a.adr or [])) or "(none)",
        "rules": rules,
        "files": ", ".join(a.files or []) or "(none)",
        "question": a.question or "(none)",
    }
    for k, v in fill.items():
        text = text.replace("{" + k + "}", v)
    left = re.findall(r"\{[a-z]+\}", text)
    out = Path(a.out) if a.out else root / ".studio" / "briefs" / f"{a.role}-{a.slug or 'run'}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(f"wrote {out}" + (f". Unfilled: {sorted(set(left))}" if left else ""))


# ---------- compound ----------

def cmd_compound(a):
    root = find_root(a.root)
    cfg = load_config(root, required=False) or {}
    docs = root / (cfg.get("docs") or "docs/")
    docs.mkdir(parents=True, exist_ok=True)
    p = docs / "mistakes.md"
    header = ("# Mistakes log\n\nOne row per mistake whose fix landed. A class that happens twice needs an enforcer.\n\n"
              "| Date | PR | Class | What happened | Enforcer |\n| --- | --- | --- | --- | --- |\n")
    text = p.read_text() if p.exists() else header
    rows = [r for r in text.splitlines() if r.startswith("| ") and not r.startswith("| Date") and not r.startswith("| ---")]
    cls = a.cls.strip().lower()
    prior = [r for r in rows if r.split("|")[3].strip().lower() == cls]
    escaped = cls == "escaped defect"
    enforcer = a.enforcer or ("audit" if escaped else "candidate" if not prior else "needs enforcer")
    pr = f"#{a.pr}" if a.pr else "-"
    row = f"| {dt.date.today().isoformat()} | {pr} | {cls} | {a.what.replace('|', '/')} | {enforcer} |"
    if not text.endswith("\n"):
        text += "\n"
    p.write_text(text + row + "\n")
    print(f"added to {p.relative_to(root)}:\n{row}")
    if escaped:
        print("\nescaped defects feed /audit. No enforcer is proposed for the class itself.")
    elif prior:
        print(f"\nclass '{cls}' has happened {len(prior) + 1} times. It is recurring.")
        print("Propose an enforcer at the highest level that works: types or structure, lint, test, hook, rule line.")
        print("Prove it (pass, forced fail, pass), get the owner's yes, land it in its own PR, add it to the AGENTS.md rule table.")
    else:
        print(f"\nfirst time for class '{cls}'. It stays a candidate.")


# ---------- widths ----------

def cmd_widths(a):
    root = find_root(a.root)
    cfg = load_config(root)
    if not a.widths:
        w = cfg.get("widths")
        if w:
            print("widths " + ", ".join(map(str, w)))
        else:
            print("widths not set. Ask the owner which widths screen claims need, recommending responsive "
                  "(390, 768, 1280). Until then QA uses 1280.")
            sys.exit(3)
        return
    w = [int(x) for x in a.widths.replace(" ", "").split(",") if x]
    cfg["widths"] = w
    (root / ".studio" / "config.json").write_text(json.dumps(cfg, indent=2) + "\n")
    print("saved widths " + ", ".join(map(str, w)) + " to .studio/config.json")



# ---------- build: tracker ----------

STAGES = [
    ("idea", "one paragraph in docs/product.md"),
    ("grill", "docs/product.md"),
    ("wireframe", "wireframe/index.html"),
    ("design", "not chosen"),
    ("specs", "docs/specs/, docs/adr/"),
    ("tickets", "milestone {v}"),
    ("build", "0 of 0 closed"),
    ("design pass", "waiting on the design"),
    ("release", "tag {v}"),
]
TRACKER_MAX = 30
STAGE_RE = re.compile(r"^- \[( |x)\] ([a-z ]+?):\s*(.*)$")


def tracker_path(root, version):
    cfg = load_config(root, required=False) or {}
    return root / (cfg.get("docs") or "docs/") / "versions" / f"{version}.md"


def current_version(root, given=None):
    if given:
        return given
    st = load_state(root)
    if st.get("flow") == "build" and st.get("version"):
        return st["version"]
    cfg = load_config(root, required=False) or {}
    vdir = root / (cfg.get("docs") or "docs/") / "versions"
    files = sorted(vdir.glob("*.md")) if vdir.exists() else []
    if not files:
        sys.exit("no tracker. Start one with `studio.py tracker init --version v0.1.0`.")
    return files[-1].stem


def read_tracker(root, version):
    p = tracker_path(root, version)
    if not p.exists():
        sys.exit(f"no tracker at {p.relative_to(root)}. Start one with `studio.py tracker init --version {version}`.")
    text = p.read_text()
    stages = []
    for line in text.splitlines():
        m = STAGE_RE.match(line)
        if m:
            stages.append({"key": m.group(2), "done": m.group(1) == "x", "note": m.group(3)})
    later = re.search(r"^## Later\s*$(.*?)(?=^## |\Z)", text, re.S | re.M)
    later = [l[2:] for l in (later.group(1) if later else "").splitlines() if l.startswith("- ")]
    head = re.search(r"^# .*$", text, re.M).group(0)
    meta = dict(re.findall(r"^(MVP|Path|Product):\s*(.*)$", text, re.M))
    return p, head, meta, stages, later


def render_tracker(head, meta, stages, later):
    out = [head, ""]
    for k in ("Product", "MVP", "Path"):
        if k in meta:
            out.append(f"{k}: {meta[k]}")
    out += ["", "## Stages"]
    for st in stages:
        out.append(f"- [{'x' if st['done'] else ' '}] {st['key']}: {st['note']}")
    out += ["", "## Later"]
    out += [f"- {l}" for l in later] or ["- none"]
    return "\n".join(out) + "\n"


def write_tracker(p, head, meta, stages, later):
    text = render_tracker(head, meta, stages, later)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    n = len(text.rstrip().splitlines())
    if n > TRACKER_MAX:
        print(f" ! tracker is {n} lines, cap {TRACKER_MAX}. Move old Later lines into the next version's grill.")


def build_counts(root):
    st = load_state(root)
    t = [x for x in (st.get("tickets", []) if st.get("flow") == "build" else []) if x["status"] != "parent"]
    return sum(1 for x in t if x["status"] == "merged"), len(t)


def cmd_tracker(a):
    root = find_root(a.root)
    if a.action == "init":
        v = a.version or sys.exit("tracker init needs --version, such as v0.1.0")
        p = tracker_path(root, v)
        if p.exists() and not a.force:
            sys.exit(f"{p.relative_to(root)} exists. Use `tracker show`.")
        stages = [{"key": k, "done": False, "note": n.format(v=v)} for k, n in STAGES]
        meta = {"Product": a.product or root.name, "MVP": "yes" if a.mvp else "no", "Path": "not chosen"}
        write_tracker(p, f"# {v} tracker", meta, stages, [])
        print(f"wrote {p.relative_to(root)}")
        return
    v = current_version(root, a.version)
    p, head, meta, stages, later = read_tracker(root, v)
    by = {s["key"]: s for s in stages}
    if a.action in ("tick", "note"):
        key = a.stage
        if key not in by:
            sys.exit(f"no stage '{key}'. Stages: {[s['key'] for s in stages]}")
        if a.action == "tick":
            by[key]["done"] = True
        if a.note:
            by[key]["note"] = a.note
    elif a.action == "path":
        if a.stage not in ("session", "handoff"):
            sys.exit("tracker path takes session or handoff")
        meta["Path"] = a.stage
        if a.stage == "session":
            by["design"]["note"] = "design session, design/ and DESIGN.md"
            by["design pass"].update(done=True, note="not needed, designed in session")
        else:
            by["design"]["note"] = "handed off, docs/handoff.md"
            by["design pass"].update(done=False, note="waiting on the handoff")
    elif a.action == "later":
        later = [l for l in later if l != "none"]
        later.append(a.stage + (f" (removed in #{a.pr})" if a.pr else ""))
    closed, total = build_counts(root)
    if total:
        by["build"]["note"] = f"{closed} of {total} closed"
    if a.action != "show":
        write_tracker(p, head, meta, stages, later)
    print(render_tracker(head, meta, stages, later).rstrip())
    nxt = next((s for s in stages if not s["done"]), None)
    print("\nnext stage: " + (f"{nxt['key']} ({nxt['note']})" if nxt else "none. Every stage is done"))
    if a.action == "show":
        st = load_state(root)
        if st.get("flow") == "build" and st.get("tickets"):
            print()
            print_tickets(root, st)


# ---------- build: tickets ----------

def ensure_gitignore(root, want):
    """Ignore paths without dirtying the checkout: .git/info/exclude, never .gitignore."""
    gi = root / git("rev-parse --git-common-dir", root) / "info" / "exclude"
    gi.parent.mkdir(parents=True, exist_ok=True)
    tracked = (root / ".gitignore").read_text().splitlines() if (root / ".gitignore").exists() else []
    want = [w for w in want if w not in tracked]
    raw = gi.read_text() if gi.exists() else ""
    add = [w for w in want if w not in raw.splitlines()]
    if add:
        with gi.open("a") as fh:
            if raw and not raw.endswith("\n"):
                fh.write("\n")
            fh.write("\n".join(add) + "\n")
    return add


def build_state(root):
    st = load_state(root)
    if st.get("flow") != "build":
        sys.exit("state.json holds no /build run. Start one with `studio.py state init --flow build --slug v0.1.0`.")
    return st


def ticket(st, n):
    t = next((x for x in st["tickets"] if x["n"] == n), None)
    if not t:
        sys.exit(f"no ticket {n}. Tickets: {[x['n'] for x in st['tickets']]}")
    return t


def pid_alive(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:
        out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        return bool(out) and not out.startswith("Z")
    except OSError:
        return True


def coder_state(t):
    c = t.get("coder") or {}
    if not c:
        return "-"
    if c.get("tool") == "subagent":
        return "subagent"
    if pid_alive(c.get("pid")):
        return "running"
    done = Path(c["exit_file"]).read_text().strip() if c.get("exit_file") and Path(c["exit_file"]).exists() else None
    return f"exited {done}" if done is not None else "stopped"


def ready_tickets(st):
    merged = {x["n"] for x in st["tickets"] if x["status"] == "merged"}
    active = [x for x in st["tickets"] if x["status"] in ("building", "pr")]
    busy = set(f for x in active for f in x.get("files", []))
    picks, reasons = [], {}
    for x in st["tickets"]:
        if x["status"] != "open":
            continue
        blockers = [b for b in x.get("blocked_by", []) if b not in merged]
        if blockers:
            reasons[x["n"]] = f"blocked by {', '.join('#' + str(b) for b in blockers)}"
            continue
        clash = sorted(set(x.get("files", [])) & busy)
        if clash:
            reasons[x["n"]] = f"shares files with a running ticket: {', '.join(clash)}"
            continue
        if not x.get("files"):
            reasons[x["n"]] = "no planned files. Add --files before running it in parallel"
            continue
        if len(active) + len(picks) >= 3:
            reasons[x["n"]] = "3 tickets already running"
            continue
        picks.append(x["n"])
        busy |= set(x["files"])
    return picks, reasons


def print_tickets(root, st):
    t = st["tickets"]
    work = [x for x in t if x["status"] != "parent"]
    closed = sum(1 for x in work if x["status"] == "merged")
    print(f"{st.get('version', '')}  {closed} of {len(work)} closed")
    print()
    print(f"{'#':<5} {'kind':<10} {'status':<9} {'coder':<12} {'PR':<6} {'blocked by':<11} title")
    for x in t:
        bl = ",".join(f"#{b}" for b in x.get("blocked_by", [])) or "-"
        pr = f"#{x['pr']}" if x.get("pr") else "-"
        note = f"   {x['note']}" if x.get("note") else ""
        print(f"#{x['n']:<4} {x['kind']:<10} {x['status']:<9} {coder_state(x):<12} {pr:<6} {bl:<11} {x['title']}{note}")
    picks, reasons = ready_tickets(st)
    if any(x["status"] == "open" for x in t):
        print("\nready to start now: " + (", ".join(f"#{n}" for n in picks) or "none"))
        for n, r in reasons.items():
            print(f"  #{n} waits: {r}")


def default_branch_of(root):
    cfg = load_config(root, required=False) or {}
    return cfg.get("branch") or default_branch(root)


def coder_cmd(tool, wt, brief, report, log, root):
    if tool == "claude":
        return (f"claude -p --no-session-persistence --permission-mode acceptEdits "
                f"--allowedTools Bash Read Edit Write Glob Grep < '{brief}' > '{report}' 2> '{log}'")
    gitdir = git("rev-parse --git-common-dir", root)
    gitdir = str((root / gitdir).resolve()) if not os.path.isabs(gitdir) else gitdir
    # Codex keeps the workdir's own git dir read-only unless it is named as a writable root.
    # A linked worktree's git dir is <common>/worktrees/<name>, so both go in.
    wt_gitdir = git("rev-parse --absolute-git-dir", Path(wt))
    tmp = os.environ.get("TMPDIR", "/tmp")
    home = os.environ.get("CODEX_HOME")
    # Pass a non-default CODEX_HOME through, so a coder uses the same home as the session.
    # The owner's real runs leave it unset, and codex then uses ~/.codex.
    prefix = f"CODEX_HOME='{home}' " if home else ""
    roots = json.dumps([gitdir, wt_gitdir, tmp] + ([home] if home else []))
    return (f"{prefix}codex exec --ephemeral --skip-git-repo-check -C '{wt}' --sandbox workspace-write "
            f"-c sandbox_workspace_write.network_access=true "
            f"-c 'sandbox_workspace_write.writable_roots={roots}' "
            f"-o '{report}' - < '{brief}' > '{log}' 2>&1")


def rerun_after_rebase(root, t, cfg, base):
    wt = Path(t["worktree"])
    code, out = sh(f"git rebase {base}", wt)
    if code:
        sh("git rebase --abort", wt)
        return f"rebase on {base} hit a conflict. Aborted. The coder or the owner must resolve it"
    test = (cfg.get("commands") or {}).get("test")
    if not test:
        return f"rebased on {base}. No test command in the config"
    code, out = sh(test, wt, timeout=900)
    ran, _ = count_tests(out)
    if code:
        return f"rebased on {base}. Suite FAILED after the rebase (exit {code})"
    pushed = ""
    if not sh("git remote get-url origin", wt)[0]:
        c2, o2 = sh(f"git push --force-with-lease origin {t['branch']}", wt)
        pushed = ", pushed" if c2 == 0 else f", push failed: {o2.strip()[:80]}"
    return f"rebased on {base}, suite passed ({ran if ran is not None else '?'} tests){pushed}"


def cmd_tickets(a):
    root = find_root(a.root)
    st = build_state(root)
    cfg = load_config(root, required=False) or {}
    now = dt.datetime.now().isoformat(timespec="seconds")
    act = a.action

    if act == "add":
        n = a.n or (max([x["n"] for x in st["tickets"]] or [0]) + 1)
        if any(x["n"] == n for x in st["tickets"]):
            sys.exit(f"ticket {n} exists")
        if a.kind not in LABELS:
            sys.exit(f"kind must be one of {sorted(LABELS)}")
        slug = re.sub(r"[^a-z0-9]+", "-", a.title.lower()).strip("-")[:40]
        prefix = "fix" if a.kind == "bug" else "feat"
        t = {"n": n, "title": a.title, "kind": a.kind, "parent": a.parent, "blocked_by": a.blocked_by or [],
             "files": a.files or [], "body": a.body, "spec": a.spec, "claims": [],
             "status": "parent" if a.issue_kind == "parent" else "open", "branch": f"{prefix}/{n}-{slug}", "worktree": None, "pr": None,
             "draft_number": not a.n, "note": None}
        if a.pattern:
            if a.pattern not in OV_PATTERNS:
                sys.exit(f"pattern must be one of {OV_PATTERNS}")
            t["pattern"] = a.pattern
        if a.covers:
            t["covers"] = a.covers
        if a.body:
            kind = a.issue_kind or ("bug" if a.kind == "bug" else "slice" if a.parent else "issue")
            labels = a.kind
            code, out = sh(f"python3 -I '{Path(__file__).resolve()}' ghcheck --root '{root}' --kind {kind} "
                           f"--body '{a.body}' --title {json.dumps(a.title)} --labels {labels}", root)
            print(out.strip())
            if code:
                sys.exit("fix the issue body, then add the ticket again")
        st["tickets"].append(t)
        st["history"].append({"at": now, "event": f"ticket {n} added"})
        save_state(root, st)
        print(f"added ticket #{n}: {a.title}" + (" (draft number, swap in the GitHub number with `tickets renumber`)" if not a.n else ""))
        return

    if act == "renumber":
        t = ticket(st, a.n)
        new = a.to or sys.exit("renumber needs --to <issue number>")
        for x in st["tickets"]:
            x["blocked_by"] = [new if b == a.n else b for b in x.get("blocked_by", [])]
            if x.get("parent") == a.n:
                x["parent"] = new
        t["n"], t["draft_number"] = new, False
        save_state(root, st)
        print(f"ticket now #{new}")
        return

    if act in ("show", "plan"):
        if act == "plan":
            print(f"{st.get('version')} plan\n")
            pat = any(x.get("pattern") for x in st["tickets"])
            print(f"{'#':<5} {'kind':<10} " + (f"{'pattern':<16} " if pat else "") + f"{'parent':<7} {'blocked by':<11} {'files':<34} title")
            for x in st["tickets"]:
                print(f"#{x['n']:<4} {x['kind']:<10} " + (f"{x.get('pattern') or '-':<16} " if pat else "") + f"{('#' + str(x['parent'])) if x.get('parent') else '-':<7} "
                      f"{','.join('#' + str(b) for b in x.get('blocked_by', [])) or '-':<11} "
                      f"{', '.join(x.get('files', []))[:33]:<34} {x['title']}")
            picks, reasons = ready_tickets(st)
            print(f"\nfirst parallel batch: {', '.join('#' + str(n) for n in picks) or 'none'}")
            return
        print_tickets(root, st)
        return

    if act == "ready":
        picks, reasons = ready_tickets(st)
        print("ready: " + (" ".join(str(n) for n in picks) or "none"))
        for n, r in reasons.items():
            print(f"  #{n} waits: {r}")
        return

    if act == "start":
        t = ticket(st, a.n)
        picks, reasons = ready_tickets(st)
        if t["status"] != "open":
            sys.exit(f"ticket #{a.n} is {t['status']}, not open")
        if a.n not in picks and not a.force:
            sys.exit(f"ticket #{a.n} can't start now: {reasons.get(a.n, 'not ready')}")
        base = default_branch_of(root)
        add = ensure_gitignore(root, [".studio/worktrees/", ".studio/briefs/", ".studio/coders/", ".studio/issues/", ".studio/release/"])
        wt = root / ".studio" / "worktrees" / f"t{t['n']}"
        if not wt.exists():
            code, out = sh(f"git worktree add -b {t['branch']} '{wt}' {base}", root)
            if code:
                sys.exit(f"git worktree add failed:\n{out}")
        brief_out = root / ".studio" / "briefs" / f"coder-t{t['n']}.md"
        args = ["python3", "-I", str(Path(__file__).resolve()), "brief", "coder", "--root", str(root),
                "--slug", f"t{t['n']}", "--out", str(brief_out)]
        if t.get("body"):
            args += ["--issue-body", t["body"]]
        if t.get("spec"):
            args += ["--spec", str(root / t["spec"])]
        if (root / "DESIGN.md").exists():
            args += ["--design", str(root / "DESIGN.md")]
        adrs = sorted((root / (cfg.get("docs") or "docs/") / "adr").glob("*.md")) if (root / (cfg.get("docs") or "docs/") / "adr").exists() else []
        if adrs:
            args += ["--adr"] + [str(x) for x in adrs]
        if t.get("files"):
            args += ["--files"] + t["files"]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            sys.exit(r.stdout + r.stderr)
        where = (f"\n## Where\n\nTicket #{t['n']}: {t['title']}\nWorktree: {wt}\nBranch: {t['branch']} "
                 f"(from {base})\nPR title: {t['title']}\nPR body file: {wt}/.studio/pr/t{t['n']}.md\n"
                 f"studio.py: python3 -I {Path(__file__).resolve()} (pass --root {wt})\n"
                 f"Work only inside the worktree. Do not touch {root} itself.\n")
        if a.notes:
            where += f"\n## Run notes from the owner\n\n{Path(a.notes).read_text().strip()}\n"
        brief_out.write_text(brief_out.read_text() + where)
        t.update(status="building", worktree=str(wt), started=now, brief=str(brief_out))
        st["history"].append({"at": now, "event": f"ticket {t['n']} started"})
        save_state(root, st)
        print(f"ticket #{t['n']} started: worktree {wt.relative_to(root)}, branch {t['branch']}, brief {brief_out.relative_to(root)}"
              + (f". Added {', '.join(add)} to .git/info/exclude" if add else ""))
        return

    if act == "run":
        t = ticket(st, a.n)
        if t["status"] != "building":
            sys.exit(f"start ticket #{a.n} first (status {t['status']})")
        if t.get("coder") and pid_alive(t["coder"].get("pid")):
            sys.exit(f"ticket #{a.n} already has a running coder (pid {t['coder']['pid']})")
        d = root / ".studio" / "coders"
        d.mkdir(parents=True, exist_ok=True)
        report, log, exitf = d / f"t{t['n']}-report.md", d / f"t{t['n']}.log", d / f"t{t['n']}.exit"
        if a.tool == "brief":
            print(f"Give {t['brief']} to a fresh coder subagent that works in {t['worktree']}.\n"
                  f"Save its report to {report}. Then run `studio.py tickets status {t['n']} pr`.")
            t["coder"] = {"tool": "subagent", "report": str(report)}
            save_state(root, st)
            return
        if exitf.exists():
            exitf.unlink()
        cmd = coder_cmd(a.tool, t["worktree"], t["brief"], report, log, root)
        if a.tool == "codex" and os.environ.get("CODEX_SANDBOX"):
            me = f"python3 -I {Path(__file__).resolve()} tickets run {t['n']} --tool codex --root {root}"
            print("This shell is inside Codex's sandbox. A coder can't start its own sandbox from here "
                  "(sandbox_apply: Operation not permitted), and this script never turns the sandbox off.\n"
                  "Run this one command outside the sandbox: approve the escalation prompt for it, "
                  "or have the owner run it in a terminal:\n\n  " + me)
            sys.exit(5)
        full = f"({cmd}); echo $? > '{exitf}'"
        proc = subprocess.Popen(["/bin/bash", "-c", full], cwd=t["worktree"], start_new_session=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        t["coder"] = {"tool": a.tool, "pid": proc.pid, "report": str(report), "log": str(log), "exit_file": str(exitf),
                      "started": now}
        save_state(root, st)
        print(f"coder for #{t['n']} running in the background (pid {proc.pid}, {a.tool}). Report: {report.relative_to(root)}")
        return

    if act == "wait":
        nums = a.nums or [x["n"] for x in st["tickets"] if x.get("coder") and x["coder"].get("pid")]
        t0 = time.time()
        while True:
            st = build_state(root)
            running = [n for n in nums if pid_alive((ticket(st, n).get("coder") or {}).get("pid"))]
            if not running:
                break
            if time.time() - t0 > a.timeout:
                print(f"still running after {a.timeout}s: {', '.join('#' + str(n) for n in running)}")
                sys.exit(4)
            time.sleep(10)
        for n in nums:
            t = ticket(st, n)
            c = t.get("coder") or {}
            rep = Path(c.get("report", "")) if c.get("report") else None
            print(f"#{n} coder {coder_state(t)}. Report: {rep.relative_to(root) if rep and rep.exists() else 'none'}")
            if rep and rep.exists():
                tail = rep.read_text().strip().splitlines()[-12:]
                print("    " + "\n    ".join(tail))
        return

    if act == "status":
        t = ticket(st, a.n)
        if a.to_status not in ("open", "building", "pr", "merged", "blocked"):
            sys.exit("status is one of open, building, pr, merged, blocked")
        t["status"] = a.to_status
        if a.pr:
            t["pr"] = a.pr
        if a.note is not None:
            t["note"] = a.note or None
        for v in a.verdict or []:
            cid, _, verdict = v.partition("=")
            c = next((c for c in t["claims"] if c["id"] == cid), None)
            if c:
                c["verdict"] = verdict
            else:
                t["claims"].append({"id": cid, "verdict": verdict})
        st["history"].append({"at": now, "event": f"ticket {t['n']} {a.to_status}"})
        save_state(root, st)
        print(f"#{t['n']} {t['status']}" + (f", PR #{t['pr']}" if t.get("pr") else "")
              + (f", claims {', '.join(c['id'] + ' ' + str(c['verdict']) for c in t['claims'])}" if t["claims"] else ""))
        return

    if act == "merged":
        t = ticket(st, a.n)
        base = default_branch_of(root)
        cur = git("branch --show-current", root)
        if a.local:
            if cur != base:
                sys.exit(f"the main checkout is on {cur}. Switch it to {base} first.")
            if sh("git status --porcelain --untracked-files=no", root)[1].strip():
                sys.exit("the main checkout has uncommitted changes. Commit or stash them first.")
            code, out = sh(f"git merge --squash {t['branch']}", root)
            if code:
                sh("git merge --abort", root)
                sh("git reset --merge", root)
                sys.exit(f"squash merge of {t['branch']} failed:\n{out}")
            body = a.body_text or f"Closes ticket #{t['n']}."
            msgf = root / ".studio" / "coders" / f"t{t['n']}-squash.txt"
            msgf.parent.mkdir(parents=True, exist_ok=True)
            msgf.write_text(f"{t['title']}\n\n{body}\n")
            code, out = sh(f"git commit -q -F '{msgf}'", root)
            if code:
                sys.exit(f"commit failed:\n{out}")
            head = git("log -1 --format='%h %s'", root)
            print(f"squash-merged {t['branch']} into {base}: {head}")
        else:
            if not sh("git remote get-url origin", root)[0]:
                sh(f"git fetch origin {base}", root)
                if cur == base:
                    sh(f"git merge --ff-only origin/{base}", root)
        if t.get("worktree") and Path(t["worktree"]).exists():
            sh(f"git worktree remove --force '{t['worktree']}'", root)
        sh(f"git branch -D {t['branch']}", root)
        t.update(status="merged", merged=now, worktree=None, note=None)
        st["history"].append({"at": now, "event": f"ticket {t['n']} merged"})
        par = next((x for x in st["tickets"] if t.get("parent") and x["n"] == t["parent"]), None)
        if par and all(x["status"] == "merged" for x in st["tickets"] if x.get("parent") == par["n"]):
            par["status"] = "merged"
            print(f"#{par['n']} (parent) closed: every slice merged. Set its spec to done in its own PR")
        save_state(root, st)
        print(f"#{t['n']} merged, worktree and branch removed")
        others = [x for x in st["tickets"] if x["status"] in ("building", "pr") and x.get("worktree")]
        for x in others:
            if pid_alive((x.get("coder") or {}).get("pid")):
                x["note"] = f"rebase on {base} pending, coder still running"
                print(f"#{x['n']}: {x['note']}. Run `studio.py tickets rebase {x['n']}` when it stops.")
                continue
            x["note"] = rerun_after_rebase(root, x, cfg, base)
            print(f"#{x['n']}: {x['note']}")
        save_state(root, st)
        closed, total = build_counts(root)
        print(f"build: {closed} of {total} closed. `tracker show` counts live, so the tracker file is not edited on {base}")
        return

    if act == "rebase":
        base = default_branch_of(root)
        nums = a.nums or [x["n"] for x in st["tickets"] if x["status"] in ("building", "pr") and x.get("worktree")]
        for n in nums:
            x = ticket(st, n)
            if pid_alive((x.get("coder") or {}).get("pid")):
                print(f"#{n}: coder still running, skipped")
                continue
            x["note"] = rerun_after_rebase(root, x, cfg, base)
            print(f"#{n}: {x['note']}")
        save_state(root, st)
        return


# ---------- build: wireframe ----------

GRAY_NAMES = {"black", "white", "gray", "grey", "silver", "gainsboro", "lightgray", "lightgrey", "darkgray",
              "darkgrey", "dimgray", "dimgrey", "whitesmoke", "transparent", "currentcolor", "inherit",
              "canvas", "canvastext", "buttontext", "buttonface", "graytext", "field", "fieldtext", "linktext",
              "highlight", "highlighttext", "initial", "unset", "none"}
WIRE_STATES = ["empty", "loading", "error", "full"]


def color_is_gray(tok):
    t = tok.strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})", t)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            r, g, b = h[0] * 2, h[1] * 2, h[2] * 2
        else:
            r, g, b = h[0:2], h[2:4], h[4:6]
        return r == g == b
    m = re.fullmatch(r"rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+).*\)", t)
    if m:
        return m.group(1) == m.group(2) == m.group(3)
    m = re.fullmatch(r"hsla?\(\s*[\d.]+(deg)?[\s,]+([\d.]+)%.*\)", t)
    if m:
        return float(m.group(2)) == 0
    return t in GRAY_NAMES


def cmd_wirecheck(a):
    root = find_root(a.root)
    wf = root / (a.dir or "wireframe")
    if not wf.exists():
        sys.exit(f"no {wf.relative_to(root)}/ folder")
    pages = sorted(p for p in wf.rglob("*.html"))
    problems, matrix = [], []
    index = wf / "index.html"
    if not index.exists():
        problems.append("no wireframe/index.html listing every journey and screen")
    css_files = sorted(wf.rglob("*.css"))
    color_re = re.compile(r"(?:^|[;{\s])(?:color|background(?:-color)?|border(?:-[a-z]+)?(?:-color)?|outline(?:-color)?|fill|stroke|box-shadow|text-decoration-color|accent-color|caret-color)\s*:\s*([^;}]+)", re.I | re.M)
    tok_re = re.compile(r"#[0-9a-fA-F]{3,8}\b|(?:rgb|hsl)a?\([^)]*\)|\b[a-zA-Z]+\b")
    css_words = {"solid", "dashed", "dotted", "double", "none", "px", "em", "rem", "inset", "auto", "thin",
                 "medium", "thick", "hidden", "important", "var", "underline", "dotted", "groove", "ridge"}

    def color_problems(rel, css):
        out = []
        for m in color_re.finditer(css):
            val = m.group(1)
            for tok in tok_re.findall(val):
                tl = tok.lower()
                if tl in css_words or re.fullmatch(r"[a-z]+", tl) and tl not in COLOR_NAMES:
                    continue
                if not color_is_gray(tok):
                    out.append(f"{rel}: color {tok} is not black, white or gray")
        return out

    for c in css_files:
        problems += color_problems(c.relative_to(root), c.read_text(errors="replace"))
    for p in pages:
        rel = p.relative_to(root)
        html = p.read_text(errors="replace")
        for css in re.findall(r"<style[^>]*>(.*?)</style>", html, re.S | re.I):
            problems += color_problems(rel, css)
        for css in re.findall(r"style=\"([^\"]*)\"", html, re.I):
            problems += color_problems(rel, "{" + css)
        if re.search(r"<img\b|<video\b|<picture\b", html, re.I):
            problems.append(f"{rel}: has an image or video. A wireframe uses boxes and text only")
        for href in re.findall(r"(?:href|src)=\"([^\"]*)\"", html, re.I):
            href = href.split("#")[0].split("?")[0]
            if not href or ":" in href:
                continue
            if href.startswith("/") or not (p.parent / href).exists():
                problems.append(f"{rel}: link to {href} doesn't resolve inside wireframe/")
        if p == index:
            for other in pages:
                if other != index and other.name not in html:
                    problems.append(f"index.html doesn't link {other.name}")
            continue
        if not re.search(r"<h1\b", html, re.I):
            problems.append(f"{rel}: no <h1>")
        jm = re.search(r"data-journey=\"(J\d+)\"", html)
        if not jm:
            problems.append(f"{rel}: no data-journey=\"J<n>\" naming the journey this screen belongs to")
        states = re.findall(r"data-state=\"([a-z]+)\"", html)
        missing = [s_ for s_ in WIRE_STATES if s_ not in states]
        if missing:
            problems.append(f"{rel}: missing states {missing}. Every screen has empty, loading, error and full")
        if re.search(r"\b(lorem ipsum)\b", html, re.I):
            problems.append(f"{rel}: lorem ipsum. Use real copy from docs/product.md, or mark a placeholder as [placeholder]")
        matrix.append((rel, jm.group(1) if jm else "?", [s_ for s_ in WIRE_STATES if s_ in states]))
    print(f"wireframe: {len(pages)} pages, {len(css_files)} stylesheets")
    for rel, j, sts in matrix:
        print(f"  {j:<4} {str(rel):<44} {' '.join(sts)}")
    if a.list:
        print("\nscreen x state checklist (for design intake):")
        for rel, j, sts in matrix:
            for s_ in WIRE_STATES:
                print(f"  [ ] {j} {Path(rel).stem} {s_}")
    if problems:
        print("wireframe check failed:")
        for p_ in problems:
            print(" - " + p_)
        sys.exit(1)
    print("wireframe check passed: index links every page, every screen has a journey and all 4 states, "
          "black and white only, no images, links resolve.")


COLOR_NAMES = {"red", "green", "blue", "yellow", "orange", "purple", "pink", "brown", "cyan", "magenta", "teal",
               "navy", "maroon", "olive", "lime", "aqua", "fuchsia", "indigo", "violet", "gold", "coral", "salmon",
               "tomato", "crimson", "khaki", "lavender", "beige", "tan", "turquoise", "plum", "orchid",
               "chocolate", "firebrick", "darkred", "darkblue", "darkgreen", "lightblue", "lightgreen",
               "skyblue", "steelblue", "royalblue", "slategray", "slategrey", "rebeccapurple"} | GRAY_NAMES


# ---------- build: release ----------

def cmd_release(a):
    root = find_root(a.root)
    st = build_state(root)
    cfg = load_config(root, required=False) or {}
    v = a.version or st.get("version")
    base = default_branch_of(root)
    if a.action == "check":
        problems, ok = [], []
        t = [x for x in st.get("tickets", []) if x["status"] != "parent" or
             any(y.get("parent") == x["n"] for y in st.get("tickets", []))]
        t = [x for x in t if x["status"] != "parent"] + [x for x in t if x["status"] == "parent"]
        openx = [x for x in t if x["status"] != "merged"]
        (problems if openx else ok).append(
            f"tickets: {len(t) - len(openx)} of {len(t)} merged" + (f", open: {', '.join('#' + str(x['n']) for x in openx)}" if openx else ""))
        bad = [f"#{x['n']} {c['id']} {c.get('verdict')}" for x in t for c in x.get("claims", []) if c.get("verdict") != "VERIFIED"]
        nclaims = sum(len(x.get("claims", [])) for x in t)
        (problems if bad or not nclaims else ok).append(
            f"claims: {nclaims - len(bad)} of {nclaims} VERIFIED" + (f", not: {', '.join(bad)}" if bad else "")
            + ("" if nclaims else ". No claim verdicts recorded. Record them with `tickets status N pr --verdict C1=VERIFIED`"))
        if v and tracker_path(root, v).exists():
            _, _, meta, stages, _ = read_tracker(root, v)
            built = all(x["status"] == "merged" for x in st.get("tickets", [])) and st.get("tickets")
            left = [s_["key"] for s_ in stages if not s_["done"] and s_["key"] != "release"
                    and not (s_["key"] == "build" and built)]
            (problems if left else ok).append("tracker: " + (f"open stages {left}" if left else "every stage before release done"))
            dp = next((s_ for s_ in stages if s_["key"] == "design pass"), None)
            if meta.get("Path") == "handoff" and dp and not dp["done"]:
                problems.append("handoff path: the design pass isn't done. Release waits for it")
        else:
            problems.append(f"no tracker for {v}")
        cur = git("branch --show-current", root)
        if cur != base:
            problems.append(f"the main checkout is on {cur}, not {base}")
        for k in ("check", "lint", "test"):
            c = (cfg.get("commands") or {}).get(k)
            if not c:
                continue
            code, out = sh(c, root, timeout=900)
            (problems if code else ok).append(f"{k}: {c} {'passed' if not code else f'failed (exit {code})'} on {base}")
        prod = root / (cfg.get("docs") or "docs/") / "product.md"
        done_when = ""
        if prod.exists():
            m = re.search(r"^## Done when\s*$(.*?)(?=^## |\Z)", prod.read_text(), re.S | re.M)
            done_when = m.group(1).strip() if m else ""
        if not done_when:
            problems.append("docs/product.md has no ## Done when")
        deploy = (cfg.get("commands") or {}).get("deploy")
        (ok if deploy else problems).append(f"deploy: {deploy}" if deploy else
                                            "no deploy command in the config. The skeleton slice saves one")
        print(f"release check for {v}")
        for x in ok:
            print("  ok    " + x)
        for x in problems:
            print("  FAIL  " + x)
        if done_when:
            print("\nprove live before the release (product.md, Done when):\n  " + done_when.replace("\n", "\n  "))
        if problems:
            sys.exit(1)
        print("\nrelease check passed. Ask the owner, as one action: "
              f"\"tag {v}, deploy with `{deploy}` and publish the GitHub release?\"")
        return
    if a.action == "notes":
        code, last = sh("git describe --tags --abbrev=0", root)
        rng = f"{last.strip()}..HEAD" if code == 0 else "HEAD"
        log = git(f"log --first-parent --format=%H%x1f%s%x1f%b%x1e {rng}", root, check=False)
        items = []
        for rec in log.split("\x1e"):
            if not rec.strip():
                continue
            h, subj, body = (rec.strip().split("\x1f") + ["", ""])[:3]
            bullets = [l.strip() for l in body.splitlines() if l.strip().startswith(("- ", "* "))]
            items.append((subj.strip(), bullets[:3]))
        out = [f"## {v}", ""]
        if not items:
            out.append("No changes since " + (last.strip() if code == 0 else "the first commit") + ".")
        for subj, bl in reversed(items):
            out.append(f"- {subj}")
            out += [f"  {b}" for b in bl]
        d = root / ".studio" / "release"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{v}.md"
        f.write_text("\n".join(out) + "\n")
        print("\n".join(out))
        print(f"\nwrote {f.relative_to(root)} ({len(items)} commits since {last.strip() if code == 0 else 'the start'}). "
              f"Publish with `gh release create {v} --notes-file {f.relative_to(root)}` after the owner's yes.")
        return


# ---------- overhaul ----------

OV_DIR = ".studio/overhaul"
OV_TARGETS = ["revive", "finish", "re-center", "slim", "v2"]
OV_PATTERNS = ["pin", "cut", "slim-docs", "slim-github", "version-bump", "parallel-change",
               "branch-by-abstraction", "strangler-fig", "fix", "feature"]
OV_STATUS = {"works": 0.0, "partial": 0.5, "broken": 1.0, "missing": 1.0, "diverged": 1.0}
CODE_EXT = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".astro", ".py", ".rb", ".go",
            ".rs", ".swift", ".kt", ".java", ".cs", ".php", ".css", ".scss", ".html", ".sql", ".sh"}
IGNORE_RE = re.compile(r"@ts-ignore|@ts-nocheck|@ts-expect-error|eslint-disable|# type: ignore|# noqa|# pragma: no cover")
FOCUS_RE = re.compile(r"\b(?:it|test|describe)\.(?:only|skip|todo)\(|\bx(?:it|describe)\(|@pytest\.mark\.skip")
SECRET_RE = re.compile(r"AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9]{32,}|"
                       r"xox[bap]-[A-Za-z0-9-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")
# Each scorecard row: what the number is, the A anchor, the F anchor (lower is better for every row).
OV_ROWS = [
    ("intent", "Intent", "where the goal lives: 0 one place, 1 scattered, 2 issues only or none", 0, 2),
    ("journeys", "Journeys", "share of goal journeys not working (partial counts half)", 0, 0.5),
    ("build", "Build and run", "failed steps from a fresh clone: install 3, build 2, run 1", 0, 2),
    ("tests", "Tests", "focused, skipped or todo tests (red or no suite is F)", 0, 10),
    ("ci", "CI", "share of the last 20 CI runs that failed (no workflow, or no test step, is F)", 0, 0.5),
    ("types", "Types and lint", "ignore comments per 1,000 code lines (a failing check is F)", 0, 5),
    ("deps", "Dependencies", "majors behind + 3 x high or critical vulnerabilities", 0, 10),
    ("security", "Security", "secret patterns found in history", 0, 1),
    ("code", "Code bloat", "share of code lines in unused files", 0, 0.2),
    ("docs", "Docs bloat", "Markdown lines per code line, outside Studio's capped docs", 0.03, 0.25),
    ("github", "GitHub bloat", "breaches of bloat rules: extra labels, finding issues, issues with no "
                               "milestone, future-version issues, PRs over 1,000 lines, titles over 50", 0, 50),
    ("ui", "UI", "P0 findings from /ui audit", 0, 3),
]


def ov_dir(root):
    d = root / OV_DIR
    d.mkdir(parents=True, exist_ok=True)
    ensure_gitignore(root, [".studio/overhaul/"])
    return d


def grade(value, a_anchor, f_anchor):
    """A at or under the A anchor, F at or over the F anchor, B to D in equal steps between."""
    if value is None:
        return None
    if value <= a_anchor:
        return "A"
    if value >= f_anchor:
        return "F"
    step = (f_anchor - a_anchor) / 3
    return "BCD"[min(2, int((value - a_anchor) / step))]


def fmt_num(v):
    if v is None:
        return "-"
    if isinstance(v, float) and not v.is_integer():
        return f"{v:.2f}"
    return str(int(v))


def gh_repo(root):
    code, url = sh("git remote get-url origin", root)
    if code:
        return None
    m = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?\s*$", url.strip())
    return m.group(1) if m else None


def gh_read(cmd, root, timeout=120):
    """Read-only gh call. Returns parsed JSON or None."""
    code, out = sh(cmd, root, timeout=timeout)
    if code:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return None


def ov_fingerprint(root, with_gh):
    status = [l for l in git("status --porcelain=v1 --untracked-files=all", root, check=False).splitlines()
              if not l[3:].startswith(".studio/")]
    refs = git("for-each-ref --format='%(refname) %(objectname)' refs/heads refs/tags", root, check=False).splitlines()
    fp = {"head": git("rev-parse HEAD", root, check=False), "branch": git("branch --show-current", root, check=False),
          "status": status, "refs": refs, "stash": git("stash list", root, check=False).splitlines()}
    repo = gh_repo(root) if with_gh else None
    if repo:
        issues = gh_read(f"gh issue list -R {repo} --state all --limit 2000 --json number,state,title,labels,milestone", root)
        labels = gh_read(f"gh label list -R {repo} --limit 500 --json name", root)
        prs = gh_read(f"gh pr list -R {repo} --state all --limit 2000 --json number,state,title", root)
        fp["github"] = None if issues is None else {
            "issues": sorted(json.dumps(i, sort_keys=True) for i in issues),
            "labels": sorted(l["name"] for l in (labels or [])),
            "prs": sorted(json.dumps(p, sort_keys=True) for p in (prs or []))}
    return fp


def cmd_ov_guard(a, root):
    d = ov_dir(root)
    p = d / "guard.json"
    if a.what == "snapshot":
        fp = ov_fingerprint(root, not a.no_gh)
        p.write_text(json.dumps(fp, indent=2) + "\n")
        gh_note = ("GitHub issues, labels and PRs recorded" if fp.get("github") else
                   "GitHub not recorded (no GitHub origin, or gh could not read it)")
        print(f"read-only guard set at {fp['head'][:7]} on {fp['branch']}: {len(fp['status'])} changed files "
              f"outside .studio/, {len(fp['refs'])} refs. {gh_note}.")
        return
    if not p.exists():
        sys.exit("no guard snapshot. Run `studio.py overhaul guard snapshot` before step 1.")
    old = json.loads(p.read_text())
    new = ov_fingerprint(root, "github" in old and old["github"] is not None)
    diffs = []
    for k in ("head", "branch"):
        if old[k] != new[k]:
            diffs.append(f"{k} changed: {old[k]} -> {new[k]}")
    for k in ("status", "refs", "stash"):
        added = sorted(set(new[k]) - set(old[k]))
        gone = sorted(set(old[k]) - set(new[k]))
        if added or gone:
            diffs.append(f"{k} changed: added {added[:5]} removed {gone[:5]}")
    if old.get("github") and new.get("github"):
        for k in ("issues", "labels", "prs"):
            if old["github"][k] != new["github"][k]:
                diffs.append(f"GitHub {k} changed since the snapshot")
    if diffs:
        print("READ-ONLY GUARD FAILED. Steps 1 to 5 must change nothing outside .studio/:")
        for x in diffs:
            print(" - " + x)
        print("Undo the change (or explain it to the owner) before going on.")
        sys.exit(1)
    print(f"read-only guard passed: HEAD, branch, working tree, refs, stash"
          + (", GitHub issues, labels and PRs" if old.get("github") else "") + " unchanged.")


def fresh_clone(root, where=None):
    """Clone HEAD into .studio/overhaul/clone (or `where`), with the project's origin URL so gh reads work."""
    dest = Path(where).resolve() if where else root / OV_DIR / "clone"
    if dest.exists():
        sys.exit(f"{dest} exists. Remove it or pass another --clone-dir.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    code, out = sh(f"git clone --quiet --no-hardlinks '{root}' '{dest}'", dest.parent)
    if code:
        sys.exit(f"fresh clone failed:\n{out}")
    c, url = sh("git remote get-url origin", root)
    if not c and url.strip():
        sh(f"git remote set-url origin '{url.strip()}'", dest)
    return dest


def code_files(root):
    out = []
    for f in git("ls-files", root, check=False).splitlines():
        p = root / f
        if p.suffix in CODE_EXT and p.is_file() and not any(x in SKIP_DIRS for x in Path(f).parts):
            out.append(f)
    return out


def line_count(p):
    try:
        return len(p.read_text(errors="replace").splitlines())
    except OSError:
        return 0


def cmd_ov_baseline(a, root):
    d = ov_dir(root)
    old = d / "baseline.json"
    if old.exists():
        prev = Path(json.loads(old.read_text()).get("clone", ""))
        made = json.loads(old.read_text()).get("clone_made_by_baseline")
        # Only ever remove the clone the last baseline made, never the project.
        if made and prev.exists() and prev.resolve() != root.resolve() and (prev / ".git").exists():
            shutil.rmtree(prev, ignore_errors=True)
    clone = fresh_clone(root, a.clone_dir)
    print(f"fresh clone of HEAD in {clone}")
    me = Path(__file__).resolve()
    app = clone / a.dir if a.dir else clone
    if not app.is_dir():
        sys.exit(f"--dir {a.dir} is not a folder in the repo")
    code, out = sh(f"python3 -I '{me}' detect --root '{app}' --run --write --redetect --timeout {a.timeout}", app,
                   timeout=a.timeout * 7)
    print(out.rstrip())
    cfgp = app / ".studio" / "config.json"
    cfg = json.loads(cfgp.read_text()) if cfgp.exists() else {"adapter": None, "commands": {}, "status": {}}
    if code == 3:
        subs = sorted(str(p.parent.relative_to(clone)) for p in clone.glob("*/package.json"))
        print("\nno adapter at " + (a.dir or "the root") + ". "
              + (f"App folders found: {', '.join(subs)}. Rerun with --dir <folder> for each one the goal needs."
                 if subs else "Ask the owner for the commands, as /fix does."))
    base = {"at": dt.datetime.now().isoformat(timespec="seconds"), "head": git("rev-parse HEAD", root),
            "clone": str(clone), "clone_made_by_baseline": True, "dir": a.dir or "", "config": cfg, "detect_exit": code}
    (d / "baseline.json").write_text(json.dumps(base, indent=2) + "\n")
    st = cfg.get("status", {})
    red = [k for k, v in st.items() if str(v).startswith("failed")]
    verdict = (f"RED: {', '.join(red)} failed. Revive joins every direction, and the first plan item is a /fix."
               if red else "No adapter, so build and tests are not measured yet." if code == 3
               else "Green: every command that exists passed.")
    print(f"\nbaseline saved to {OV_DIR}/baseline.json. " + verdict)
    print(f"The clone stays at {clone} for `overhaul measure` (ignored by git, replaced by the next baseline). "
          "The project itself was not touched.")


def ov_measure_build(cfg):
    st = cfg.get("status", {})
    n = 0
    for k, w in (("install", 3), ("build", 2), ("run", 1)):
        if str(st.get(k, "")).startswith("failed"):
            n = max(n, w)
    detail = ", ".join(f"{k} {st.get(k, 'not run')}" for k in ("install", "build", "run"))
    return n, detail


def cmd_ov_measure(a, root):
    d = ov_dir(root)
    bp = d / "baseline.json"
    if not bp.exists():
        sys.exit("no baseline. Run `studio.py overhaul baseline` first.")
    base = json.loads(bp.read_text())
    clone = Path(base["clone"])
    if not clone.exists():
        sys.exit(f"the baseline clone {clone} is gone. Run `overhaul baseline` again.")
    cfg = base["config"]
    st = cfg.get("status", {})
    app = clone / base.get("dir", "") if base.get("dir") else clone
    no_adapter = base.get("detect_exit") == 3
    notes = json.loads((d / "notes.json").read_text()) if (d / "notes.json").exists() else {}
    rows, extra = {}, {}

    def row(key, value, detail, source, forced=None, measured=True):
        rows[key] = {"value": value, "detail": detail, "source": source, "forced": forced, "measured": measured}

    def not_measured(key, cmd, why):
        rows[key] = {"value": None, "detail": why, "source": cmd, "forced": None, "measured": False}

    codes = code_files(clone)
    code_lines = sum(line_count(clone / f) for f in codes) or 1
    extra["code_lines"] = code_lines

    # intent, journeys, ui come from the agent's notes (steps 2 and 3)
    if "intent_place" in notes:
        srcs = sorted({g.get("source", "").split(":")[0] for g in notes.get("goal", [])})
        row("intent", notes["intent_place"], f"{len(notes.get('goal', []))} goal lines, sources {', '.join(srcs)[:80]}",
            "notes.json goal lines with cited sources")
    else:
        not_measured("intent", "overhaul notes", "goal not rebuilt yet (step 2)")
    js = notes.get("journeys") or []
    if js:
        share = sum(OV_STATUS.get(j["status"], 1.0) for j in js) / len(js)
        core_broken = [j["id"] for j in js if j.get("core") and j["status"] in ("broken", "missing")]
        row("journeys", round(share, 2), ", ".join(f"{j['id']} {j['status']}" for j in js),
            "each confirmed journey driven as a claim (notes.json proof)", forced="F" if core_broken else None)
    else:
        not_measured("journeys", "studio.py qa per journey", "no journeys checked yet (step 3)")
    if notes.get("ui_p0") is not None:
        row("ui", notes["ui_p0"], f"{notes['ui_p0']} P0 findings", "/ui audit")
    else:
        not_measured("ui", "/ui audit", notes.get("ui_note") or "no UI audit recorded")

    # build and run
    if no_adapter:
        for k, c in (("build", "overhaul baseline --dir <app folder>"), ("tests", "overhaul baseline --dir <app folder>"),
                     ("types", "overhaul baseline --dir <app folder>")):
            not_measured(k, c, "no adapter matched at " + (base.get("dir") or "the repo root"))
    else:
        n, detail = ov_measure_build(cfg)
        row("build", n, detail, "fresh clone: install, build, run (overhaul baseline"
            + (f" --dir {base['dir']})" if base.get("dir") else ")"))

    # tests
    tcmd = (cfg.get("commands") or {}).get("test")
    focus = []
    for f in codes:
        if re.search(r"(test|spec)", f, re.I):
            for i, l in enumerate((clone / f).read_text(errors="replace").splitlines(), 1):
                if FOCUS_RE.search(l):
                    focus.append(f"{f}:{i}")
    tstat = st.get("test", "not found")
    forced = "F" if (not tcmd or str(tstat).startswith("failed")) else None
    if not no_adapter:
        row("tests", len(focus), f"suite {tstat}, {cfg.get('min_tests') or 0} tests, {len(focus)} focused or skipped"
            + (f" ({', '.join(focus[:3])})" if focus else ""), tcmd or "no test command", forced=forced)

    # CI
    wf = sorted((clone / ".github" / "workflows").glob("*.y*ml")) if (clone / ".github" / "workflows").exists() else []
    if not wf:
        row("ci", 1.0, "no workflow in .github/workflows", ".github/workflows", forced="F")
    else:
        text = "\n".join(w.read_text(errors="replace") for w in wf)
        has_test = bool(re.search(r"\btest\b", text))
        repo = gh_repo(root)
        runs = gh_read(f"gh run list -R {repo} --limit 20 --json conclusion", root) if repo else None
        if runs:
            done = [r for r in runs if r.get("conclusion")]
            fail = sum(1 for r in done if r["conclusion"] not in ("success", "skipped", "neutral"))
            share = round(fail / len(done), 2) if done else 0
            row("ci", share, f"{len(wf)} workflows, {fail} of {len(done)} recent runs failed"
                + ("" if has_test else ", no test step"), f"gh run list -R {repo} --limit 20",
                forced=None if has_test else "F")
        else:
            row("ci", 0 if has_test else 1.0, f"{len(wf)} workflows" + ("" if has_test else ", no test step")
                + ". Run history not read (no GitHub origin or gh)", ".github/workflows (partial)",
                forced=None if has_test else "F")

    # types and lint
    ign = sum(1 for f in codes for l in (clone / f).read_text(errors="replace").splitlines() if IGNORE_RE.search(l))
    per_k = round(ign * 1000 / code_lines, 2)
    cst, lst = st.get("check", "not found"), st.get("lint", "not found")
    failing = str(cst).startswith("failed") or str(lst).startswith("failed")
    if no_adapter:
        pass
    elif cst == "not found" and lst == "not found":
        row("types", per_k, f"no typecheck or lint command, {ign} ignore comments. No check at all is D at best",
            "grep for ignore comments (partial)", forced="D")
    else:
        row("types", per_k, f"check {cst}, lint {lst}, {ign} ignore comments", "check and lint commands, grep",
            forced="F" if failing else None)

    # dependencies (npm only)
    if cfg.get("package_manager") == "npm" and (app / "package.json").exists():
        code, out = sh("npm outdated --json", app, timeout=300)
        try:
            outd = json.loads(out or "{}")
        except json.JSONDecodeError:
            outd = None
        code2, out2 = sh("npm audit --json", app, timeout=300)
        try:
            aud = json.loads(out2 or "{}")
            vul = aud.get("metadata", {}).get("vulnerabilities", {})
            hc = int(vul.get("high", 0)) + int(vul.get("critical", 0))
        except (json.JSONDecodeError, ValueError, AttributeError):
            hc = None
        if outd is None:
            not_measured("deps", "npm outdated --json", "npm outdated gave no JSON")
        else:
            def major(v):
                m = re.match(r"\D*(\d+)", str(v or ""))
                return int(m.group(1)) if m else None
            behind = sorted(k for k, v in outd.items() if isinstance(v, dict) and major(v.get("current") or v.get("wanted")) is not None
                            and major(v.get("latest")) is not None and major(v.get("latest")) > major(v.get("current") or v.get("wanted")))
            val = len(behind) + 3 * (hc or 0)
            row("deps", val, f"{len(behind)} majors behind" + (f" ({', '.join(behind[:4])})" if behind else "") + ", "
                + (f"{hc} high or critical vulnerabilities" if hc is not None else "audit not read"),
                "npm outdated --json, npm audit --json" + ("" if hc is not None else " (audit partial)"))
    else:
        not_measured("deps", f"{cfg.get('package_manager') or '<pm>'} outdated and audit",
                     "only npm is measured so far")

    # security
    gl = shutil.which("gitleaks")
    if gl:
        rep = Path(tempfile.mkdtemp()) / "gl.json"
        sh(f"gitleaks detect --no-banner --source '{clone}' --report-format json --report-path '{rep}'", clone, timeout=600)
        try:
            found = json.loads(rep.read_text()) if rep.exists() else []
        except json.JSONDecodeError:
            found = []
        row("security", len(found), f"{len(found)} findings", "gitleaks detect on full history")
    else:
        code, out = sh("git log -p --all --no-color", clone, timeout=600)
        hits = sorted({m.group(0)[:12] + "..." for m in SECRET_RE.finditer(out)})
        row("security", len(hits), f"{len(hits)} key patterns in history" + (f" ({', '.join(hits[:3])})" if hits else ""),
            "grep of git log -p for key patterns (partial: gitleaks not installed)")

    # code bloat: knip unused files, plus hotspots and big files for the report
    if (app / "package.json").exists():
        app_codes = [f for f in code_files(app)]
        app_lines = sum(line_count(app / f) for f in app_codes) or 1
        code, out = sh("npx --yes knip --reporter json --no-exit-code", app, timeout=600)
        m = re.search(r"\{.*\}\s*$", out, re.S)
        try:
            kn = json.loads(m.group(0)) if m else None
        except json.JSONDecodeError:
            kn = None
        if kn is None:
            not_measured("code", "npx --yes knip --reporter json", "knip did not run: " + out.strip()[-160:])
        else:
            # knip 5 lists unused files at the top level, knip 6 inside each issue
            files = sorted(set((kn.get("files") or []) + [f.get("name") for i in kn.get("issues", [])
                                                           for f in (i.get("files") or []) if isinstance(f, dict)]))
            dead_lines = sum(line_count(app / f) for f in files)
            udeps = sorted({x.get("name") for i in kn.get("issues", []) for x in (i.get("dependencies") or [])
                            + (i.get("devDependencies") or []) if x.get("name")})
            uexp = sum(len(i.get("exports") or []) for i in kn.get("issues", []))
            row("code", round(dead_lines / app_lines, 2),
                f"{len(files)} unused files ({dead_lines} lines of {app_lines}" + (f" in {base['dir']}" if base.get("dir") else "")
                + f"), {uexp} unused exports, "
                f"{len(udeps)} unused deps" + (f" ({', '.join(udeps[:3])})" if udeps else ""), "npx --yes knip")
            extra["unused_files"], extra["unused_deps"] = files, udeps
    else:
        not_measured("code", "npx --yes knip --reporter json", "no package.json in the app folder")
    churn = {}
    for l in git("log -n 500 --name-only --format=", clone, check=False).splitlines():
        if l.strip():
            churn[l.strip()] = churn.get(l.strip(), 0) + 1
    hot = sorted(((churn.get(f, 0) * line_count(clone / f), f, churn.get(f, 0), line_count(clone / f)) for f in codes),
                 reverse=True)[:5]
    extra["hotspots"] = [{"file": f, "commits": c, "lines": n} for s, f, c, n in hot if s]
    extra["big_files"] = sorted(f for f in codes if line_count(clone / f) > 500)

    # docs bloat
    mds = [f for f in git("ls-files '*.md'", clone, check=False).splitlines()
           if not any(x in SKIP_DIRS for x in Path(f).parts)]
    doc_lines = sum(line_count(clone / f) for f in mds)
    docs_rel = (cfg.get("docs") or "docs/").rstrip("/")
    # Studio's own docs (product, specs, ADRs, tracker...) have caps that docscheck enforces, so they
    # don't count toward the ratio. Everything else does.
    managed = [f for f in mds if f.startswith(docs_rel + "/")
               and any(re.fullmatch(r[0], f[len(docs_rel) + 1:]) for r in DOC_RULES)]
    free_lines = doc_lines - sum(line_count(clone / f) for f in managed)
    me = Path(__file__).resolve()
    code, out = sh(f"python3 -I '{me}' docscheck --root '{clone}'", clone)
    probs = [l[3:] for l in out.splitlines() if l.startswith(" - ")]
    row("docs", round(free_lines / code_lines, 2), f"{free_lines} Markdown lines outside Studio's capped docs "
        f"({doc_lines} in {len(mds)} files in all), {code_lines} code lines, {len(probs)} docscheck problems",
        "git ls-files *.md, studio.py docscheck")
    extra["doc_problems"] = probs
    extra["doc_files"] = sorted(((line_count(clone / f), f) for f in mds), reverse=True)[:8]

    # GitHub bloat (read-only)
    repo = gh_repo(root)
    issues = gh_read(f"gh issue list -R {repo} --state all --limit 2000 --json number,state,title,labels,milestone", root) if repo else None
    if issues is None:
        not_measured("github", "gh issue list / gh pr list (read-only)", "no GitHub origin, or gh could not read it")
    else:
        prs = gh_read(f"gh pr list -R {repo} --state all --limit 2000 --json number,title,additions,deletions", root) or []
        used = sorted({l["name"] for i in issues for l in i["labels"]})
        extra_labels = [l for l in used if l not in LABELS]
        findings = [i["number"] for i in issues if re.match(r"^\s*finding\b", i["title"], re.I)
                    or any(l["name"].lower() == "finding" for l in i["labels"])]
        no_ms = [i["number"] for i in issues if i["state"] == "OPEN" and not i.get("milestone")]
        open_ms = sorted({i["milestone"]["title"] for i in issues if i["state"] == "OPEN" and i.get("milestone")},
                         key=lambda v: [int(x) for x in re.findall(r"\d+", v)] or [0])
        future = [i["number"] for i in issues if i["state"] == "OPEN" and i.get("milestone")
                  and open_ms and i["milestone"]["title"] != open_ms[0]]
        big = [p["number"] for p in prs if p.get("additions", 0) + p.get("deletions", 0) > 1000]
        long_t = [p["number"] for p in prs if len(p["title"]) > TITLE_MAX]
        n = len(extra_labels) + len(findings) + len(no_ms) + len(future) + len(big) + len(long_t)
        row("github", n, f"{len(extra_labels)} extra labels, {len(findings)} finding issues, {len(no_ms)} open with no "
            f"milestone, {len(future)} future-version issues, {len(big)} PRs over 1,000 lines, {len(long_t)} long titles",
            f"gh issue list, gh pr list -R {repo} (read-only)")
        extra["github"] = {"extra_labels": extra_labels, "finding_issues": findings, "no_milestone": no_ms,
                           "future": future, "big_prs": big, "long_titles": long_t, "issues": len(issues), "prs": len(prs)}

    for key, label, what, a_, f_ in OV_ROWS:
        r = rows.get(key)
        if r:
            r["grade"] = r["forced"] or grade(r["value"], a_, f_) if r["measured"] else None
            if r["measured"] and r["forced"] and r["forced"] != "F":
                g = grade(r["value"], a_, f_)
                r["grade"] = max(g, r["forced"])  # a forced floor only makes it worse
    out = {"at": dt.datetime.now().isoformat(timespec="seconds"), "head": base["head"], "rows": rows, "extra": extra}
    (d / "measures.json").write_text(json.dumps(out, indent=2) + "\n")
    print_scorecard(out)
    print(f"\nsaved {OV_DIR}/measures.json. The project itself was not touched.")


def print_scorecard(m, prev=None):
    print(f"{'Area':<15} {'Grade':<6} {'Number':<8} {'A':<6} {'F':<6} {'Was':<10} Detail")
    for key, label, what, a_, f_ in OV_ROWS:
        r = m["rows"].get(key)
        if not r:
            continue
        g = r.get("grade") or "-"
        num = fmt_num(r["value"]) if r["measured"] else "not measured"
        was = ""
        if prev and prev["rows"].get(key) and prev["rows"][key].get("measured"):
            p = prev["rows"][key]
            was = f"{p.get('grade')} {fmt_num(p['value'])}"
        print(f"{label:<15} {g:<6} {num:<8} {fmt_num(a_):<6} {fmt_num(f_):<6} {was:<10} {r['detail']}")
        if not r["measured"]:
            print(f"{'':<15} {'':<6} run: {r['source']}")


def notes_problems(root, notes, final):
    out = []
    goal = notes.get("goal") or []
    if not goal:
        out.append("goal: no goal lines. Rebuild the goal from README, docs, specs, milestones, issues and commits")
    for i, g in enumerate(goal, 1):
        src = (g.get("source") or "").strip()
        if not src:
            out.append(f"goal line {i} has no source")
            continue
        path = src.split(":")[0].split("#")[0].strip()
        ok = (re.match(r"^(issue|pr|milestone|commit|release|tag)\b", src, re.I)
              or (root / path).exists() or git(f"cat-file -e HEAD:{path}", root, check=False) == "")
        if not ok:
            out.append(f"goal line {i}: source '{src}' is not a file in the repo or an issue, PR, milestone, commit or release")
    if final and not notes.get("goal_confirmed"):
        out.append("goal_confirmed is not true. Show the goal and its sources to the owner first (step 2)")
    if final and notes.get("intent_place") not in (0, 1, 2):
        out.append("intent_place must be 0 (one place), 1 (scattered) or 2 (issues only or none)")
    for j in notes.get("journeys") or []:
        if j.get("status") not in OV_STATUS:
            out.append(f"journey {j.get('id')}: status must be one of {list(OV_STATUS)}")
        if j.get("status") != "missing" and not j.get("proof"):
            out.append(f"journey {j.get('id')}: no proof (the claim's command or evidence path)")
    if final:
        if not notes.get("journeys"):
            out.append("no journeys. Drive each confirmed journey as a claim (step 3)")
        dirs = notes.get("directions") or []
        if not 2 <= len(dirs) <= 3:
            out.append(f"{len(dirs)} directions. Give 2 or 3, ranked")
        names = [x.get("name") for x in dirs]
        for x in dirs:
            bad = [t for t in x.get("targets", []) if t not in OV_TARGETS]
            if bad or not x.get("targets"):
                out.append(f"direction {x.get('name')}: targets must come from {OV_TARGETS}")
            for k in ("keeps", "cuts", "size", "reason"):
                if not x.get(k) and x.get(k) != 0:
                    out.append(f"direction {x.get('name')}: no {k}")
        if notes.get("recommended") not in names:
            out.append("recommended must name one of the directions")
        red = notes.get("_baseline_red")
        if red:
            for x in dirs:
                if "revive" not in x.get("targets", []):
                    out.append(f"direction {x.get('name')}: the baseline is red, so it must include revive")
    return out


def cmd_ov_notes(a, root):
    d = ov_dir(root)
    p = d / "notes.json"
    if not p.exists():
        sys.exit(f"no {OV_DIR}/notes.json. Write it from references/report.md, then check it.")
    notes = json.loads(p.read_text())
    bp = d / "baseline.json"
    if bp.exists():
        st = json.loads(bp.read_text())["config"].get("status", {})
        notes["_baseline_red"] = [k for k, v in st.items() if str(v).startswith("failed")]
    probs = notes_problems(root, notes, a.final)
    if probs:
        print("notes check failed:")
        for x in probs:
            print(" - " + x)
        sys.exit(1)
    print(f"notes check passed: {len(notes.get('goal', []))} goal lines with sources, "
          f"{len(notes.get('journeys', []))} journeys, {len(notes.get('directions', []))} directions.")


def cmd_ov_report(a, root):
    d = ov_dir(root)
    mp, np_ = d / "measures.json", d / "notes.json"
    if not mp.exists():
        sys.exit("no measures. Run `studio.py overhaul measure` first.")
    m = json.loads(mp.read_text())
    notes = json.loads(np_.read_text()) if np_.exists() else {}
    bp = d / "baseline.json"
    if bp.exists():
        st = json.loads(bp.read_text())["config"].get("status", {})
        notes["_baseline_red"] = [k for k, v in st.items() if str(v).startswith("failed")]
    probs = notes_problems(root, notes, final=not a.rescore)
    if probs:
        print("report blocked, notes incomplete:")
        for x in probs:
            print(" - " + x)
        sys.exit(1)
    reports = sorted(d.glob("report-*.json"))
    prev = json.loads(reports[-1].read_text()) if reports else None
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    name = root.name
    L = [f"{name}, state of the project" + ("  (rescore)" if a.rescore else "") + f"   {m['at'][:10]}   HEAD {m['head'][:7]}", ""]
    L.append("Goal (rebuilt" + (", confirmed by the owner)" if notes.get("goal_confirmed") else ")"))
    for g in notes.get("goal", []):
        L.append(f"  {g['line']}   [{g['source']}]")
    L += ["", "What it can do now"]
    for j in notes.get("journeys", []):
        L.append(f"  {j['id']} {j['name']:<32} {j['status']}" + (f"   ({j.get('note')})" if j.get("note") else ""))
    dr = notes.get("drift") or {}
    if dr:
        L += ["", "Drift"]
        for x in dr.get("built_not_in_goal", []):
            L.append(f"  Built, not in the goal: {x}")
        for x in dr.get("in_goal_not_built", []):
            L.append(f"  In the goal, not built: {x}")
    L += ["", "Scorecard (number first, A and F are the anchors, B to D are equal steps between)"]
    L.append(f"  {'Area':<15} {'Grade':<6} {'Number':<13} {'A':<5} {'F':<5}" + (" Was" if prev else ""))
    for key, label, what, a_, f_ in OV_ROWS:
        r = m["rows"].get(key)
        if not r:
            continue
        num = fmt_num(r["value"]) if r["measured"] else "not measured"
        was = ""
        if prev and prev["rows"].get(key) and prev["rows"][key].get("measured"):
            p = prev["rows"][key]
            was = f" {p.get('grade')} {fmt_num(p['value'])}"
        L.append(f"  {label:<15} {r.get('grade') or '-':<6} {num:<13} {fmt_num(a_):<5} {fmt_num(f_):<5}{was}")
        L.append(f"  {'':<15} {r['detail']}. Source: {r['source']}")
    ex = m.get("extra", {})
    if ex.get("hotspots") or ex.get("doc_files"):
        L += ["", "Bloat detail"]
        for h in ex.get("hotspots", [])[:5]:
            L.append(f"  hotspot   {h['file']}  {h['commits']} commits x {h['lines']} lines")
        for n_, f in ex.get("doc_files", [])[:5]:
            L.append(f"  doc       {f}  {n_} lines")
        for f in ex.get("unused_files", [])[:5]:
            L.append(f"  unused    {f}")
    if not a.rescore:
        L += ["", "Suggested directions"]
        L.append(f"  {'Direction':<24} {'Targets':<16} {'Keeps':<18} {'Cuts / Later':<22} Size")
        for x in notes["directions"]:
            L.append(f"  {x['name'][:24]:<24} {', '.join(x['targets'])[:16]:<16} {str(x['keeps'])[:18]:<18} "
                     f"{str(x['cuts'])[:22]:<22} ~{x['size']}")
        rec = next(x for x in notes["directions"] if x["name"] == notes["recommended"])
        L.append(f"  Recommended: {rec['name']}. {rec['reason']}")
    if prev:
        moved = []
        for key, label, *_ in OV_ROWS:
            p, r = prev["rows"].get(key), m["rows"].get(key)
            if p and r and p.get("measured") and r.get("measured") and (p["value"] != r["value"] or p.get("grade") != r.get("grade")):
                moved.append(f"  {label:<15} {p.get('grade')} {fmt_num(p['value'])} -> {r.get('grade')} {fmt_num(r['value'])}")
        L += ["", f"Change since {prev['at'][:16]}"] + (moved or ["  no row moved"])
    text = "\n".join(L) + "\n"
    (d / f"report-{stamp}.md").write_text(text)
    (d / f"report-{stamp}.json").write_text(json.dumps({"at": m["at"], "head": m["head"], "rows": m["rows"],
                                                        "rescore": a.rescore}, indent=2) + "\n")
    print(text)
    print(f"saved {OV_DIR}/report-{stamp}.md (gitignored). Its decisions go in docs/product.md and the tracker.")


def blockers_closure(st, n, seen=None):
    seen = seen if seen is not None else set()
    t = next((x for x in st["tickets"] if x["n"] == n), None)
    for b in (t or {}).get("blocked_by", []):
        if b not in seen:
            seen.add(b)
            blockers_closure(st, b, seen)
    return seen


def cmd_ov_plancheck(a, root):
    st = build_state(root)
    work = [x for x in st["tickets"] if x["status"] != "parent"]
    probs = []
    for x in work:
        if x.get("pattern") not in OV_PATTERNS:
            probs.append(f"#{x['n']} {x['title']}: no pattern. Use --pattern with one of {OV_PATTERNS}")
    pins = [x for x in work if x.get("pattern") == "pin"]
    cuts = [x for x in work if x.get("pattern") == "cut"]
    for x in work:
        pat = x.get("pattern")
        before = blockers_closure(st, x["n"])
        if pat not in ("pin", "cut", "slim-docs", "slim-github", "fix"):
            late = [c["n"] for c in cuts if c["n"] not in before]
            if late:
                probs.append(f"#{x['n']} ({pat}) must come after every cut. Add --blocked-by {' '.join(map(str, late))}")
        if pat in ("pin", "slim-docs", "slim-github"):
            continue
        if pat == "cut":
            # a cut deletes its own files, so it is the kept journeys that need pinning first
            if pins and not any(p["n"] in before for p in pins):
                probs.append(f"#{x['n']} (cut) must be blocked by the pin tickets for the journeys it keeps: "
                             f"--blocked-by {' '.join(str(p['n']) for p in pins)}")
            elif not pins:
                probs.append(f"#{x['n']} (cut) has no pin ticket before it. Pin the kept journeys first")
            continue
        code = [f for f in x.get("files", []) if Path(f).suffix in CODE_EXT and not re.search(r"(test|spec)", f, re.I)]
        for f in code:
            cover = [p for p in pins if f in (p.get("covers") or [])]
            if not cover:
                probs.append(f"#{x['n']}: {f} has no characterization ticket. Add a pin ticket with --covers {f}")
            elif not any(p["n"] in before for p in cover):
                probs.append(f"#{x['n']}: must be blocked by its pin ticket #{cover[0]['n']} for {f}")
    for p in pins:
        if p.get("coder_role") == "same":
            probs.append(f"#{p['n']}: a pin ticket needs its own coder, not the one that changes the area")
    if probs:
        print("overhaul plan check failed:")
        for x in probs:
            print(" - " + x)
        sys.exit(1)
    print(f"overhaul plan check passed: {len(work)} tickets, every one has a pattern, {len(cuts)} cut tickets come first, "
          f"{len(pins)} pin tickets cover every code file the plan changes.")


def cmd_ov_cleanup(a, root):
    d = ov_dir(root)
    p = Path(a.file) if a.file else d / "cleanup.md"
    if not p.exists():
        sys.exit(f"no cleanup list at {p}. Write one action per line, see references/changes.md.")
    repo = gh_repo(root) or "<owner>/<repo>"
    acts, probs = [], []
    for i, line in enumerate(p.read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        m = re.match(r"^(close|relabel|delete-label)\s+(\S+)(?:\s+(\S+))?\s*\|\s*(.*)$", line.strip())
        if not m:
            probs.append(f"line {i}: '{line}' is not 'close #N | reason', 'relabel #N <label> | reason' or 'delete-label <name> | reason'")
            continue
        act, target, label, reason = m.groups()
        if len(reason.split()) < 3:
            probs.append(f"line {i}: the reason needs at least 3 words, since it becomes the closing comment")
        if act == "close":
            acts.append(f"gh issue close {target.lstrip('#')} -R {repo} --comment {json.dumps(reason)}")
        elif act == "relabel":
            if label not in LABELS:
                probs.append(f"line {i}: relabel to one of {sorted(LABELS)}, not {label}")
            acts.append(f"gh issue edit {target.lstrip('#')} -R {repo} --add-label {label}")
        else:
            if target in LABELS:
                probs.append(f"line {i}: {target} is one of the 3 labels Studio keeps")
            acts.append(f"gh label delete {target} -R {repo} --yes")
    if probs:
        print("cleanup list check failed:")
        for x in probs:
            print(" - " + x)
        sys.exit(1)
    print(f"cleanup list passed: {len(acts)} actions. Ask the owner once for the whole batch, then run:\n")
    print("\n".join("  " + x for x in acts))
    if a.run:
        if not a.yes:
            sys.exit("\n--run needs --yes, passed only after the owner's yes in chat for this batch")
        for c in acts:
            code, out = sh(c, root, timeout=60)
            print(("ok   " if code == 0 else f"FAIL {code} ") + c + ("" if code == 0 else "\n     " + out.strip()[:200]))


def cmd_ov_slimcheck(a, root):
    cfg = load_config(root, required=False) or {}
    base = a.base or cfg.get("branch") or "main"
    body = Path(a.body).read_text()
    deleted = 0
    for line in git(f"diff --numstat {base}...HEAD", root, check=False).splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[2].endswith(".md") and parts[1].isdigit():
            deleted += int(parts[1])
    rows = re.findall(r"^\|(?!\s*-)(?!\s*Fact\s*\|)\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$", body, re.M)
    probs = []
    if deleted and not re.search(r"^\|\s*Fact\s*\|\s*From\s*\|\s*To\s*\|", body, re.M):
        probs.append(f"the branch deletes {deleted} Markdown lines, so ## What changed needs a '| Fact | From | To |' table")
    for fact, frm, to in rows:
        dest = to.split(":")[0].split("#")[0].strip().strip("`")
        if to.lower().startswith(("removed", "dropped")):
            if len(to.split()) < 4:
                probs.append(f"'{fact}': a removed fact needs the reason, such as 'removed: duplicate of README.md'")
        elif not (root / dest).exists():
            probs.append(f"'{fact}': moved to {dest}, which is not in the tree")
    if deleted and not rows:
        probs.append("the Fact table has no rows")
    if probs:
        print("slim check failed:")
        for x in probs:
            print(" - " + x)
        sys.exit(1)
    print(f"slim check passed: {deleted} Markdown lines deleted, {len(rows)} facts accounted for.")


def cmd_overhaul(a):
    root = find_root(a.root)
    {"guard": cmd_ov_guard, "baseline": cmd_ov_baseline, "measure": cmd_ov_measure, "notes": cmd_ov_notes,
     "report": cmd_ov_report, "plancheck": cmd_ov_plancheck, "cleanup": cmd_ov_cleanup,
     "slimcheck": cmd_ov_slimcheck}[a.action](a, root)


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="sub", required=True)

    def add(name, fn, help):
        p = sub.add_parser(name, help=help)
        p.add_argument("--root")
        p.set_defaults(fn=fn)
        return p

    def repro_args(p, cmd_required=True):
        p.add_argument("--cmd", required=cmd_required, help="the repro command")
        p.add_argument("--overlay", nargs="*", default=[], help="files to copy from the working tree into older commits, such as the repro test")
        p.add_argument("--serve", action="store_true", help="start the config's run command on a free port first and export STUDIO_URL")
        p.add_argument("--ready-path", default="/", help="path that must answer before the repro runs (with --serve)")
        p.add_argument("--timeout", type=int, default=300)

    p = add("detect", cmd_detect, "detect the project and write .studio/config.json")
    p.add_argument("--run", action="store_true", help="run each command once and record passed or failed")
    p.add_argument("--write", action="store_true", help="write the config (only after the owner's yes)")
    p.add_argument("--redetect", action="store_true")
    p.add_argument("--manual", help="JSON object of commands from the owner")
    p.add_argument("--timeout", type=int, default=600)

    p = add("state", cmd_state, "read or update .studio/state.json")
    p.add_argument("action", choices=["init", "set", "hypo", "claim", "fail", "show"])
    p.add_argument("key", nargs="?")
    p.add_argument("value", nargs="?")
    p.add_argument("--flow", default="fix", choices=["fix", "feature", "build"])
    p.add_argument("--slug", help="fix and feature: the branch slug. build: the version, such as v0.1.0")
    p.add_argument("--issue", type=int)
    p.add_argument("--base")
    p.add_argument("--force", action="store_true")
    p.add_argument("--text", help="hypothesis text, or evidence for a result")
    p.add_argument("--rank", type=int)
    p.add_argument("--n", help="hypothesis number, for a result")
    p.add_argument("--result", choices=["confirmed", "ruled out", "inconclusive"])
    p.add_argument("--parent", type=int, help="feature: the parent issue when this run builds one slice")
    p.add_argument("--spec", help="feature: the spec file for a large feature or slice")
    p.add_argument("--proof", help="claim: the proof command or check")
    p.add_argument("--needs", choices=["live", "test", "static", "read", "said"], help="claim: proof grade")
    p.add_argument("--verdict", dest="result_claim", choices=["VERIFIED", "NOT VERIFIED", "INCONCLUSIVE"],
                   help="claim: the verdict, with --n C1")

    p = add("repro", cmd_repro, "run the repro")
    repro_args(p)
    p.add_argument("--runs", type=int, default=1, help="loop count for an intermittent bug")
    p.add_argument("--at", help="run at this commit in a temporary worktree, with --overlay files copied in")
    p.add_argument("--expect", choices=["fail", "pass"])

    p = add("bisect", cmd_bisect, "find the commit that broke it")
    repro_args(p)
    p.add_argument("--good", required=True, help="a commit where the repro passes")
    p.add_argument("--bad", default="HEAD")
    p.add_argument("--setup", default="", help="command to run at each step before the repro, such as an install")
    p.add_argument("--skip-pattern", default="", help="regex in the repro output that means 'cannot test here' (exit 125)")
    p.add_argument("--save", action="store_true", help="save the result to state.json as escaped_from")

    p = add("qa", cmd_qa, "repro at base must fail, at head must pass")
    repro_args(p)
    p.add_argument("--base")
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("--suite", action="store_true", help="also run the full test suite at both sides")
    p.add_argument("--setup", default="", help="command to run in each worktree first, such as an install")
    p.add_argument("--claim", help="claim text for the QA table")
    p.add_argument("--id", help="claim id, such as C2 (default C1). Evidence goes to <slug>/<head>/<id>/")
    p.add_argument("--screen", action="store_true", help="a screen claim: run the repro once per width in the config's widths, with STUDIO_WIDTH set")

    p = add("review", cmd_review, "run the spec and standards reviewers")
    p.add_argument("--tool", choices=["claude", "codex", "brief"], required=False)
    p.add_argument("--base")
    p.add_argument("--body", help="the PR body file with the claims")
    p.add_argument("--spec", help="the spec file, for large work whose claims live there")
    p.add_argument("--round", type=int, default=1)
    p.add_argument("--parse", action="store_true", help="only parse saved replies for this round")
    p.add_argument("--timeout", type=int, default=900)

    p = add("widths", cmd_widths, "show or save the widths screen claims are proved at")
    p.add_argument("widths", nargs="?", help="comma list from the owner, such as 390,768,1280")

    p = add("prcheck", cmd_prcheck, "check the PR body, title and the diff")
    p.add_argument("--body", required=True)
    p.add_argument("--title", help="the PR title, which becomes the squash subject")
    p.add_argument("--flow", choices=["fix", "feature"])
    p.add_argument("--issue", type=int)
    p.add_argument("--size", choices=["small", "medium", "large"])
    p.add_argument("--base")

    p = add("docscheck", cmd_docscheck, "check docs/ types, caps, specs, READMEs and frozen specs")
    p.add_argument("--base", help="also fail when a spec that was done at this commit changed")
    p.add_argument("--ready", help="spec file name that must have no open questions (building starts)")

    p = add("ghcheck", cmd_ghcheck, "check an issue or PR, offline from a body file or through gh")
    p.add_argument("--kind", choices=["pr", "slice", "parent", "bug", "issue"], default="pr")
    p.add_argument("--body", help="body file, for an offline check")
    p.add_argument("--title")
    p.add_argument("--labels", help="comma list, for an offline issue check")
    p.add_argument("--pr", type=int, help="check this PR through gh")
    p.add_argument("--issue-number", type=int, help="check this issue through gh")
    p.add_argument("--issue", type=int, help="the issue a PR must close with Fixes #N")
    p.add_argument("--flow", choices=["fix", "feature"])
    p.add_argument("--size", choices=["small", "medium", "large"])

    p = add("brief", cmd_brief, "fill a role brief for a subagent")
    p.add_argument("role", choices=["coder", "helper"])
    p.add_argument("--issue-body")
    p.add_argument("--spec")
    p.add_argument("--design")
    p.add_argument("--adr", nargs="*")
    p.add_argument("--files", nargs="*")
    p.add_argument("--question")
    p.add_argument("--slug")
    p.add_argument("--out")

    p = add("compound", cmd_compound, "log a landed mistake")
    p.add_argument("--pr", type=int)
    p.add_argument("--cls", "--class", dest="cls", required=True, help="cause class, such as 'unguarded empty input'")
    p.add_argument("--what", required=True)
    p.add_argument("--enforcer")

    p = add("tracker", cmd_tracker, "the version tracker, docs/versions/<version>.md")
    p.add_argument("action", choices=["init", "show", "tick", "note", "path", "later"])
    p.add_argument("stage", nargs="?", help="tick/note: the stage. path: session or handoff. later: the idea")
    p.add_argument("--version", help="such as v0.1.0 (default: the /build run's version)")
    p.add_argument("--note")
    p.add_argument("--product", help="init: the product name")
    p.add_argument("--mvp", action="store_true", help="init: this version is the MVP")
    p.add_argument("--pr", type=int, help="later: the PR that removed it")
    p.add_argument("--force", action="store_true")

    p = add("tickets", cmd_tickets, "the /build ticket table: plan, parallel picks, coders, merges")
    p.add_argument("action", choices=["add", "show", "plan", "ready", "start", "run", "wait", "status", "merged",
                                      "rebase", "renumber"])
    p.add_argument("nums", nargs="*", type=int, help="ticket numbers, for start, run, wait, status, merged, rebase")
    p.add_argument("--n", type=int, help="add: the GitHub issue number (default: a draft number)")
    p.add_argument("--title")
    p.add_argument("--kind", default="feature")
    p.add_argument("--parent", type=int)
    p.add_argument("--blocked-by", type=int, nargs="*")
    p.add_argument("--files", nargs="*", help="add: the files this ticket plans to touch")
    p.add_argument("--body", help="add: the issue body file in .studio/issues/")
    p.add_argument("--issue-kind", choices=["slice", "parent", "bug", "issue"], help="add: the body shape ghcheck checks (default: slice with --parent, bug for a bug, else issue)")
    p.add_argument("--spec", help="add: the spec file")
    p.add_argument("--pattern", help="add (/overhaul): the change pattern, such as pin, cut, slim-docs, parallel-change")
    p.add_argument("--covers", nargs="*", help="add (/overhaul pin tickets): the code files its characterization tests pin")
    p.add_argument("--tool", choices=["claude", "codex", "brief"], default="brief", help="run: who runs the coder")
    p.add_argument("--notes", help="start: a file of run notes from the owner, added to the brief")
    p.add_argument("--status", dest="to_status", help="status: open, building, pr, merged, blocked")
    p.add_argument("--pr", type=int)
    p.add_argument("--note")
    p.add_argument("--verdict", nargs="*", help="status: claim verdicts, such as C1=VERIFIED")
    p.add_argument("--local", action="store_true", help="merged: squash-merge the branch locally (no GitHub)")
    p.add_argument("--body-text", help="merged --local: the squash commit body")
    p.add_argument("--to", type=int, help="renumber: the new issue number")
    p.add_argument("--timeout", type=int, default=3600, help="wait: seconds")
    p.add_argument("--force", action="store_true")

    p = add("wirecheck", cmd_wirecheck, "check wireframe/: pages, journeys, 4 states, black and white, links")
    p.add_argument("--dir", help="default: wireframe")
    p.add_argument("--list", action="store_true", help="also print the screen x state checklist for design intake")

    p = add("release", cmd_release, "release check, or release notes from squash commits")
    p.add_argument("action", choices=["check", "notes"])
    p.add_argument("--version")

    p = add("overhaul", cmd_overhaul, "/overhaul: guard, baseline, measure, notes, report, plancheck, cleanup, slimcheck")
    p.add_argument("action", choices=["guard", "baseline", "measure", "notes", "report", "plancheck", "cleanup", "slimcheck"])
    p.add_argument("what", nargs="?", choices=["snapshot", "check"], help="guard: snapshot before step 1, check after each step")
    p.add_argument("--no-gh", action="store_true", help="guard: don't record GitHub issues, labels and PRs")
    p.add_argument("--timeout", type=int, default=600, help="baseline: seconds per command")
    p.add_argument("--dir", help="baseline: the app folder inside a monorepo, such as web")
    p.add_argument("--clone-dir", help="baseline: where to clone HEAD (default .studio/overhaul/clone)")
    p.add_argument("--final", action="store_true", help="notes: also require the confirmed goal, journeys and directions")
    p.add_argument("--rescore", action="store_true", help="report: a rescore, compared with the last report, no directions")
    p.add_argument("--file", help="cleanup: the list (default .studio/overhaul/cleanup.md)")
    p.add_argument("--run", action="store_true", help="cleanup: run the gh commands")
    p.add_argument("--yes", action="store_true", help="cleanup --run: only after the owner's yes in chat")
    p.add_argument("--body", help="slimcheck: the PR body file")
    p.add_argument("--base", help="slimcheck: the base branch")

    a = ap.parse_args()
    if a.sub == "review":
        if a.parse:
            return cmd_review_parse(a)
        if not a.tool:
            ap.error("review needs --tool claude, codex or brief (or --parse)")
    if a.sub == "tickets":
        a.n = a.n if a.action == "add" else (a.nums[0] if a.nums else None)
        if a.action == "status":
            if len(a.nums) < 1 or not a.to_status:
                ap.error("tickets status N --status <open|building|pr|merged|blocked>")
        if a.action in ("start", "run", "merged", "renumber") and a.n is None:
            ap.error(f"tickets {a.action} needs a ticket number")
    a.fn(a)


if __name__ == "__main__":
    main()
