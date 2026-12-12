# hanzi-practice-buddy

An interactive web application, PWA, and Android app for practicing Chinese characters (Hanzi) with stroke-order quizzes, TOCFL vocabulary decks, guided writing, and offline support.

## Vocabulary Dataset & Decks

The application bundles vocabulary derived from the TOCFL Vocabulary Workbook: `data/華語八千詞表20240923.xlsx`.

- **Worksheets used**: TOCFL Novice 1 (準備級一級) and Novice 2 (準備級二級).
- **Counts**: 160 entries for Novice 1, 234 entries for Novice 2 (394 total entries).
- **Fields preserved**: Context/Domain (任務領域), Traditional Chinese Vocabulary (詞彙), Pinyin (漢語拼音), and Parts of Speech (詞類) where available.

### Deck Selector
The app provides a deck selector allowing users to practice:
1. **TOCFL Novice 1**
2. **TOCFL Novice 2**
3. **TOCFL Novice 1 & 2 (Both)**
4. **Custom List** (via custom textarea input)

### Regenerating the Dataset
To regenerate the bundled JSON dataset (`data/vocabulary_novice.json`) from the source Excel workbook:
```bash
python scripts/extract_vocabulary.py
```

### Running Automated Tests
To run the Python test suite (verifying counts, required fields, duplicate handling, JSON dataset sync, and AnimCJK data integrity / 房 Taiwan regression):
```bash
pytest -o pythonpath=.
```
To run the JavaScript stroke-source tests (source selection, per-character fallback, stroke-number geometry):
```bash
node tests/test_stroke_source.js
```

---

## Features & Writing Controls

- **Language Switcher**: Toggle between English and French via the language dropdown next to the dark-mode button. The choice is saved in `localStorage` and applied to all UI text (buttons, labels, dialogs, progress, and stats). Dates are localized (`en-US` / `fr-FR`).
- **Stroke-Order Rendering**: Interactive stroke-by-stroke quiz with grading.
- **Separate Controls**:
  - Toggle to **Hide Character Prompt** (and Pinyin).
  - Toggle to **Hide Outline / Shadow**.
  - **No-Hint Mode** for advanced practice.
  - **Show Stroke Numbers** toggle to display sequential stroke numbers over the glyph during practice (off by default; persisted in `localStorage`).
  - **Stroke-Order Replay** button to animate character strokes.
- **Navigation & Progress**: Previous/next character navigation and progress indicators (`Character X of Y`).
- **Local Persistence**: Automatically saves practice streaks, daily practiced characters, total characters learned, deck selection, and writing preferences in `localStorage`.

---

## Stroke-Data Source: AnimCJK ZhHant (primary) + Hanzi Writer (fallback)

