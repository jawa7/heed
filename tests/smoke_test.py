#!/usr/bin/env python3
"""End-to-end smoke test for the heed CLI.

Exercises the full pipeline for real: venv bootstrap, faster-whisper
install + inference (tiny model, for CI speed), and render to md/html/pdf.
Run: python tests/smoke_test.py
Exits non-zero (and prints the failing command's output) on any failure.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "scripts" / "heed.py"
FIXTURE = ROOT / "tests" / "fixtures" / "sample.wav"


def run(*args, expect_ok=True):
    result = subprocess.run(
        [sys.executable, str(CLI), *args], capture_output=True, text=True
    )
    if not result.stdout.strip():
        raise SystemExit(f"heed {' '.join(args)} printed nothing:\n{result.stderr}")
    out = json.loads(result.stdout.strip().splitlines()[-1])
    if expect_ok and result.returncode != 0:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(f"heed {' '.join(args)} failed with exit {result.returncode}")
    if not expect_ok and result.returncode == 0:
        raise SystemExit(f"heed {' '.join(args)} was expected to fail but exited 0: {out}")
    return out


def main():
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp) / "voices"
        (workdir / "audio").mkdir(parents=True)
        shutil.copy(FIXTURE, workdir / "audio" / "sample.wav")

        print("== env-check (bootstraps venv on first run) ==")
        run("env-check")

        print("== init ==")
        out = run("init", "--workdir", str(workdir))
        assert out["ok"], out

        print("== tiny model for CI speed ==")
        run("config", "--set", "model_size=tiny")

        print("== scan raw: expect sample pending ==")
        out = run("scan", "--stage", "raw")
        assert out["pending"] == ["sample"], out

        print("== transcribe ==")
        out = run("transcribe")
        assert len(out["done"]) == 1, out
        text_file = workdir / "text" / "sample.txt"
        assert text_file.exists() and text_file.stat().st_size > 0, "empty transcript"

        print("== scan raw again: expect nothing pending ==")
        out = run("scan", "--stage", "raw")
        assert out["pending"] == [], out

        print("== re-record over the same filename: expect pending again ==")
        time.sleep(1.1)  # ensure a strictly newer mtime than the existing transcript
        shutil.copy(FIXTURE, workdir / "audio" / "sample.wav")
        out = run("scan", "--stage", "raw")
        assert out["pending"] == ["sample"], out
        run("transcribe")  # bring it back to "nothing pending" for the next checks

        print("== colliding stems (sample.wav + sample.mp3): expect a loud error ==")
        shutil.copy(FIXTURE, workdir / "audio" / "sample.mp3")
        out = run("scan", "--stage", "raw", expect_ok=False)
        assert "collisions" in out and "sample" in out["collisions"], out
        (workdir / "audio" / "sample.mp3").unlink()

        print("== render md/html/pdf ==")
        md_input = Path(tmp) / "structured.md"
        md_input.write_text(
            "# Test\n\n## Section\nHello.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n",
            encoding="utf-8",
        )
        for fmt, ext in (("md", "md"), ("html", "html"), ("pdf", "pdf")):
            out_path = workdir / "result" / f"sample.{ext}"
            out = run("render", "--input", str(md_input), "--output", str(out_path), "--format", fmt)
            rendered = Path(out["output"])
            assert rendered.exists() and rendered.stat().st_size > 0, f"empty {fmt} output"

        print("== render sanitizes a hostile local-file-read attempt (html) ==")
        hostile_input = Path(tmp) / "hostile.md"
        hostile_input.write_text(
            '<img src="file:///etc/hostname">'
            '<img src="/etc/hostname">'  # schemeless absolute path — the bypass nh3's own
            # scheme filtering alone would miss; SAFE_HTML_TAGS must strip <img> outright.
            '<script>window.x=1</script>\n\nSafe text.\n',
            encoding="utf-8",
        )
        html_out = workdir / "result" / "hostile.html"
        run("render", "--input", str(hostile_input), "--output", str(html_out), "--format", "html")
        html_content = html_out.read_text(encoding="utf-8")
        assert "<script" not in html_content, "script tag survived sanitization"
        assert "<img" not in html_content, "img tag survived sanitization"
        assert "/etc/hostname" not in html_content, "local path survived sanitization"
        assert "Safe text." in html_content, "sanitization dropped legitimate content"

        print("== render sanitizes the same hostile input (pdf) ==")
        # If SAFE_HTML_TAGS ever regressed and let <img> through, this would
        # crash (link_callback now raises instead of silently no-op'ing) —
        # a clean exit here is itself the assertion that nothing reached
        # xhtml2pdf's resource resolver.
        pdf_out = workdir / "result" / "hostile.pdf"
        out = run("render", "--input", str(hostile_input), "--output", str(pdf_out), "--format", "pdf")
        assert Path(out["output"]).stat().st_size > 0, "empty pdf output"

        print("ALL OK")


if __name__ == "__main__":
    main()
