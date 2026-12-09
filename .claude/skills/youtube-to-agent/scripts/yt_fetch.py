#!/usr/bin/env python3
"""Fetch YouTube channel listings and timestamped transcripts for the
youtube-to-agent skill.

Needs only the Python standard library plus the `yt-dlp` command
(`pip install yt-dlp`). Subcommands:

  list <channel-url> [--min-minutes N] [--limit N] [--sort views|recent]
      Print one JSON object per long video: id, title, url, minutes, views, date.

  transcript <video-url-or-id> [--out DIR] [--lang en]
      Download captions (manual first, auto-generated as fallback) and write
      DIR/<id>.md: a header with title/channel/url, then paragraphs that start
      with a clickable [mm:ss] timestamp link.

  vtt2md <file.vtt> [--id ID] [--title T]
      Convert a local .vtt file the same way (offline / testing).
"""
from __future__ import annotations

import argparse
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

PARAGRAPH_SECONDS = 30

TS_RE = re.compile(
    r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})\s+-->\s+(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})"
)
TAG_RE = re.compile(r"<[^>]+>")


def die(msg: str, code: int = 1) -> None:
    print(f"yt_fetch: {msg}", file=sys.stderr)
    sys.exit(code)


def need_ytdlp() -> str:
    exe = shutil.which("yt-dlp")
    if not exe:
        die("yt-dlp not found. Install it with: pip install yt-dlp")
    return exe


def video_id(ref: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})", ref)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", ref):
        return ref
    die(f"cannot find a video id in {ref!r}")
    return ""


def fmt_ts(sec: int) -> str:
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


# ---------------------------------------------------------------- VTT parsing

def parse_vtt(text: str) -> list[tuple[int, str]]:
    """Return [(start_seconds, line)] with YouTube's rolling duplicates removed."""
    out: list[tuple[int, str]] = []
    last = ""
    start = None
    for raw in text.splitlines():
        line = raw.strip()
        m = TS_RE.search(line)
        if m:
            h, mi, s = m.group(1), m.group(2), m.group(3)
            start = int(h or 0) * 3600 + int(mi) * 60 + int(s)
            continue
        if start is None or not line or line.startswith(("NOTE", "STYLE", "Kind:", "Language:")):
            continue
        if line.isdigit():  # SRT-style cue number
            continue
        clean = html.unescape(TAG_RE.sub("", line)).strip()
        clean = re.sub(r"\s+", " ", clean)
        if not clean or clean == last:
            continue
        # Auto-captions repeat the previous line as the first line of the next cue.
        if out and clean == out[-1][1]:
            continue
        out.append((start, clean))
        last = clean
    return out


def to_paragraphs(lines: list[tuple[int, str]], vid: str | None) -> list[str]:
    paras: list[str] = []
    cur_start, cur_words = None, []
    for start, text in lines:
        if cur_start is None:
            cur_start = start
        elif start - cur_start >= PARAGRAPH_SECONDS:
            paras.append(_para(cur_start, cur_words, vid))
            cur_start, cur_words = start, []
        cur_words.append(text)
    if cur_words:
        paras.append(_para(cur_start, cur_words, vid))
    return paras


def _para(start: int, words: list[str], vid: str | None) -> str:
    ts = fmt_ts(start)
    stamp = f"[{ts}](https://youtu.be/{vid}?t={start})" if vid else f"[{ts}]"
    return f"{stamp} {' '.join(words)}"


def render_md(lines, vid, title, channel="", url="") -> str:
    head = [f"# {title or vid or 'Transcript'}", ""]
    if channel:
        head.append(f"- Channel: {channel}")
    if vid:
        head.append(f"- Video id: {vid}")
    head.append(f"- URL: {url or (f'https://www.youtube.com/watch?v={vid}' if vid else 'n/a')}")
    head += ["", "## Transcript", "", ""]
    return "\n".join(head) + "\n\n".join(to_paragraphs(lines, vid)) + "\n"


# ---------------------------------------------------------------- commands

def cmd_list(a) -> None:
    exe = need_ytdlp()
    url = a.channel.rstrip("/")
    if "youtube.com" not in url and not url.startswith("http"):
        url = f"https://www.youtube.com/{url if url.startswith('@') else '@' + url}"
    if not re.search(r"/(videos|streams|shorts|playlist)", url):
        url += "/videos"
    if a.sort == "views":
        url += "?view=0&sort=p"
    p = subprocess.run([exe, "--flat-playlist", "-J", url], capture_output=True, text=True)
    if p.returncode != 0:
        die(p.stderr.strip() or "yt-dlp failed")
    data = json.loads(p.stdout)
    rows = []
    for e in data.get("entries") or []:
        dur = e.get("duration") or 0
        if dur and dur < a.min_minutes * 60:
            continue
        rows.append({
            "id": e.get("id"),
            "title": e.get("title"),
            "url": f"https://www.youtube.com/watch?v={e.get('id')}",
            "minutes": round(dur / 60, 1) if dur else None,
            "views": e.get("view_count"),
            "date": e.get("upload_date"),
        })
    if a.sort == "views":
        rows.sort(key=lambda r: r["views"] or 0, reverse=True)
    for r in rows[: a.limit]:
        print(json.dumps(r, ensure_ascii=False))


def cmd_transcript(a) -> None:
    exe = need_ytdlp()
    vid = video_id(a.video)
    url = f"https://www.youtube.com/watch?v={vid}"
    os.makedirs(a.out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        meta = subprocess.run(
            [exe, "--skip-download", "--print", "%(title)s\t%(channel)s", url],
            capture_output=True, text=True,
        )
        title, channel = (meta.stdout.strip().split("\t") + ["", ""])[:2] if meta.returncode == 0 else (vid, "")
        for flag in ("--write-subs", "--write-auto-subs"):
            subprocess.run(
                [exe, "--skip-download", flag, "--sub-langs", f"{a.lang}.*,{a.lang}",
                 "--sub-format", "vtt", "-o", os.path.join(tmp, "%(id)s.%(ext)s"), url],
                capture_output=True, text=True,
            )
            files = sorted(glob.glob(os.path.join(tmp, "*.vtt")))
            if files:
                break
        else:
            die(f"no '{a.lang}' captions for {vid} (try --lang, or use a transcript connector)", 2)
        with open(files[0], encoding="utf-8") as fh:
            lines = parse_vtt(fh.read())
    path = os.path.join(a.out, f"{vid}.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render_md(lines, vid, title, channel, url))
    print(path)


def cmd_vtt2md(a) -> None:
    with open(a.file, encoding="utf-8") as fh:
        lines = parse_vtt(fh.read())
    sys.stdout.write(render_md(lines, a.id, a.title))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list")
    p.add_argument("channel")
    p.add_argument("--min-minutes", type=float, default=8)
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--sort", choices=["views", "recent"], default="views")
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("transcript")
    p.add_argument("video")
    p.add_argument("--out", default=".")
    p.add_argument("--lang", default="en")
    p.set_defaults(fn=cmd_transcript)

    p = sub.add_parser("vtt2md")
    p.add_argument("file")
    p.add_argument("--id")
    p.add_argument("--title", default="")
    p.set_defaults(fn=cmd_vtt2md)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
