# heed — local audio transcription (agent instructions)

This is the agent-neutral version of these instructions. If you're using
Claude Code, use `SKILL.md` instead — it's the same logic wired into
Claude Code's skill system (slash command, `AskUserQuestion` prompts, etc).

This file works for any coding agent that can run shell commands and read
a repo-level instructions file (Cursor, Windsurf, Codex CLI, Cline, and
similar — many read `AGENTS.md` automatically when it sits at the repo
root; otherwise paste this file's contents into your agent's custom
instructions/rules).

Runs entirely locally via `faster-whisper` — no audio ever leaves the
machine. A Python CLI (`scripts/heed.py`) handles everything
deterministic: environment setup, file scanning, transcription, rendering.
You (the agent) handle the judgment calls: confirming with the user, and
writing the structured markdown for the `ok` step — the CLI has no opinion
on that.

CLI path: `scripts/heed.py`, relative to this file's own directory — call
it `$HEED` below. Use whichever of `python3` / `python` Step 0 found;
call it `$PY`.

If your interface has no slash-command concept, treat any user request to
transcribe audio, or an explicit "heed raw" / "heed ok" mention, as the
trigger for the flows below.

## Step 0 — is Python installed at all?

Run: `command -v python3 || command -v python`

If neither exists, this is BLOCKING — nothing below can run without
Python. Ask the user directly (however your interface takes input — a
plain question is fine, wait for the reply before continuing):
- **Install Python for them** → with their explicit consent, run the
  platform installer: `brew install python3` (macOS), `winget install
  Python.Python.3.12` (Windows), `sudo apt install python3` or `sudo dnf
  install python3` (Linux — pick by `command -v apt || command -v dnf`).
- **They install it themselves** → point them to
  https://python.org/downloads (Windows: tick "Add python.exe to PATH"
  during install), then ask them to say when it's done so you can
  re-check.
- **They ask what Python is / why it's needed** → one short paragraph:
  Python is a programming language; the transcription engine this tool
  uses is a Python program, so Python needs to be present to run it — same
  idea as needing a video player installed to play a video file. Then
  re-offer the same options.

## Step 1 — env check / init

Run: `$PY $HEED env-check`

First call also silently bootstraps `~/.heed/venv` and installs
dependencies — can take a minute or two; mention that if it's the first
run.

If the JSON output has `config_exists: false` or `workdir: null`: ask the
user where to keep their audio/transcripts (default `~/voices` — pressing
enter picks that). Then run `$PY $HEED init --workdir "<path>"`.

## Step 2 — command routing

- **Plain "transcribe my audio" / no explicit mode** → treat as `raw`.
- **"heed init"** → stop after Step 1. Report the workdir and that setup
  is done. Do not scan or transcribe anything.
- **"heed raw"** → run the raw-transcription flow below.
- **"heed ok [pdf|md|html]"** → run the raw flow first, then the
  structuring flow, rendering in the given format (or the configured
  default if no format was given).

### Raw-transcription flow
1. `$PY $HEED scan --stage raw` → `{"pending": [...]}`, or
   `{"error": ..., "collisions": {...}}` if two files share a name (e.g.
   `meeting.wav` and `meeting.mp3`) — tell the user which files collide and
   ask them to rename one, then stop; do not guess which one to use.
2. Empty `pending` → tell the user there's nothing new to transcribe, stop.
3. Non-empty → show the file list, ask for confirmation (**blocking** —
   wait for a yes, do not proceed without it).
4. On yes: `$PY $HEED transcribe --files <stems...>` (omit `--files` to do
   everything pending). Report what landed in `text/`.

### Structuring flow (`ok` only)
1. `$PY $HEED scan --stage result` → same `{"pending": [...]}` /
   `{"error": ..., "collisions": {...}}` shape as above.
2. Empty `pending` → tell the user everything already has a result, stop.
3. Non-empty → show the list, ask for confirmation (blocking, same as
   above).
4. On yes, for each pending stem: read `text/<stem>.txt` yourself and
   write a structured markdown version following
   [REFERENCE.md](REFERENCE.md) — **you** do this, not the CLI, it has no
   judgment about content. Write it to a temp `.md` file, then render:
   `$PY $HEED render --input <tmp.md> --output "<workdir>/result/<stem>.<ext>" --format <pdf|md|html>`.

## Config

`$PY $HEED config` prints current settings (`model_size`, `language`,
`result_format`, `workdir`). `$PY $HEED config --set model_size=medium`
(or `language=ru`, `result_format=md`) changes one value. Only touch this
if the user explicitly asks to change a default.
