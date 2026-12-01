#!/usr/bin/env python3
"""WCAG 2 contrast ratio between two colors, for /ui.

Usage:
  contrast.py <foreground> <background> [<foreground> <background> ...]

Colors are hex (#fff, #ffffff, ffffff) or rgb(r, g, b). A foreground with
alpha, such as #ffffff80 or rgba(255, 255, 255, 0.5), is blended over the
background first. Exit code is 1 if any pair fails AA for normal text.

Thresholds (WCAG 2.2): normal text 4.5 (AA) and 7 (AAA), large text 3 (AA)
and 4.5 (AAA), non-text UI and focus indicators 3 (SC 1.4.11).
"""

import re
import sys


def parse(value):
    v = value.strip().lower()
    m = re.fullmatch(r"rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)", v)
    if m:
        r, g, b = (float(x) for x in m.group(1, 2, 3))
        a = m.group(4)
        alpha = 1.0 if a is None else (float(a[:-1]) / 100 if a.endswith("%") else float(a))
        return (r, g, b, alpha)
    v = v.lstrip("#")
    if re.fullmatch(r"[0-9a-f]{3,4}", v):
        v = "".join(c * 2 for c in v)
    if not re.fullmatch(r"[0-9a-f]{6}([0-9a-f]{2})?", v):
        raise ValueError(f"not a color: {value}")
    r, g, b = (int(v[i:i + 2], 16) for i in (0, 2, 4))
    alpha = int(v[6:8], 16) / 255 if len(v) == 8 else 1.0
    return (r, g, b, alpha)


def blend(fg, bg):
    a = fg[3]
    return tuple(fg[i] * a + bg[i] * (1 - a) for i in range(3))


def luminance(rgb):
    def channel(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(fg, bg):
    bg_rgb = bg[:3]
    fg_rgb = blend(fg, bg) if fg[3] < 1 else fg[:3]
    hi, lo = sorted((luminance(fg_rgb), luminance(bg_rgb)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def main():
    args = sys.argv[1:]
    if not args or len(args) % 2:
        print(__doc__.strip())
        sys.exit(2)
    failed = False
    for fg_s, bg_s in zip(args[::2], args[1::2]):
        try:
            fg, bg = parse(fg_s), parse(bg_s)
        except ValueError as e:
            print(e)
            sys.exit(2)
        if bg[3] < 1:
            print(f"{bg_s}: background must be opaque")
            sys.exit(2)
        r = ratio(fg, bg)
        floor = int(r * 100) / 100
        ok = lambda t: "pass" if r >= t else "FAIL"
        print(f"{fg_s} on {bg_s}: {floor:.2f}:1  "
              f"normal AA {ok(4.5)}, AAA {ok(7)}  large AA {ok(3)}, AAA {ok(4.5)}  non-text {ok(3)}")
        failed |= r < 4.5
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
