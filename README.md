# heed

Local audio transcription for Claude Code — and any other coding agent. No
cloud, no API keys — just
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) running on your
own machine.

> Built with AI coding agents; reviewed and maintained by the author.

## Why this exists

I needed readable notes from long recordings without sending the audio to a
cloud service. I started with a quick local script and kept using it, so I
cleaned it up into a proper tool.

## What it does

- **Transcribe** — point it at a folder of audio files, get plain-text
  transcripts back. Nothing leaves your machine.
- **Structure** *(optional)* — hand the raw transcript to your AI agent and
  get a readable document (pdf/md/html) back: meeting notes, a lecture
  summary, whatever the content actually calls for. The CLI doesn't decide
  the structure — that's left to the agent, on purpose.

## Install

One command — clones (or updates, if already installed) into
`~/.claude/skills/heed` and sets up the local environment:

```bash
curl -fsSL https://raw.githubusercontent.com/jawa7/heed/main/install.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/jawa7/heed/main/install.ps1 | iex
```

Prefer to see what you're running first, or install somewhere other than
`~/.claude/skills/heed`? Set `HEED_HOME=/some/path` before piping in, or
just clone it yourself:

```bash
git clone https://github.com/jawa7/heed ~/.claude/skills/heed
```

Then, in Claude Code: `/heed init`.

### Other agents

The heavy lifting lives in a standalone Python CLI (`scripts/heed.py`)
that doesn't need Claude Code or any particular agent to run — the
installer above works the same regardless of which agent you use.

- **Cursor, Windsurf, Codex CLI, Cline, or anything that reads a
  repo-level instructions file** — many of these tools pick up
  [`AGENTS.md`](AGENTS.md) automatically once it's in your project;
  otherwise paste its contents into your agent's custom
  instructions/rules.
- **Any agent that can just run shell commands, no special integration
  at all** — point it at the commands under "How it works" below. There's
  nothing Claude-Code-specific about the CLI itself.

## Commands

| Command | Does |
|---|---|
| `/heed init` | First-time setup — picks a working folder, installs dependencies |
| `/heed` or `/heed raw` | Transcribes any new files sitting in `audio/` |
| `/heed ok [pdf\|md\|html]` | Transcribes, then writes a structured document (pdf by default) |

Folders (created under the working folder you pick at `init`, default `~/voices`):
```
audio/   your input recordings (any common format)
text/    raw transcripts (.txt)
result/  structured output (pdf/md/html)
```

## How it works

`SKILL.md` is a thin wrapper around a self-contained Python CLI
(`scripts/heed.py`) that also runs standalone, with no AI agent involved,
if you just want a transcription tool:

```bash
python3 scripts/heed.py env-check
python3 scripts/heed.py init --workdir ~/voices
python3 scripts/heed.py scan --stage raw
python3 scripts/heed.py transcribe
```

The CLI handles everything deterministic: it bootstraps its own isolated
environment at `~/.heed/venv` (never touches your system Python or any
other virtualenv), scans `audio/`/`text/`/`result/` for what's new, runs the
transcription model, and renders markdown to pdf/md/html. It never decides
*how* to structure a transcript into something readable — that's a judgment
call the agent makes per-recording.

## Requirements

- Python 3.9+ — if it's missing, the skill offers to install it for you
  (with your explicit go-ahead) or points you to
  [python.org](https://python.org/downloads).
- ~500MB free disk for the default `small` Whisper model, downloaded once on
  first transcription (needs internet for that one time only — everything
  after runs fully offline).

## Config

```bash
python3 scripts/heed.py config
python3 scripts/heed.py config --set model_size=medium   # tiny/base/small/medium/large
python3 scripts/heed.py config --set language=en          # default: autodetect
python3 scripts/heed.py config --set result_format=md     # pdf/md/html
```

## Privacy

The CLI makes no cloud calls with your audio or transcripts: no API keys, no
telemetry. `/heed ok` is different. Your AI agent reads the transcript to
structure it, so the text goes to whichever model that agent uses. For
sensitive recordings, stop at `/heed raw`.

Untrusted markdown produced from a transcript is
sanitized and rendered with all external resource loading blocked, so a
crafted recording can't smuggle a local-file read or network beacon into a
generated document.

## License

MIT — see [LICENSE](LICENSE). The bundled DejaVu fonts have their own
[license](scripts/assets/fonts/LICENSE_DEJAVU.txt).
