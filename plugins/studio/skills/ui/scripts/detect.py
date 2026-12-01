#!/usr/bin/env python3
"""Detect the UI platform, stack and design files of a project for /ui.

Usage:
  detect.py [DIR]          print JSON for DIR (default: current folder)
  detect.py [DIR] --text   print a short human summary instead

It only reads files. A repo can hold more than one platform, so every match is
listed with the files that prove it. `.studio/config.json` "adapter" wins when set.
"""

import json
import os
import re
import sys

SKIP = {".git", "node_modules", "build", "dist", ".next", "out", "DerivedData", "Pods",
        ".gradle", "Library", "Temp", "obj", "bin", "Intermediate", "Saved", ".venv",
        "venv", "__pycache__", ".godot", "target", "vendor", ".turbo", ".svelte-kit"}
MAX_DEPTH = 5

WEB_FRAMEWORKS = ["next", "nuxt", "@remix-run/react", "react-router", "astro", "@sveltejs/kit",
                  "svelte", "vue", "@angular/core", "solid-js", "preact", "react", "vite"]
WEB_UI = {"tailwindcss": "Tailwind", "@radix-ui/react-slot": "Radix", "@base-ui-components/react": "Base UI",
          "@base-ui/react": "Base UI", "@mui/material": "MUI", "@chakra-ui/react": "Chakra",
          "@mantine/core": "Mantine", "bootstrap": "Bootstrap", "styled-components": "styled-components",
          "@emotion/react": "Emotion", "framer-motion": "Framer Motion", "motion": "Motion"}
FONT_EXT = (".woff2", ".woff", ".ttf", ".otf")


def walk(root):
    root_depth = root.rstrip(os.sep).count(os.sep)
    for dirpath, dirnames, filenames in os.walk(root):
        depth = dirpath.count(os.sep) - root_depth
        dirnames[:] = [d for d in dirnames if d not in SKIP and not d.startswith(".")
                       or d in (".studio",)]
        if depth >= MAX_DEPTH:
            dirnames[:] = [d for d in dirnames if d.endswith((".xcodeproj", ".xcassets"))]
        for d in list(dirnames):
            if d.endswith(".xcodeproj"):
                yield os.path.join(dirpath, d), True
        for f in filenames:
            yield os.path.join(dirpath, f), False


def read(path, limit=400_000):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read(limit)
    except OSError:
        return ""


def rel(root, path):
    return os.path.relpath(path, root)


