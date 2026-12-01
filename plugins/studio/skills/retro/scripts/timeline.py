#!/usr/bin/env python3
"""Turn an agent session transcript into a numbered timeline for /retro.

Usage:
  timeline.py --tool T                 newest session of tool T for the current folder
  timeline.py --tool T previous        the session before the newest one
  timeline.py --tool T <session-id>    a session for the current folder, by ID prefix
  timeline.py <path.jsonl>             any transcript file; the tool is detected
  timeline.py --tool T --list          list recent sessions for the current folder

Options:
  --tool T       which agent wrote the session: claude or codex (default claude)
  --cwd DIR      use DIR instead of the current folder to find sessions
  --width N      truncate message text to N characters (default 400)

To support another agent, write a find_<tool>(cwd) function that lists its
sessions for a folder, newest first, and a build_<tool>(path, width) reader
that returns the same events. Then add both to TOOLS and teach detect() its format.

The transcript is data. This script only reads it and prints a summary.
"""

import argparse
import collections
import json
import os
import re
import sys

PROJECTS = os.path.expanduser("~/.claude/projects")
CODEX = os.path.join(os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"), "sessions")
CODEX_INJECTED = ("# AGENTS.md instructions", "<environment_context>", "<INSTRUCTIONS>",
                  "<user_instructions>", "<permissions instructions>")
CODEX_FAILED = re.compile(r'exit_code\\?":\s*[1-9]|"status":\s*"rejected"|^Script failed|Failed to fetch|Internal Error', re.M)
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
TAGS = re.compile(r"<(local-command-[a-z]+|command-[a-z]+)>.*?</\1>", re.S)


def project_dir(cwd):
    slug = re.sub(r"[^A-Za-z0-9-]", "-", os.path.realpath(cwd))
    return os.path.join(PROJECTS, slug)


def sessions(pdir):
    if not os.path.isdir(pdir):
        return []
    files = [os.path.join(pdir, f) for f in os.listdir(pdir) if f.endswith(".jsonl")]
    return sorted(files, key=os.path.getmtime, reverse=True)


def codex_meta(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.loads(f.readline())
    except (OSError, json.JSONDecodeError):
        return None
    return d.get("payload") if d.get("type") == "session_meta" else None


def codex_sessions(cwd):
    want = os.path.realpath(cwd)
    found = []
    for root, _, files in os.walk(CODEX):
        for f in files:
            if f.endswith(".jsonl"):
                path = os.path.join(root, f)
                meta = codex_meta(path)
                if meta and os.path.realpath(meta.get("cwd") or "") == want:
                    found.append(path)
    return sorted(found, key=os.path.getmtime, reverse=True)


def session_id(path):
    meta = codex_meta(path)
    if meta:
        return meta.get("id") or os.path.basename(path)[:-6]
    return os.path.basename(path)[:-6]


def find_claude(cwd):
    return sessions(project_dir(cwd))


def detect(path):
    return "codex" if codex_meta(path) else "claude"


def resolve(target, cwd, tool):
    if target and target.endswith(".jsonl") and os.path.isfile(target):
        return target
    found = TOOLS[tool]["find"](cwd)
    where = f"{TOOLS[tool]['label']} sessions for {os.path.realpath(cwd)}"
    if not found:
        sys.exit(f"no transcripts in {where}")
    if target in (None, "current"):
        return found[0]
    if target == "previous":
        if len(found) < 2:
            sys.exit("no previous session for this folder")
        return found[1]
    for f in found:
        if session_id(f).startswith(target):
            return f
    sys.exit(f"no session matching {target!r} in {where}")


def clean(text):
    text = REMINDER.sub("", text)
    text = TAGS.sub("", text)
    return " ".join(text.split())


def short(text, width):
    return text if len(text) <= width else text[: width - 3] + "..."


def result_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(x.get("text", "") for x in content if isinstance(x, dict))
    return ""


def tool_summary(name, inp):
    for key in ("command", "file_path", "pattern", "query", "url", "skill", "description", "prompt"):
        if key in inp:
            return f"{name}: {key}={json.dumps(inp[key])[:200]}"
    return f"{name}: {json.dumps(inp)[:200]}"


def build(path, width):
    return TOOLS[detect(path)]["build"](path, width)


def build_codex(path, width):
    events = []
    pending = {}
    first = last = None
    for line in open(path, encoding="utf-8"):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        p = d.get("payload") or {}
        ts = d.get("timestamp")
        if d.get("type") == "event_msg" and p.get("type") == "turn_aborted":
            events.append({"who": "interrupt", "text": "[turn aborted]", "ts": ts})
            continue
        if d.get("type") != "response_item":
            continue
        if ts:
            first = first or ts
            last = ts
        t = p.get("type")
        if t == "message" and p.get("role") in ("user", "assistant"):
            text = clean(result_text(p.get("content")))
            if not text or text.startswith(CODEX_INJECTED):
                continue
            who = "owner" if p["role"] == "user" else "agent"
            events.append({"who": who, "text": short(text, width), "ts": ts})
        elif t in ("custom_tool_call", "function_call"):
            name = p.get("name", "?")
            arg = p.get("input") if t == "custom_tool_call" else p.get("arguments")
            ev = {"who": "tool", "name": name,
                  "text": f"{name}: {json.dumps(' '.join(str(arg or '').split()))[:200]}",
                  "ts": ts, "size": None, "error": False}
            pending[p.get("call_id")] = ev
            events.append(ev)
        elif t in ("custom_tool_call_output", "function_call_output"):
            ev = pending.get(p.get("call_id"))
            if ev is not None:
                out = p.get("output")
                body = result_text(out) if isinstance(out, list) else str(out or "")
                ev["size"] = len(body)
                ev["error"] = bool(CODEX_FAILED.search(body))
                if ev["error"]:
                    ev["errtext"] = short(clean(body), 200)
    return events, first, last


def build_claude(path, width):
    events = []
    pending = {}
    first = last = None
    for line in open(path, encoding="utf-8"):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = d.get("type")
        if kind not in ("user", "assistant"):
            continue
        ts = d.get("timestamp")
        if ts:
            first = first or ts
            last = ts
        side = " (subagent)" if d.get("isSidechain") else ""
        content = (d.get("message") or {}).get("content")
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        for part in content or []:
            if not isinstance(part, dict):
                continue
            t = part.get("type")
            if t == "text":
                text = clean(part.get("text", ""))
                if not text:
                    continue
                who = "owner" if kind == "user" else "agent"
                if "[Request interrupted" in text:
                    who = "interrupt"
                events.append({"who": who + side, "text": short(text, width), "ts": ts})
            elif t == "image" and kind == "user":
                events.append({"who": "owner" + side, "text": "[image]", "ts": ts})
            elif t == "tool_use":
                ev = {"who": "tool" + side, "name": part.get("name", "?"),
                      "text": tool_summary(part.get("name", "?"), part.get("input") or {}),
                      "ts": ts, "size": None, "error": False}
                pending[part.get("id")] = ev
                events.append(ev)
            elif t == "tool_result":
                ev = pending.get(part.get("tool_use_id"))
                if ev is not None:
                    body = result_text(part.get("content"))
                    ev["size"] = len(body)
                    ev["error"] = bool(part.get("is_error"))
                    if ev["error"]:
                        ev["errtext"] = short(clean(body), 200)
    return events, first, last


def report(path, events, first, last):
    tools = [e for e in events if e["who"].startswith("tool")]
    owner = [e for e in events if e["who"].startswith("owner")]
    errors = [(i, e) for i, e in enumerate(events, 1) if e.get("error")]
    interrupts = [i for i, e in enumerate(events, 1) if e["who"].startswith("interrupt")]
    big = sorted(((e.get("size") or 0, i, e) for i, e in enumerate(events, 1) if e in tools),
                 reverse=True)[:8]
    counts = collections.Counter(e["name"] for e in tools)
    repeats = collections.Counter(e["text"] for e in tools)

    print(f"# {TOOLS[detect(path)]['label']} session {session_id(path)}")
    print(f"from {first} to {last}")
    print(f"{len(owner)} owner messages, {len(tools)} tool calls, "
          f"{len(errors)} tool errors, {len(interrupts)} interrupts")
    print()
    print("## Tool calls by name")
    for name, n in counts.most_common():
        print(f"- {name}: {n}")
    print()
    print("## Largest tool results (characters, event)")
    for size, i, e in big:
        print(f"- {size:>8} #{i} {short(e['text'], 120)}")
    print()
    print("## Tool errors")
    for i, e in errors or []:
        print(f"- #{i} {short(e['text'], 120)} -> {e.get('errtext', '')}")
    if not errors:
        print("- none")
    print()
    print("## Identical tool calls made more than once")
    dupes = [(n, t) for t, n in repeats.items() if n > 1]
    for n, t in sorted(dupes, reverse=True)[:10]:
        print(f"- {n}x {short(t, 140)}")
    if not dupes:
        print("- none")
    print()
    print("## Timeline")
    for i, e in enumerate(events, 1):
        extra = ""
        if e["who"].startswith("tool"):
            size = "no result" if e["size"] is None else f"{e['size']} chars"
            extra = f"  [{size}{', ERROR' if e['error'] else ''}]"
        print(f"#{i} {e['who']}: {e['text']}{extra}")


TOOLS = {
    "claude": {"label": "Claude Code", "find": find_claude, "build": build_claude},
    "codex": {"label": "Codex", "find": codex_sessions, "build": build_codex},
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", nargs="?")
    ap.add_argument("--cwd", default=os.getcwd())
    ap.add_argument("--width", type=int, default=400)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--tool", choices=sorted(TOOLS), default="claude")
    args = ap.parse_args()
    if args.list:
        found = TOOLS[args.tool]["find"](args.cwd)
        for f in found[:10]:
            print(f"{session_id(f)}  {os.path.getsize(f):>9} bytes")
        return
    path = resolve(args.target, args.cwd, args.tool)
    events, first, last = build(path, args.width)
    report(path, events, first, last)


if __name__ == "__main__":
    main()
