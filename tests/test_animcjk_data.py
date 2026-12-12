"""Integrity and Taiwan-reference regression tests for the bundled AnimCJK
ZhHant stroke dataset (data/animcjk_zhhant.json).

Reference for 房 (U+623F): Taiwan Ministry of Education stroke-order learning
site lists 房 as 8 strokes, radical 戶:
https://stroke-order.learningweb.moe.edu.tw/dictView.jsp?ID=25151
AnimCJK's dictionaryZhHant.txt likewise decomposes 房 as ⿸戶方 (戶.4 方4).
"""

import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(ROOT, "data", "animcjk_zhhant.json")
VOCAB_PATH = os.path.join(ROOT, "data", "vocabulary_novice.json")

# Hanzi Writer / MakeMeAHanzi coordinate bounds (y axis points up).
X_RANGE = (0, 1024)
Y_RANGE = (-124, 900)

# Bopomofo symbols used by the decks have no AnimCJK ZhHant glyph and are
# expected to use the Hanzi Writer fallback.
EXPECTED_FALLBACK_CHARS = set("ㄊㄒㄗㄡㄧ")


def load_data():
    with open(DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def vocab_chars():
    with open(VOCAB_PATH, encoding="utf-8") as f:
        data = json.load(f)
    chars = set()
    for deck in ("novice_1", "novice_2"):
        for entry in data.get(deck, []):
            for c in entry.get("vocabulary", ""):
                if ord(c) > 0x2E7F:
                    chars.add(c)
    return chars


def test_meta_records_provenance_and_license():
    meta = load_data()["meta"]
    assert "parsimonhi/animCJK" in meta["repo"]
    assert meta["commit"] and len(meta["commit"]) >= 40
    assert "Arphic Public License" in meta["license"]
    assert "900 - y_svg" in meta["coordinateConversion"]


def test_every_entry_is_valid_hanzi_writer_chardata():
    chars = load_data()["chars"]
    assert len(chars) > 300
    for ch, d in chars.items():
        assert isinstance(d["strokes"], list) and len(d["strokes"]) >= 1, ch
        assert len(d["medians"]) == len(d["strokes"]), ch
        for s in d["strokes"]:
            assert isinstance(s, str) and s.startswith("M"), ch
        for median in d["medians"]:
            assert len(median) >= 2, ch
            for x, y in median:
                assert math.isfinite(x) and math.isfinite(y), ch
                assert X_RANGE[0] <= x <= X_RANGE[1], (ch, x)
                assert Y_RANGE[0] <= y <= Y_RANGE[1], (ch, y)


def test_deck_coverage_with_per_character_fallback():
    chars = load_data()["chars"]
    missing = vocab_chars() - set(chars.keys())
    # Only bopomofo symbols may be absent; they fall back to Hanzi Writer.
    assert missing == EXPECTED_FALLBACK_CHARS, f"unexpected fallback chars: {missing}"


def test_fang_matches_taiwan_moe_reference():
    """房 regression against the Taiwan MOE reference (8 strokes, 戶部)."""
    fang = load_data()["chars"]["房"]
    strokes = fang["strokes"]
    medians = fang["medians"]
    assert len(strokes) == 8, "MOE lists 房 as 8 strokes"
    assert len(medians) == 8
    # Stroke 1 is the dot of 戶 in the top-right area (y-up coordinates).
    first = medians[0]
    assert all(350 <= x and y >= 650 for x, y in first), first
    # Stroke 4 is the long left-falling stroke of 戶, ending bottom-left.
    assert medians[3][-1][0] < 150 and medians[3][-1][1] < 100, medians[3][-1]
    # Strokes 5-8 form 方 on the lower right; stroke 5 is 方's dot.
    assert medians[4][0][0] > 450 and 350 <= medians[4][0][1] <= 550, medians[4][0]
    # Last stroke is 方's final sweep, ending at the bottom.
    assert medians[7][-1][1] < 100, medians[7][-1]
