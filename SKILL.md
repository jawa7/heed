---
name: heed
description: Transcribe audio recordings to text locally with faster-whisper, and optionally structure the transcript into a readable pdf/md/html document. Use when the user wants to transcribe audio/voice recordings, turn a recording into text, or invokes /heed, /heed init, /heed raw, or /heed ok.
triggers:
  - heed
  - transcribe this audio
  - transcribe this recording
  - turn this audio into text
  - расшифруй аудио
  - транскрибируй аудио
---

# heed — local audio transcription

Runs entirely locally via `faster-whisper` — no audio ever leaves the
machine. A Python CLI (`scripts/heed.py`) handles everything deterministic:
environment setup, file scanning, transcription, rendering. You (the agent)
handle the judgment calls: confirming with the user, and writing the
structured markdown for the `ok` step — the CLI has no opinion on that.

CLI path: `~/.claude/skills/heed/scripts/heed.py` — call it `$HEED` below.
Use whichever of `python3` / `python` Step 0 found; call it `$PY`.

## Step 0 — is Python installed at all?

Run: `command -v python3 || command -v python`

If neither exists, this is BLOCKING — nothing below can run without Python.
Ask via AskUserQuestion:
- **"Install Python for me"** → with explicit consent, run the platform
  installer: `brew install python3` (macOS), `winget install
  Python.Python.3.12` (Windows), `sudo apt install python3` or `sudo dnf
  install python3` (Linux — pick by `command -v apt || command -v dnf`).
- **"I'll install it myself"** → point them to https://python.org/downloads
  (Windows: tick "Add python.exe to PATH" during install), then ask them to
  say when it's done so you can re-check.
- **"What is Python and why do I need it?"** → one short paragraph: Python
  is a programming language; the transcription engine this skill uses is a
  Python program, so Python needs to be present to run it — same idea as
  needing a video player installed to play a video file. Then re-show the
  same three options.

## Step 1 — env check / init

Run: `$PY $HEED env-check`

First call also silently bootstraps `~/.heed/venv` and installs
dependencies — can take a minute or two; mention that if it's the first run.

If the JSON output has `config_exists: false`, `workdir: null`, or a
non-empty `workdir_missing_paths`: the configured workdir doesn't exist (or
is missing one of its `audio`/`text`/`result` subfolders) — this includes
brand-new setups and previously-working setups whose folder got deleted,
moved, or was a stale/leftover path. Tell the user plainly what's wrong
(e.g. "your configured workdir `<path>` doesn't exist anymore"), then ask
where to keep their audio/transcripts (default `~/voices` — just press
enter for that). Then run `$PY $HEED init --workdir "<path>"`. Never report
"no audio found" when the workdir itself is missing — those are different
situations and need different messages.

## Step 2 — command routing

- **`/heed`** (no args) → treat as `raw`.
- **`/heed init`** → stop after Step 1. Report the workdir and that setup
  is done. Do not scan or transcribe anything.
- **`/heed raw`** → run the raw-transcription flow below.
- **`/heed ok [pdf|md|html]`** → run the raw flow first, then the
  structuring flow, rendering in the given format (or the configured
  default if no format was given).

### Raw-transcription flow
1. `$PY $HEED scan --stage raw` → `{"pending": [...]}`,
   `{"error": ..., "collisions": {...}}` if two files share a name (e.g.
   `meeting.wav` and `meeting.mp3`) — tell the user which files collide and
   ask them to rename one, then stop; do not guess which one to use — or
   `{"error": ..., "workdir_missing_paths": [...]}` if the workdir or one of
   its subfolders is gone — treat this exactly like the Step 1 missing-workdir
   case: tell the user, ask for a path, re-run `init`, then retry the scan.
2. Empty `pending` → tell the user there's nothing new to transcribe, stop.
3. Non-empty → show the file list, ask for confirmation via AskUserQuestion
   (**blocking** — wait for yes, do not proceed without it).
4. On yes: `$PY $HEED transcribe --files <stems...>` (omit `--files` to do
   everything pending). Report what landed in `text/`.

### Structuring flow (`ok` only)
1. `$PY $HEED scan --stage result` → same `{"pending": [...]}` /
   `{"error": ..., "collisions": {...}}` shape as above.
2. Empty `pending` → tell the user everything already has a result, stop.
3. Non-empty → show the list, ask for confirmation (blocking, same as above).
4. On yes, for each pending stem: read `text/<stem>.txt` yourself and write
   a structured markdown version following
   [REFERENCE.md](REFERENCE.md) — **you** do this, not the CLI, it has no
   judgment about content. Write it to a temp `.md` file, then render:
   `$PY $HEED render --input <tmp.md> --output "<workdir>/result/<stem>.<ext>" --format <pdf|md|html>`.

## Config

`$PY $HEED config` prints current settings (`model_size`, `language`,
`result_format`, `workdir`). `$PY $HEED config --set model_size=medium`
(or `language=ru`, `result_format=md`) changes one value. Only touch this
if the user explicitly asks to change a default.
