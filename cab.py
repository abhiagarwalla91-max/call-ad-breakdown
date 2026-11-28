#!/usr/bin/env python3
"""call-ad-breakdown: paste a YouTube ad link, get the ad back as a vertical breakdown video.

  python3 cab.py <youtube link or id>     fetch, transcript, beats, render: the whole thing
  python3 cab.py fetch <link or id>       download the ad, its captions and a contact sheet into ads/<id>/
  python3 cab.py render <spec.json>       draw a spec's beats on its ad
  python3 cab.py sheet <id> [seconds]     a contact sheet of frames, stamped with their time
  python3 cab.py steal <steal.json>       the ad's opening, then the same opening in other verticals
  python3 cab.py montage <out.mp4> ID:start:secs [ID:start:secs ...]
  python3 cab.py doctor                   check ffmpeg, yt-dlp, Pillow and fonts

Everything lands in ads/<id>/ next to this file (set CAB_ADS_DIR to put it elsewhere).
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ADS = os.environ.get("CAB_ADS_DIR") or os.path.join(ROOT, "ads")


def need_pillow():
    """Use the repo's .venv when the python that ran us lacks Pillow (so plain `python3 cab.py` just works)."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        venv = os.path.join(ROOT, ".venv", "Scripts" if os.name == "nt" else "bin", "python")
        if os.path.exists(venv) and os.path.realpath(sys.executable) != os.path.realpath(venv):
            os.execv(venv, [venv, os.path.abspath(__file__), *sys.argv[1:]])
        sys.exit("Pillow is missing. Set up once (README, 'Install'):\n"
                 "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt")


def fetch_all(target):
    from cabtools import captions, fetch, sheet
    from cabtools.common import probe
    print(f"Fetching {target} ...", flush=True)
    vid, folder, meta = fetch.fetch(target, ADS)
    w, h, dur, _ = probe(os.path.join(folder, f"{vid}.mp4"))
    meta.setdefault("duration", round(dur, 2))
    t = captions.transcript(folder, vid, meta)
    sheet.sheet(os.path.join(folder, f"{vid}.mp4"), os.path.join(folder, "sheet.jpg"))
    print(f"  ad:         {rel(os.path.join(folder, vid + '.mp4'))} ({w}x{h}, {dur:.1f} s, "
          f"{meta.get('view_count') or '?'} views)")
    print(f"  transcript: {rel(t) if t else 'none (YouTube has no captions for this ad)'}")
    print(f"  sheet:      {rel(os.path.join(folder, 'sheet.jpg'))}")
    return vid, folder, meta, dur


def rel(p):
    try:
        return os.path.relpath(p)
    except ValueError:
        return p


def render(spec_path):
    from cabtools import breakdown
    out, strip, warn = breakdown.render(spec_path)
    for w in warn:
        print(f"  check: {w}")
    print(f"  breakdown:  {rel(out)} ({os.path.getsize(out) / 1e6:.1f} MB)")
    print(f"  strip:      {rel(strip)} (one frame per beat: check the labels)")
    return out


def whole(target):
    from cabtools import fetch as f
    from cabtools import write
    vid, folder, meta, dur = fetch_all(target)
    spec_path = os.path.join(folder, "spec.json")
    example = os.path.join(ROOT, "examples", f"{f.video_id(target)}.json")
    if os.path.exists(spec_path):
        print(f"  spec:       {rel(spec_path)} (yours, kept)")
    elif os.path.exists(example):
        shutil.copy(example, spec_path)
        print(f"  spec:       the example in {rel(example)}")
    else:
        spec = write.with_claude(folder, vid, dur)
        how = "written by Claude"
        if spec is None:
            spec, how = write.draft(folder, vid, meta, dur), "a DRAFT from the captions"
        json.dump(spec, open(spec_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print(f"  spec:       {rel(spec_path)} ({how})")
    print("Rendering ...", flush=True)
    render(spec_path)
    if json.load(open(spec_path, encoding="utf-8")).get("draft"):
        print(f"\nThis is a draft: the labels are placeholders. Write the beats (prompts/beats.md), then:\n"
              f"  python3 cab.py render {rel(spec_path)}\n"
              f"Or open Claude Code in this folder and run: /call-ad-breakdown {vid}")


def doctor():
    from cabtools.common import find_tool, font_file
    ok = True
    for t in ("ffmpeg", "ffprobe", "yt-dlp"):
        p = find_tool(t)
        ver = ""
        if p and t == "yt-dlp":
            ver = subprocess.run([p, "--version"], capture_output=True, text=True).stdout.strip()
            ver = f"  (version {ver}: if downloads fail, update it)"
        print(f"  {t:8} {p or 'MISSING'}{ver}")
        ok &= bool(p)
    for k in ("bold", "regular", "mono"):
        print(f"  font {k:8} {font_file(k)}")
    print(f"  claude   {shutil.which('claude') or 'not installed (optional: writes the beats for you)'}")
    print("All set." if ok else "Install what's missing (README, 'Install').")


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    need_pillow()
    cmd, args = argv[0], argv[1:]
    if cmd == "fetch" and args:
        vid, folder, meta, dur = fetch_all(args[0])
        print(f"\nNext: write {rel(os.path.join(folder, 'spec.json'))} (prompts/beats.md), then "
              f"python3 cab.py render {rel(os.path.join(folder, 'spec.json'))}")
    elif cmd == "render" and args:
        render(args[0])
    elif cmd == "sheet" and args:
        from cabtools import fetch, sheet
        vid = fetch.video_id(args[0])
        src = os.path.join(ADS, vid, f"{vid}.mp4")
        print(rel(sheet.sheet(src, os.path.join(ADS, vid, "sheet.jpg"), float(args[1]) if len(args) > 1 else None)))
    elif cmd == "steal" and args:
        from cabtools import steal
        out, png = steal.render(args[0])
        print(f"  video: {rel(out)}\n  card:  {rel(png)}")
    elif cmd == "montage" and len(args) >= 2:
        from cabtools import fetch, montage
        def find(v):
            p = os.path.join(ADS, v, f"{v}.mp4")
            return p if os.path.exists(p) else os.path.join(fetch.fetch(v, ADS)[1], f"{v}.mp4")
        out, secs = montage.montage(os.path.abspath(args[0]), args[1:], find)
        print(f"  {rel(out)} ({secs:.1f} s)")
    elif cmd == "doctor":
        doctor()
    elif len(argv) == 1:
        whole(argv[0])
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    sys.path.insert(0, ROOT)
    main(sys.argv[1:])
