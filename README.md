# capcut-editor

Python scripts that build and edit **CapCut Desktop** projects (macOS) by writing the project's `draft_info.json` directly, with no CapCut API and no third-party Python packages. Made for batch-producing vertical short videos (TikTok/Reels/Shorts) from templates.

> Status: personal tooling, published as-is. Comments and docs are mostly German. MIT licensed.

## What it does

- **`capcut_fx.py`**: add effects, transitions, text/clip animations and keyframes to a CapCut project. Run `python3 capcut_fx.py learn` first: it reads your own CapCut projects and builds the local effect catalog (`fx/`, not included) from the effects you have used.
- **`build_*.py`**: rebuild an existing CapCut project in place from a JSON spec (ranked lists, voice-over videos, photo stories, …). See `examples/list-spec.json`.
- **Checks**: `scene_check.py` (scene cuts inside clips), `lag_scan.py` (stutter), `qual_scan.py` (resolution), `dupe_scan.py`, `vo_check.py` (voice-over gaps), `fit_length.py`, `normalize.py` (size and loudness).
- **Helpers**: `prep_voice.py`, `compose_clip.py`, `make_follow.py`, `preview_*.py` (ffmpeg previews without opening CapCut), `face_scan.swift` (Apple Vision face detection).

## Requirements

- macOS, CapCut Desktop (projects in `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/`)
- Python 3.10+, `ffmpeg`/`ffprobe` (scripts expect them in `~/bin/`)
- Optional: `yt-dlp` for `dl_clips.sh`, Xcode command line tools for the Swift helpers

**Close CapCut (or go to its start screen) before a script writes a project**, otherwise CapCut overwrites the changes. The build scripts back up the project first.

## Usage

```bash
python3 capcut_fx.py search zoom --cat video_in
python3 capcut_fx.py list "~/Movies/CapCut/User Data/Projects/com.lveditor.draft/MyProject/draft_info.json"
python3 build_list.py examples/list-spec.json
```

## Notes

- No effect catalog is shipped; build your own with `learn`.
- Only use footage you have the rights to.
- Not affiliated with CapCut or ByteDance.
