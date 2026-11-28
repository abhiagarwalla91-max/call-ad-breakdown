"""Turn YouTube's caption file (.vtt) into a clean, timestamped transcript.

YouTube's automatic captions repeat each line two or three times as they scroll, with
word timings inside. This keeps each spoken line once, stamped with the second it starts.
"""
import glob
import os
import re

TIME = re.compile(r"(\d+):(\d\d):(\d\d)\.(\d\d\d)\s+-->\s+(\d+):(\d\d):(\d\d)\.(\d\d\d)")
TAG = re.compile(r"<[^>]+>")


def pick(folder, vid, lang=None):
    """The caption file to use: the asked-for language, else English, else Spanish, else any."""
    files = sorted(glob.glob(os.path.join(folder, f"{vid}*.vtt")))
    if not files:
        return None

    def code(f):
        return os.path.basename(f)[len(vid) + 1:-4]  # "en", "en-orig", "es"...

    order = [lang] if lang else []
    order += ["en", "en-orig", "en-US", "en-GB", "es", "es-orig"]
    for want in order:
        for f in files:
            if code(f) == want:
                return f
    return files[0]


def lines(vtt):
    """[(start_seconds, text), ...] with the scrolling repeats removed."""
    out, recent = [], []
    block = []
    for raw in open(vtt, encoding="utf-8").read().splitlines() + [""]:
        if raw.rstrip("\r") != "":  # YouTube puts lines of one space inside a cue: not a break
            block.append(raw)
            continue
        i = next((k for k, b in enumerate(block) if TIME.search(b)), None)
        if i is not None:
            g = list(map(int, TIME.search(block[i]).groups()))
            start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
            end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
            text = [TAG.sub("", b).strip() for b in block[i + 1:]]
            if end - start > 0.05:  # skip YouTube's 10 ms "hold" cues
                for t in text:
                    t = re.sub(r"\s+", " ", t.replace("&amp;", "&").replace("&gt;", ">").replace("&lt;", "<")).strip()
                    if t and t not in recent:
                        out.append((start, t))
                        recent = (recent + [t])[-3:]
        block = []
    return out


def stamp(s):
    return f"{int(s // 60):02d}:{s % 60:04.1f}"


def transcript(folder, vid, meta, lang=None):
    """Writes ads/<id>/transcript.txt and returns its path, or None when there are no captions."""
    vtt = pick(folder, vid, lang)
    path = os.path.join(folder, "transcript.txt")
    head = [f"# {vid}  {meta.get('title') or ''}".rstrip(),
            f"# channel: {meta.get('channel') or '?'}  views: {meta.get('view_count') or '?'}  "
            f"length: {meta.get('duration') or '?'} s  size: {meta.get('width')}x{meta.get('height')}"]
    if not vtt:
        open(path, "w", encoding="utf-8").write("\n".join(head + ["# no captions: YouTube has none for this ad.",
                                                                 "# Watch it and write what is said by hand."]) + "\n")
        return None
    rows = lines(vtt)
    head.append(f"# captions: {os.path.basename(vtt)} (YouTube's automatic captions can mishear words)")
    open(path, "w", encoding="utf-8").write("\n".join(head + [f"[{stamp(t)}] {x}" for t, x in rows]) + "\n")
    return path


def parse_transcript(path):
    rows = []
    for l in open(path, encoding="utf-8"):
        m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\] (.*)", l.strip())
        if m:
            rows.append((int(m.group(1)) * 60 + float(m.group(2)), m.group(3)))
    return rows
