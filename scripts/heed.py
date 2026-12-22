#!/usr/bin/env python3
"""heed — local audio transcription CLI.

Deterministic layer for the `heed` skill. Bootstraps its own isolated venv
on first run (never touches the caller's Python setup), installs
faster-whisper/xhtml2pdf/markdown/nh3 there, then re-execs itself inside it.

Does NOT do any "understanding" of the transcript — that's left to whatever
agent is driving this (see SKILL.md). This script only: sets up the
environment, scans folders for pending work, runs the whisper model, and
renders a markdown file to pdf/md/html.
"""
import json
import platform
import subprocess
import sys
import venv
from pathlib import Path

HOME = Path.home()
HEED_HOME = HOME / ".heed"
VENV_DIR = HEED_HOME / "venv"
CONFIG_PATH = HEED_HOME / "config.json"
FONTS_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
FONT_REGULAR = FONTS_DIR / "DejaVuSans.ttf"
FONT_BOLD = FONTS_DIR / "DejaVuSans-Bold.ttf"

# ponytail: exact pins, not hash-pinned — a full hash lockfile needs a
# pip-compile/uv workflow this solo project doesn't otherwise have. Upgrade
# to `pip install --require-hashes` + a lockfile if supply-chain risk grows.
DEPENDENCIES = [
    "faster-whisper==1.2.1",
    "xhtml2pdf==0.2.17",
    "markdown==3.10.2",
    "nh3==0.3.6",
]

DEFAULT_CONFIG = {
    "workdir": None,
    "language": None,       # None = autodetect
    "model_size": "small",  # tiny / base / small / medium / large
    "result_format": "pdf",  # pdf / md / html
}