def detect(root):
    root = os.path.realpath(root)
    found = {}
    design = {"DESIGN.md": None, "PRODUCT.md": None}
    tokens, fonts, components = [], [], []
    swift_imports = set()

    def add(platform, evidence, **extra):
        entry = found.setdefault(platform, {"evidence": [], "stack": []})
        if evidence not in entry["evidence"] and len(entry["evidence"]) < 6:
            entry["evidence"].append(evidence)
        for key, value in extra.items():
            for v in value if isinstance(value, list) else [value]:
                if v and v not in entry[key]:
                    entry[key].append(v)

    for path, is_dir in walk(root):
        name = os.path.basename(path)
        r = rel(root, path)
        if is_dir and name.endswith(".xcodeproj"):
            pbx = read(os.path.join(path, "project.pbxproj"))
            subs = []
            if re.search(r"SDKROOT = iphoneos|SUPPORTED_PLATFORMS = [^;]*iphone", pbx):
                subs.append("iOS")
            if re.search(r"TARGETED_DEVICE_FAMILY = \"?[^;]*2", pbx):
                subs.append("iPadOS")
            if re.search(r"SDKROOT = macosx|SUPPORTED_PLATFORMS = [^;]*macosx", pbx):
                subs.append("macOS")
            if "xros" in pbx:
                subs.append("visionOS")
            if "watchos" in pbx:
                subs.append("watchOS")
            add("apple", r, stack=subs)
            continue
        if name in design and design[name] is None and os.path.dirname(path) == root:
            design[name] = r
        if name == "package.json":
            try:
                pkg = json.loads(read(path))
            except json.JSONDecodeError:
                continue
            deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            frameworks = [f for f in WEB_FRAMEWORKS if f in deps]
            if frameworks or "index.html" in os.listdir(os.path.dirname(path)):
                ui = sorted({v for k, v in WEB_UI.items() if k in deps})
                add("web", r, stack=frameworks[:2] + ui)
                scripts = pkg.get("scripts", {})
                for key in ("dev", "start", "preview", "storybook"):
                    if key in scripts:
                        found["web"].setdefault("run", {})[key] = scripts[key]
        elif name == "index.html" and path.count(os.sep) - root.count(os.sep) <= 2 \
                and not os.path.exists(os.path.join(os.path.dirname(path), "package.json")):
            add("web", r, stack="static HTML")
            found["web"].setdefault("run", {})["static"] = f"python3 -m http.server --directory {os.path.dirname(r) or '.'}"
        elif name == "components.json" and '"tailwind"' in read(path):
            add("web", r, stack="shadcn/ui")
            components.append(r)
        elif name == "Package.swift":
            text = read(path)
            subs = [p for p, pat in (("iOS", r"\.iOS\("), ("macOS", r"\.macOS\("),
                                     ("visionOS", r"\.visionOS\("), ("watchOS", r"\.watchOS\("))
                    if re.search(pat, text)]
            add("apple", r, stack=subs)
        elif name.endswith(".swift"):
            text = read(path, 4000)
            for fw in ("SwiftUI", "UIKit", "AppKit"):
                if re.search(rf"^import {fw}\b", text, re.M):
                    swift_imports.add(fw)
        elif name in ("build.gradle", "build.gradle.kts"):
            text = read(path)
            if "com.android.application" in text or "com.android.library" in text or "android {" in text:
                add("android", r, stack="Compose" if "compose" in text.lower() else "Views")
        elif name == "AndroidManifest.xml":
            add("android", r)
        elif name.endswith(".csproj"):
            text = read(path)
            for flag, label in (("UseWinUI", "WinUI 3"), ("UseWPF", "WPF"), ("UseWindowsForms", "WinForms")):
                if re.search(rf"<{flag}>\s*true", text, re.I):
                    add("windows", r, stack=label)
            if "Microsoft.WindowsAppSDK" in text:
                add("windows", r, stack="Windows App SDK")
        elif name == "Package.appxmanifest":
            add("windows", r)
        elif name == "ProjectVersion.txt" and os.path.basename(os.path.dirname(path)) == "ProjectSettings":
            version = re.search(r"m_EditorVersion: (\S+)", read(path))
            add("games", r, stack=["Unity"] + ([f"Unity {version.group(1)}"] if version else []))
        elif name.endswith(".uproject"):
            add("games", r, stack="Unreal")
        elif name == "project.godot":
            add("games", r, stack="Godot")
        elif name.endswith(FONT_EXT) and len(fonts) < 12:
            fonts.append(r)
        elif name.endswith(".colorset") or (name == "Contents.json" and ".colorset" in path):
            if len(tokens) < 12:
                tokens.append(os.path.dirname(r) if name == "Contents.json" else r)
        elif re.match(r"(tailwind\.config\.\w+|tokens?\.json|.*\.tokens\.json|theme\.(ts|js|css)|globals?\.css|"
                      r"variables\.css|Color\.kt|Theme\.kt|colors\.xml|themes\.xml|.*\.uss|"
                      r"App\.xaml|.*Theme.*\.xaml|.*\.tres)$", name):
            if len(tokens) < 12:
                tokens.append(r)
        elif os.path.basename(os.path.dirname(path)) in ("ui", "components") and len(components) < 12:
            if name.endswith((".tsx", ".jsx", ".vue", ".svelte", ".swift", ".kt", ".xaml")):
                components.append(r)

    if "apple" in found and swift_imports:
        found["apple"]["stack"] += sorted(swift_imports)

    override = None
    config = os.path.join(root, ".studio", "config.json")
    if os.path.isfile(config):
        try:
            override = json.loads(read(config)).get("adapter")
        except json.JSONDecodeError:
            pass

    platforms = list(found)
    if override:
        choice = override
    elif len(platforms) == 1:
        choice = platforms[0]
    else:
        choice = None

    return {
        "root": root,
        "platform": choice,
        "platform_source": ".studio/config.json" if override else ("only match" if choice else
                            "ambiguous, ask the owner" if platforms else "none found"),
        "platforms": found,
        "pack": f"references/platforms/{choice}.md" if choice else None,
        "design_files": design,
        "tokens": tokens,
        "fonts": fonts,
        "components": components[:12],
    }


def text_summary(d):
    lines = [f"Project   {d['root']}"]
    if d["platform"]:
        stack = ", ".join(d["platforms"].get(d["platform"], {}).get("stack", [])) or "unknown stack"
        lines.append(f"Platform  {d['platform']} ({stack}), from {d['platform_source']}")
    else:
        lines.append(f"Platform  {d['platform_source']}: {', '.join(d['platforms']) or 'none'}")
    for p, info in d["platforms"].items():
        lines.append(f"  {p}: {', '.join(info['evidence'][:3])}")
    lines.append("Design    " + ", ".join(f"{k} {'found' if v else 'missing'}" for k, v in d["design_files"].items()))
    lines.append(f"Tokens    {', '.join(d['tokens'][:5]) or 'none found'}")
    lines.append(f"Fonts     {', '.join(d['fonts'][:5]) or 'none in repo'}")
    lines.append(f"Components {len(d['components'])} found")
    return "\n".join(lines)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = args[0] if args else "."
    if not os.path.isdir(root):
        sys.exit(f"not a folder: {root}")
    d = detect(root)
    print(text_summary(d) if "--text" in sys.argv else json.dumps(d, indent=2))


if __name__ == "__main__":
    main()
