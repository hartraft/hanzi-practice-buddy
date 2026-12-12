#!/usr/bin/env python3
"""Build the bundled AnimCJK ZhHant stroke dataset for hanzi-practice-buddy.

Downloads the per-character SVG files from the AnimCJK repository
(https://github.com/parsimonhi/animCJK, ``svgsZhHant`` folder) for every
character used by the bundled TOCFL vocabulary decks, converts them to the
Hanzi Writer charData format (``strokes`` + ``medians``) and writes
``data/animcjk_zhhant.json``.

Coordinate conversion: AnimCJK SVGs use a 1024x1024 viewBox with the y axis
pointing down. Hanzi Writer / MakeMeAHanzi data uses the same 1024 grid with
the y axis pointing up and a vertical offset (character bounds y in
[-124, 900]). The conversion applied to every point/path is therefore:

    x_hw = x_svg
    y_hw = 900 - y_svg

By default SVGs are downloaded through the GitHub CLI (``gh``), which must
be authenticated. Alternatively pass ``--animcjk-checkout DIR`` pointing at a
sparse clone of the AnimCJK repository, e.g.:

    git clone --depth 1 --filter=blob:none --sparse \
        https://github.com/parsimonhi/animCJK.git /tmp/animCJK
    cd /tmp/animCJK && git sparse-checkout set svgsZhHant licenses
    python scripts/build_animcjk_data.py --animcjk-checkout /tmp/animCJK

Re-run with ``--ref`` to update to a newer AnimCJK commit; the commit SHA is
recorded in the generated file's metadata.

Usage:
    python scripts/build_animcjk_data.py [--ref master] [--animcjk-checkout DIR]
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANIMCJK_REPO = "parsimonhi/animCJK"
SVG_DIR = "svgsZhHant"
LICENSE_PATH = "licenses/APL/english/ARPHICPL.TXT"
DEFAULT_CACHE_DIR = os.path.join(REPO_ROOT, ".animcjk_svg_cache")

TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
CMD_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]")
ARITY = {"M": 2, "L": 2, "T": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "A": 7, "Z": 0}

# Vertical flip between AnimCJK SVG coordinates (y down, 0..1024) and
# Hanzi Writer charData coordinates (y up, bounds y in [-124, 900]).
Y_FLIP = 900


def run_gh(args, binary=False):
    cmd = ["gh", "api"] + args
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"gh api {' '.join(args)} failed: {result.stderr.decode(errors='replace')}")
    return result.stdout if binary else result.stdout.decode()


def tokenize(d):
    return TOKEN_RE.findall(d)


def parse_commands(d):
    """Parse a path 'd' string into a list of (cmd, [floats]) with implicit
    repeated coordinate sets expanded into repeated commands."""
    tokens = tokenize(d)
    commands = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if not CMD_RE.fullmatch(tok):
            i += 1
            continue
        cmd = tok
        i += 1
        arity = ARITY[cmd.upper()]
        if arity == 0:
            commands.append((cmd, []))
            continue
        while i < len(tokens) and not CMD_RE.fullmatch(tokens[i]):
            nums = [float(tokens[i + k]) for k in range(arity)]
            if i + arity > len(tokens):
                break
            commands.append((cmd, nums))
            i += arity
    return commands


def flip_commands(commands):
    """Return new commands with y flipped (y -> Y_FLIP - y)."""
    out = []
    for cmd, nums in commands:
        upper = cmd.upper()
        rel = cmd.islower()
        nums = list(nums)
        if upper in ("M", "L", "T"):
            for k in range(1, len(nums), 2):
                nums[k] = -nums[k] if rel else Y_FLIP - nums[k]
        elif upper == "H":
            pass
        elif upper == "V":
            for k in range(0, len(nums)):
                nums[k] = -nums[k] if rel else Y_FLIP - nums[k]
        elif upper in ("C", "S", "Q"):
            for k in range(1, len(nums), 2):
                nums[k] = -nums[k] if rel else Y_FLIP - nums[k]
        elif upper == "A":
            # rx ry rot large-arc sweep x y -> only y (index 6) flips
            for k in range(6, len(nums), 7):
                nums[k] = -nums[k] if rel else Y_FLIP - nums[k]
        out.append((cmd, nums))
    return out


def commands_to_path(commands):
    parts = []
    for cmd, nums in commands:
        if nums:
            parts.append(cmd + " ".join(f"{n:g}" for n in nums))
        else:
            parts.append(cmd)
    return " ".join(parts)


def path_to_points(d):
    """Flatten a (median) path into a list of [x, y] points with y flipped
    to Hanzi Writer coordinates."""
    points = []
    cx = cy = 0.0
    sx = sy = 0.0
    for cmd, nums in parse_commands(d):
        upper = cmd.upper()
        rel = cmd.islower()
        if upper == "M":
            for k in range(0, len(nums), 2):
                x = nums[k] + (cx if rel else 0)
                y = nums[k + 1] + (cy if rel else 0)
                points.append([round(x, 2), round(Y_FLIP - y, 2)])
                cx, cy = x, y
                sx, sy = x, y
        elif upper == "L":
            for k in range(0, len(nums), 2):
                x = nums[k] + (cx if rel else 0)
                y = nums[k + 1] + (cy if rel else 0)
                points.append([round(x, 2), round(Y_FLIP - y, 2)])
                cx, cy = x, y
        elif upper == "H":
            for k in range(0, len(nums)):
                x = nums[k] + (cx if rel else 0)
                points.append([round(x, 2), round(Y_FLIP - cy, 2)])
                cx = x
        elif upper == "V":
            for k in range(0, len(nums)):
                y = nums[k] + (cy if rel else 0)
                points.append([round(cx, 2), round(Y_FLIP - y, 2)])
                cy = y
        elif upper in ("C", "S", "Q"):
            # flatten curves into a few sample points
            if upper == "C":
                segs = [nums[k:k + 6] for k in range(0, len(nums), 6)]
                pts = []
                for s in segs:
                    pts.extend([s[0:2], s[2:4], s[4:6]])
            elif upper == "Q":
                segs = [nums[k:k + 4] for k in range(0, len(nums), 4)]
                pts = []
                for s in segs:
                    pts.extend([s[0:2], s[2:4]])
            else:  # S behaves like C for sampling purposes here
                segs = [nums[k:k + 4] for k in range(0, len(nums), 4)]
                pts = []
                for s in segs:
                    pts.extend([s[0:2], s[2:4]])
            for p in pts:
                x = p[0] + (cx if rel else 0)
                y = p[1] + (cy if rel else 0)
                cx, cy = x, y
            points.append([round(cx, 2), round(Y_FLIP - cy, 2)])
        elif upper == "Z":
            cx, cy = sx, sy
    # drop consecutive duplicates
    deduped = []
    for p in points:
        if not deduped or deduped[-1] != p:
            deduped.append(p)
    return deduped


def strip_ns(tag):
    return tag.split("}", 1)[-1]


def parse_animcjk_svg(svg_text, char):
    """Extract stroke paths and median polylines from one AnimCJK SVG.

    Stroke outline paths have ids like ``z25151d3``; the animation "median"
    paths carry ``style="--d:3s;"`` and a matching ``clip-path``. Both are
    ordered by that stroke number.
    """
    import xml.etree.ElementTree as ET

    root = ET.fromstring(svg_text)
    strokes = {}
    medians = {}
    for el in root.iter():
        if strip_ns(el.tag) != "path":
            continue
        d = el.get("d")
        if not d:
            continue
        pid = el.get("id") or ""
        m = re.search(r"d(\d+)$", pid)
        if m:
            strokes[int(m.group(1))] = d
            continue
        style = el.get("style") or ""
        m = re.search(r"--d:(\d+)s", style)
        if m and el.get("clip-path"):
            medians[int(m.group(1))] = d
    n = len(strokes)
    if n == 0 or len(medians) != n:
        raise ValueError(f"{char!r}: expected equal stroke/median counts, got {len(strokes)}/{len(medians)}")
    ordered_strokes = []
    ordered_medians = []
    for k in range(1, n + 1):
        if k not in strokes or k not in medians:
            raise ValueError(f"{char!r}: missing stroke index {k}")
        ordered_strokes.append(commands_to_path(flip_commands(parse_commands(strokes[k]))))
        ordered_medians.append(path_to_points(medians[k]))
    return {"strokes": ordered_strokes, "medians": ordered_medians}


def read_svg(fname, ref, cache_dir, checkout=None):
    if checkout:
        src = os.path.join(checkout, SVG_DIR, fname)
        if not os.path.exists(src):
            return None
        with open(src, encoding="utf-8") as f:
            return f.read()
    dest = os.path.join(cache_dir, fname)
    if not (os.path.exists(dest) and os.path.getsize(dest) > 0):
        data = run_gh(["-H", "Accept: application/vnd.github.raw",
                       f"repos/{ANIMCJK_REPO}/contents/{SVG_DIR}/{fname}?ref={ref}"], binary=True)
        with open(dest, "wb") as f:
            f.write(data)
    with open(dest, encoding="utf-8") as f:
        return f.read()


def read_license(ref, dest, checkout=None):
    if checkout:
        src = os.path.join(checkout, LICENSE_PATH)
        if os.path.exists(src):
            with open(src, encoding="utf-8") as f:
                content = f.read()
            with open(dest, "w", encoding="utf-8") as f:
                f.write(content)
            return
    data = run_gh(["-H", "Accept: application/vnd.github.raw",
                   f"repos/{ANIMCJK_REPO}/contents/{LICENSE_PATH}?ref={ref}"], binary=True)
    with open(dest, "wb") as f:
        f.write(data)


def list_zhhant_files(ref, checkout=None):
    if checkout:
        svg_dir = os.path.join(checkout, SVG_DIR)
        return set(os.listdir(svg_dir))
    out = run_gh([f"repos/{ANIMCJK_REPO}/git/trees/{ref}:{SVG_DIR}", "--jq", ".tree[].path"])
    return set(line.strip() for line in out.splitlines() if line.strip())


def get_commit_sha(ref, checkout=None):
    if checkout:
        result = subprocess.run(["git", "-C", checkout, "rev-parse", "HEAD"], capture_output=True)
        if result.returncode == 0:
            return result.stdout.decode().strip()
    return run_gh([f"repos/{ANIMCJK_REPO}/commits/{ref}", "--jq", ".sha"]).strip()


def vocab_chars(vocab_path):
    with open(vocab_path, encoding="utf-8") as f:
        data = json.load(f)
    chars = set()
    for deck in ("novice_1", "novice_2"):
        for entry in data.get(deck, []):
            for c in entry.get("vocabulary", ""):
                if ord(c) > 0x2E7F:
                    chars.add(c)
    return chars


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="master", help="AnimCJK git ref (default: master)")
    parser.add_argument("--vocab", default=os.path.join(REPO_ROOT, "data", "vocabulary_novice.json"))
    parser.add_argument("--out", default=os.path.join(REPO_ROOT, "data", "animcjk_zhhant.json"))
    parser.add_argument("--cache-dir", default=DEFAULT_CACHE_DIR)
    parser.add_argument("--animcjk-checkout", default=None,
                        help="path to a sparse clone of parsimonhi/animCJK (uses it instead of the GitHub API)")
    parser.add_argument("--extra-chars", default="", help="extra characters to include, e.g. '房間'")
    args = parser.parse_args()

    chars = vocab_chars(args.vocab) | set(args.extra_chars)
    available = list_zhhant_files(args.ref, args.animcjk_checkout)
    commit = get_commit_sha(args.ref, args.animcjk_checkout)
    os.makedirs(args.cache_dir, exist_ok=True)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    license_out = os.path.join(REPO_ROOT, "licenses", "APL-ARPHICPL.TXT")
    os.makedirs(os.path.dirname(license_out), exist_ok=True)
    read_license(args.ref, license_out, args.animcjk_checkout)

    out_chars = {}
    missing = []
    for c in sorted(chars):
        fname = f"{ord(c)}.svg"
        if fname not in available:
            missing.append(c)
            continue
        svg_text = read_svg(fname, args.ref, args.cache_dir, args.animcjk_checkout)
        if svg_text is None:
            missing.append(c)
            continue
        out_chars[c] = parse_animcjk_svg(svg_text, c)

    payload = {
        "meta": {
            "source": "AnimCJK svgsZhHant (Taiwan-oriented Traditional Chinese set)",
            "repo": f"https://github.com/{ANIMCJK_REPO}",
            "commit": commit,
            "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "license": "Arphic Public License (APL) 1.0 - see licenses/APL-ARPHICPL.TXT",
            "derivedFrom": "MakeMeAHanzi project + Arphic PL KaitiM Big5 font (per AnimCJK file headers)",
            "coordinateConversion": "x_hw = x_svg; y_hw = 900 - y_svg (Hanzi Writer y-up grid, bounds y in [-124, 900])",
            "format": "Hanzi Writer charData: { strokes: [svg path d], medians: [[[x, y], ...], ...] }",
            "note": "Covers the bundled TOCFL deck characters present in AnimCJK svgsZhHant; "
                    "all other characters fall back to Hanzi Writer per character at runtime.",
        },
        "chars": out_chars,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    print(f"Wrote {args.out}: {len(out_chars)} characters from AnimCJK @ {commit[:12]} ({args.ref})")
    print(f"Fallback (no AnimCJK ZhHant data): {len(missing)} characters: {''.join(missing)}")


if __name__ == "__main__":
    sys.exit(main())