AUDIO_EXTS = {".aac", ".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".mp4", ".opus"}

CSS = """
<style>
@font-face { font-family: "DejaVuSans"; src: url("__FONT_REGULAR__"); }
@font-face { font-family: "DejaVuSans"; font-weight: bold; src: url("__FONT_BOLD__"); }
body { font-family: DejaVuSans, Helvetica, Arial, sans-serif; font-size: 11pt; line-height: 1.4; }
h1 { font-size: 20pt; margin-top: 0; }
h2 { font-size: 15pt; margin-top: 18pt; border-bottom: 1px solid #999; }
h3 { font-size: 12.5pt; margin-top: 12pt; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0; }
th, td { border: 1px solid #999; padding: 4pt 6pt; text-align: left; }
blockquote { background: #f2f2f2; border-left: 3px solid #666; margin: 8pt 0; padding: 6pt 10pt; }
</style>
""".replace("__FONT_REGULAR__", str(FONT_REGULAR)).replace("__FONT_BOLD__", str(FONT_BOLD))


def venv_python() -> Path:
    if platform.system() == "Windows":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python3"


def in_target_venv() -> bool:
    try:
        # sys.prefix, not sys.executable: the venv's python3 is a symlink to the
        # system one, so resolved executables match even outside the venv
        return Path(sys.prefix).resolve() == VENV_DIR.resolve()
    except (FileNotFoundError, OSError):
        return False


def bootstrap_and_reexec():
    """Ensure ~/.heed/venv exists with deps installed, then re-run this
    script inside it. No-op if we're already running inside that venv.
    Uses subprocess+exit rather than os.execv — execv's Windows emulation
    (spawn+wait) is a known source of surprises for interactive stdin/stdout,
    plain subprocess is predictable on all three platforms.
    """
    if in_target_venv():
        return
    vp = venv_python()
    if not vp.exists():
        HEED_HOME.mkdir(parents=True, exist_ok=True)
        print("Setting up local environment in ~/.heed/venv ...", file=sys.stderr)
        venv.EnvBuilder(with_pip=True).create(VENV_DIR)
    check = subprocess.run(
        [str(vp), "-c", "import faster_whisper, xhtml2pdf, markdown, nh3"],
        capture_output=True,
    )
    if check.returncode != 0:
        print("Installing dependencies (faster-whisper, xhtml2pdf, markdown, nh3)...", file=sys.stderr)
        subprocess.run([str(vp), "-m", "pip", "install", "-q", "--upgrade", "pip"], check=True)
        subprocess.run([str(vp), "-m", "pip", "install", "-q", *DEPENDENCIES], check=True)
    result = subprocess.run([str(vp), str(Path(__file__).resolve()), *sys.argv[1:]])
    sys.exit(result.returncode)


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    return cfg


def save_config(cfg: dict):
    HEED_HOME.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def workdir_paths(cfg: dict):
    wd = Path(cfg["workdir"]).expanduser()
    return wd, wd / "audio", wd / "text", wd / "result"


def workdir_missing_paths(cfg: dict) -> list[str]:
    """Which of workdir/audio/text/result don't exist on disk, if any.

    A configured workdir can go stale (leftover temp path, manually deleted
    folder, moved drive) without the config ever noticing — scan would
    otherwise treat the missing folder as merely empty, reporting "nothing
    to transcribe" as if that were a normal, healthy state.
    """
    if not cfg["workdir"]:
        return []
    return [str(p) for p in workdir_paths(cfg) if not p.exists()]


def _stem_set_or_exit(folder: Path, exts=None) -> dict:
    """Map stem -> file for files in folder (optionally filtered by extension).

    Two files sharing a stem (e.g. meeting.wav and meeting.mp3) are
    ambiguous — silently keeping one and dropping the other means a file is
    never processed with no indication why. Fail loudly instead of guessing.
    """
    out = {}
    names_by_stem = {}
    if not folder.exists():
        return out
    for f in sorted(folder.iterdir()):
        if not f.is_file() or f.name.startswith("."):
            continue
        if exts is not None and f.suffix.lower() not in exts:
            continue
        names_by_stem.setdefault(f.stem, []).append(f.name)
        out.setdefault(f.stem, f)
    collisions = {stem: names for stem, names in names_by_stem.items() if len(names) > 1}
    if collisions:
        print(json.dumps({
            "error": f"ambiguous files with the same name in {folder} — rename one of each pair",
            "collisions": collisions,
        }))
        sys.exit(1)
    return out


# ---- subcommands ----

def cmd_env_check(_args):
    cfg = load_config()
    print(json.dumps({
        "venv_ready": True,  # got this far => we're inside it
        "config_exists": CONFIG_PATH.exists(),
        "workdir": cfg["workdir"],
        "workdir_missing_paths": workdir_missing_paths(cfg),
    }))


def cmd_init(args):
    cfg = load_config()
    if args.workdir:
        cfg["workdir"] = str(Path(args.workdir).expanduser())
    if not cfg["workdir"]:
        print(json.dumps({"error": "workdir not set — pass --workdir"}))
        sys.exit(1)
    wd, audio, text, result = workdir_paths(cfg)
    for p in (wd, audio, text, result):
        p.mkdir(parents=True, exist_ok=True)
    save_config(cfg)
    print(json.dumps({"ok": True, "workdir": str(wd)}))


def cmd_scan(args):
    cfg = load_config()
    missing = workdir_missing_paths(cfg)
    if missing:
        print(json.dumps({
            "error": "workdir is missing or incomplete on disk",
            "workdir_missing_paths": missing,
        }))
        sys.exit(1)
    wd, audio, text, result = workdir_paths(cfg)
    if args.stage == "raw":
        src = _stem_set_or_exit(audio, AUDIO_EXTS)
        dst = _stem_set_or_exit(text)
    else:
        src = _stem_set_or_exit(text, {".txt"})
        dst = _stem_set_or_exit(result)
    # A stem present on both sides is only "done", not "pending", if the
    # source file is no older than its output — otherwise a re-recording
    # saved over the same filename would silently never get reprocessed.
    pending = sorted(
        stem for stem, f in src.items()
        if stem not in dst or f.stat().st_mtime > dst[stem].stat().st_mtime
    )
    print(json.dumps({"pending": pending}))


def cmd_transcribe(args):
    from faster_whisper import WhisperModel

    cfg = load_config()
    wd, audio, text, result = workdir_paths(cfg)
    audio_by_stem = _stem_set_or_exit(audio, AUDIO_EXTS)
    targets = args.files if args.files else list(audio_by_stem.keys())
    model = WhisperModel(cfg["model_size"], device="cpu", compute_type="int8")
    done = []
    for stem in targets:
        f = audio_by_stem.get(stem)
        if not f:
            continue
        segments, info = model.transcribe(
            str(f), language=cfg["language"], beam_size=5, vad_filter=True,
        )
        lines = [seg.text.strip() for seg in segments]
        out = text / f"{stem}.txt"
        out.write_text("\n".join(lines), encoding="utf-8")
        done.append({"stem": stem, "output": str(out), "language": info.language})
    print(json.dumps({"done": done}))


# Structural tags a transcript-derived document actually needs. Deliberately
# excludes img/link/style/iframe/object/embed/script/a — anything that could
# make xhtml2pdf fetch a resource (local file or network) is not on this
# list, so the exclusion holds regardless of URL scheme (nh3's own scheme
# filtering only strips schemes like "file:", not schemeless absolute paths
# like "/etc/passwd" — an allowlist of tags closes that gap outright).
SAFE_HTML_TAGS = {
    "h1", "h2", "h3", "p", "ul", "ol", "li", "table", "thead", "tbody",
    "tr", "th", "td", "blockquote", "strong", "em", "b", "i", "code", "pre",
    "br", "hr",
}


_ALLOWED_FONT_URIS = {str(FONT_REGULAR), str(FONT_BOLD)}


def _block_external_resources(uri, rel):
    """xhtml2pdf link_callback — refuse to resolve any resource except our
    own bundled fonts (needed for the @font-face rules in CSS, which is how
    xhtml2pdf's own font-family resolution works — registering fonts
    straight into reportlab's global registry is not enough, since
    xhtml2pdf keeps a separate fontList populated only via @font-face/
    loadFont).

    Defense in depth for everything else: SAFE_HTML_TAGS already strips
    every tag capable of triggering a resource fetch from transcript
    content, so this should never see anything but our two font URIs. If it
    does, something got past sanitization — raise rather than return None.
    xhtml2pdf only treats a *truthy* callback return as an override
    (`if callback and (new := callback(...)): self.uri = new`), so quietly
    returning None here would have been a no-op, letting the original,
    untrusted URI resolve exactly as if no callback had been passed at all.
    """
    if uri in _ALLOWED_FONT_URIS:
        return uri
    raise RuntimeError(f"heed: refusing to resolve external resource {uri!r}")


def cmd_render(args):
    cfg = load_config()
    md_text = Path(args.input).read_text(encoding="utf-8")
    fmt = args.format or cfg["result_format"]
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "md":
        out_path.write_text(md_text, encoding="utf-8")
    elif fmt in ("html", "pdf"):
        import markdown as md
        import nh3
        html_body = nh3.clean(md.markdown(md_text, extensions=["tables"]), tags=SAFE_HTML_TAGS)
        html = f"<html><head>{CSS}</head><body>{html_body}</body></html>"
        if fmt == "html":
            out_path.write_text(html, encoding="utf-8")
        else:
            from xhtml2pdf import files, pisa

            # xhtml2pdf copies each font to a temp file it keeps open, and Windows
            # refuses to open such a file twice. Only our own fonts get past the
            # link callback, so hand over their real path.
            files.pisaFileObject.getNamedFile = lambda self: str(self.uri)
            with open(out_path, "wb") as fh:
                pisa.CreatePDF(html, dest=fh, link_callback=_block_external_resources)
    else:
        print(json.dumps({"error": f"unknown format {fmt}"}))
        sys.exit(1)
    print(json.dumps({"ok": True, "output": str(out_path)}))


def cmd_config(args):
    cfg = load_config()
    if args.set:
        key, _, value = args.set.partition("=")
        if key not in cfg:
            print(json.dumps({"error": f"unknown key {key}"}))
            sys.exit(1)
        cfg[key] = value
        save_config(cfg)
    print(json.dumps(cfg))


def main():
    bootstrap_and_reexec()

    import argparse
    parser = argparse.ArgumentParser(prog="heed")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("env-check").set_defaults(func=cmd_env_check)

    p_init = sub.add_parser("init")
    p_init.add_argument("--workdir")
    p_init.set_defaults(func=cmd_init)

    p_scan = sub.add_parser("scan")
    p_scan.add_argument("--stage", choices=["raw", "result"], required=True)
    p_scan.set_defaults(func=cmd_scan)

    p_tr = sub.add_parser("transcribe")
    p_tr.add_argument("--files", nargs="*", default=None)
    p_tr.set_defaults(func=cmd_transcribe)

    p_render = sub.add_parser("render")
    p_render.add_argument("--input", required=True)
    p_render.add_argument("--output", required=True)
    p_render.add_argument("--format", choices=["pdf", "md", "html"], default=None)
    p_render.set_defaults(func=cmd_render)

    p_cfg = sub.add_parser("config")
    p_cfg.add_argument("--set", help="key=value")
    p_cfg.set_defaults(func=cmd_config)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