- **Primary source**: [AnimCJK](https://github.com/parsimonhi/animCJK) `svgsZhHant` — the Taiwan-oriented Traditional Chinese set (aligned with Taiwan's 4,808 commonly used characters; e.g. `dictionaryZhHant.txt` decomposes 房 as `⿸戶方` with 戶.4 + 方4). Stroke glyphs, stroke paths, and stroke order for practice come from this data, converted to Hanzi Writer's charData format (`strokes` + `medians`) into `data/animcjk_zhhant.json`. The coordinate conversion is `x_hw = x_svg`, `y_hw = 900 - y_svg` (Hanzi Writer's y-up 1024 grid).
- **Per-character fallback**: characters without usable AnimCJK data (e.g. the bopomofo symbols ㄊㄒㄗㄡㄧ, or arbitrary custom-list characters) are rendered per character by Hanzi Writer's default CDN dataset (`hanzi-writer-data@2.0` on jsdelivr), loaded through the same `charDataLoader`. The active source is shown under the writing area ("Stroke data: AnimCJK (Taiwan ZhHant)" vs "Stroke data: Hanzi Writer (fallback)") and exposed as `window.__strokeSource`; fallback data is never labelled as Taiwan-verified.
- **Coverage**: all 375 distinct hanzi in the bundled TOCFL decks are covered by AnimCJK ZhHant (only the 5 bopomofo symbols fall back).
- **Taiwan reference check (房)**: Taiwan MOE's stroke-order learning site ([房, 8 strokes, 戶部](https://stroke-order.learningweb.moe.edu.tw/dictView.jsp?ID=25151)) matches the bundled AnimCJK ZhHant data (8 strokes; stroke 1 is the 戶 dot, stroke 4 the long left-falling stroke of 戶, strokes 5–8 form 方). For 房 specifically, ZhHant vs ZhHans share the same 8-stroke order; the difference is glyph form of the 戶 component (AnimCJK documents further glyph *and* stroke-order differences between the sets, e.g. 馬 and 艹). This is regression-tested in `tests/test_animcjk_data.py`.
- **Licence & attribution**: AnimCJK stroke graphics are derived from the MakeMeAHanzi project and the Arphic PL KaitiM Big5 font and are redistributed under the **Arphic Public License 1.0**; a verbatim copy is bundled at `licenses/APL-ARPHICPL.TXT`, and the source commit is recorded in the dataset metadata (`data/animcjk_zhhant.json` → `meta.commit`, currently `5bcfadee2ecdea8f87bea22fef6985017b116191`).
- **Updating the data**: re-run `python scripts/build_animcjk_data.py --animcjk-checkout /path/to/animCJK-sparse-clone --ref <commit>` (or without `--animcjk-checkout`, using the authenticated `gh` CLI). See the script docstring for the sparse-clone commands.
- **Offline**: the dataset is bundled locally and precached by the service worker (`sw.js`), so no runtime dependency on a third-party hosted service is introduced for deck characters; Hanzi Writer fallback files from jsdelivr are cached on first use as before.
- **Stroke numbering**: the "Show Stroke Numbers" toggle renders one numbered badge per stroke at each stroke's start point (computed from the median data in the same coordinate space Hanzi Writer renders in). It works for both AnimCJK and Hanzi Writer fallback characters and is persisted via the existing `localStorage` preferences.

---

## Android APK & Capacitor Packaging

The web app is packaged for Android using Capacitor.

### Building Web Assets & Syncing
```bash
npm install
npm run build
```

### Building Android APK Locally
1. Ensure Java JDK 17 and Android SDK are installed.
2. Open the Android project in Android Studio or build via Gradle:
```bash
cd android
./gradlew assembleDebug
```
The resulting debug APK will be located at `android/app/build/outputs/apk/debug/app-debug.apk`.

### GitHub Actions CI & Release Workflows
- **CI Workflow (`.github/workflows/build-apk.yml`)**: Automatically runs the test suite and builds the Android debug APK, uploading it as a downloadable artifact on every push or pull request.
- **Release Workflow (`.github/workflows/release.yml`)**: Automatically runs tests, builds the Android APK, and publishes it as a GitHub Release asset when a version tag (e.g. `v1.0.1.0`) is pushed or when triggered manually via GitHub Actions workflow dispatch (supporting parameterized `tag`, `draft`, and `prerelease` inputs).

---

## Offline Stroke-Data Availability

- **Stroke Data**: Deck characters use the bundled AnimCJK ZhHant dataset (`data/animcjk_zhhant.json`, precached by the service worker). Characters without AnimCJK coverage fall back per character to Hanzi Writer's CDN dataset (`jsdelivr.net`) on demand.
- **Service Worker Caching**: The included service worker (`sw.js`) precaches core assets and local dataset files (`/data/`, incl. the AnimCJK dataset) and caches all CDN requests (`jsdelivr.net`). Once loaded online once, characters and stroke data are fully available offline.
- **Internet Dependency**: Initial online connection is required only to fetch CDN fallback stroke data for characters not yet cached (and not covered by the bundled AnimCJK data).
