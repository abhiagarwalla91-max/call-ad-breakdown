"""Download a YouTube ad and its captions with yt-dlp, into ads/<id>/.

YouTube sometimes answers with HTTP 429 (too many requests) or serves a file without sound.
So each attempt tries three YouTube player clients, checks the file has sound, and waits
before the next attempt. Captions are fetched separately and never block the video.
"""
import glob
import json
import os
import re
import subprocess
import time

from .common import die, probe, tool

ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
CLIENTS = [None, "mweb", "web_embedded"]
WAITS = [60, 180, 600]  # seconds between attempts


def video_id(s):
    """Accepts a bare id or any usual YouTube link (watch, youtu.be, shorts, embed, live)."""
    s = s.strip()
    if ID.match(s):
        return s
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", s)
    if not m:
        die(f"can't find a YouTube video id in {s!r}")
    return m.group(1)


def _yt(args, timeout):
    try:
        return subprocess.run([tool("yt-dlp"), "--no-update", "--no-playlist", *args],
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, "", "timed out")


def _meta(vid, folder):
    """A small meta.json from yt-dlp's info file: title, channel, views, length, size."""
    info = os.path.join(folder, f"{vid}.info.json")
    if not os.path.exists(info):
        return {}
    d = json.load(open(info, encoding="utf-8"))
    keep = {k: d.get(k) for k in ("id", "title", "channel", "view_count", "duration", "upload_date",
                                  "width", "height", "language", "webpage_url")}
    json.dump(keep, open(os.path.join(folder, "meta.json"), "w", encoding="utf-8"), indent=1)
    return keep


def captions(vid, folder, langs):
    if glob.glob(os.path.join(folder, f"{vid}*.vtt")):
        return
    _yt(["-q", "--skip-download", "--write-auto-subs", "--write-subs", "--sub-langs", langs, "--sub-format", "vtt",
         "-o", os.path.join(folder, f"{vid}.%(ext)s"), f"https://www.youtube.com/watch?v={vid}"], 120)


def fetch(target, ads_dir, langs="en.*,en,es.*,es", attempts=4):
    vid = video_id(target)
    folder = os.path.join(ads_dir, vid)
    os.makedirs(folder, exist_ok=True)
    mp4 = os.path.join(folder, f"{vid}.mp4")
    last_err = ""
    for attempt in range(attempts):
        if os.path.exists(mp4) and os.path.getsize(mp4) > 0:
            break
        for client in CLIENTS:
            extra = ["--extractor-args", f"youtube:player_client={client}"] if client else []
            r = _yt(["-q", *extra, "-f", "bv*[height<=1080]+ba/b", "--merge-output-format", "mp4", "--write-info-json",
                     "-o", os.path.join(folder, f"{vid}.%(ext)s"), f"https://www.youtube.com/watch?v={vid}"], 300)
            if os.path.exists(mp4) and os.path.getsize(mp4) > 0:
                if probe(mp4)[3]:
                    break
                os.remove(mp4)  # no sound: try the next client
                last_err = "the file came without sound"
            else:
                last_err = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["unknown error"]
                last_err = last_err[0]
                if "Private video" in last_err or "unavailable" in last_err.lower():
                    die(f"{vid}: {last_err}")
        if os.path.exists(mp4):
            break
        if attempt < attempts - 1:
            wait = WAITS[min(attempt, len(WAITS) - 1)]
            print(f"  YouTube said no ({last_err}). Waiting {wait} s, then trying again "
                  f"({attempt + 2} of {attempts}).", flush=True)
            time.sleep(wait)
    if not os.path.exists(mp4):
        die(f"{vid}: download failed after {attempts} attempts. Last error: {last_err}\n"
            "If it says 429, YouTube is rate limiting you: wait an hour, or update yt-dlp.")
    captions(vid, folder, langs)
    return vid, folder, _meta(vid, folder)
