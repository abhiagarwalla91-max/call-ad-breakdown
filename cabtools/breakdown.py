"""Draw a spec's beats on the ad: a vertical 1080x1920 breakdown video plus a strip to check the labels.

spec.json (paths are relative to the spec file):
  {"src": "mx_Kp3urxNs.mp4",                  the ad
   "out": "breakdown.mp4",                     the video to write
   "head": "12.5 MILLION VIEWS. HOW A MEDIA BUYER READS IT.",
   "beats": [[0, 8, "1. A COMMAND", "line one", "line two"], ...],
   "cuts": [[0, 22], [41, 54]],                optional: the parts of the ad to keep, in seconds
   "label_top": 1420}                          optional: where the beat labels sit (px from the top),
                                               or a list with one number per beat

Beat times are in the OUTPUT video, after cuts. Labels are drawn as PNGs with Pillow and laid
over the video with ffmpeg's overlay filter, so ffmpeg needs no drawtext (many builds lack it).
"""
import json
import os
import tempfile

from PIL import Image, ImageDraw

from .common import H, W, die, font, probe, run, tool, vertical

MAXW = 880  # text width inside a label, px
YELLOW, WHITE = (255, 214, 10), (255, 255, 255)


def fit(kind, size, text, maxw=MAXW, floor=20):
    f = font(kind, size)
    while f.getlength(text) > maxw and size > floor:
        size -= 2
        f = font(kind, size)
    return f, size


def card(path, lines, top, first=62, rest=46, color=YELLOW):
    """One rounded dark box with the first line in colour and the rest in white. Returns any shrunk lines."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fitted = [fit("bold", first, lines[0])] + [fit("regular", rest, l) for l in lines[1:]]
    fonts = [f for f, _ in fitted]
    small = [l for l, (_, s), want in zip(lines, fitted, [first] + [rest] * len(lines)) if s < want * 0.72]
    hs = [f.getbbox(l)[3] - f.getbbox(l)[1] for f, l in zip(fonts, lines)]
    pad, gap = 34, 20
    h = sum(hs) + gap * (len(lines) - 1) + 2 * pad
    if top + h > H - 20:
        top = H - 20 - h
    d.rounded_rectangle((60, top, W - 60, top + h), 28, fill=(10, 12, 20, 210))
    y = top + pad
    for i, (f, l, hh) in enumerate(zip(fonts, lines, hs)):
        d.text(((W - f.getlength(l)) / 2, y - f.getbbox(l)[1]), l, font=f, fill=color if i == 0 else WHITE)
        y += hh + gap
    im.save(path)
    return small


def check(spec, length):
    """Stop on a spec that can't render; warn on one that will look wrong."""
    for k in ("src", "head", "beats"):
        if k not in spec:
            die(f"spec has no {k!r}")
    warn, end = [], 0
    for i, b in enumerate(spec["beats"]):
        if len(b) < 3 or not all(isinstance(x, (int, float)) for x in b[:2]):
            die(f"beat {i + 1} must look like [start, end, \"LABEL\", \"line\", ...]: {b}")
        if b[1] <= b[0]:
            die(f"beat {i + 1} ends before it starts: {b[:3]}")
        if b[0] > length:
            die(f"beat {i + 1} starts at {b[0]} s but the video is {length:.1f} s long")
        if b[0] < end - 0.01:
            warn.append(f"beat {i + 1} starts before beat {i} ends: two labels on screen at once")
        if len(b) > 5:
            warn.append(f"beat {i + 1} has {len(b) - 2} lines of text; two read best")
        end = b[1]
    return warn


def render(spec_path):
    spec = json.load(open(spec_path, encoding="utf-8"))
    here = os.path.dirname(os.path.abspath(spec_path))
    src = os.path.join(here, spec["src"])
    out = os.path.join(here, spec.get("out", "breakdown.mp4"))
    if not os.path.exists(src):
        die(f"the ad isn't there: {src}\nFetch it first: python3 cab.py fetch <link>")
    w, h, dur, has_audio = probe(src)
    cuts = spec.get("cuts") or [[0, dur]]
    length = sum(min(b, dur) - a for a, b in cuts)
    warn = check(spec, length)
    tmp = tempfile.mkdtemp(prefix="cab-")

    # 1. keep the parts we want, framed as one vertical 1080x1920 clip with sound
    sel = "+".join(f"between(t,{a},{b})" for a, b in cuts)
    audio = (f"[0:a]aselect='{sel}',asetpts=N/SR/TB[a]" if has_audio else
             f"anullsrc=r=44100:cl=stereo,atrim=0:{length}[a]")
    base = os.path.join(tmp, "base.mp4")
    run([tool("ffmpeg"), "-v", "error", "-y", "-i", src, "-filter_complex",
         f"[0:v]select='{sel}',setpts=N/FRAME_RATE/TB,{vertical(w, h)}[v];{audio}",
         "-map", "[v]", "-map", "[a]", "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
         "-c:a", "aac", base])

    # 2. the labels: the headline at the top, one box per beat
    warn += [f"headline shrunk to fit: {l!r}" for l in card(os.path.join(tmp, "head.png"), [spec["head"]], 60,
                                                             first=40, color=WHITE)]
    tops = spec.get("label_top", 1420)
    if not isinstance(tops, list):
        tops = [tops] * len(spec["beats"])
    if len(tops) != len(spec["beats"]):
        die(f"label_top has {len(tops)} numbers for {len(spec['beats'])} beats")
    for i, b in enumerate(spec["beats"]):
        small = card(os.path.join(tmp, f"b{i}.png"), [str(x) for x in b[2:]], int(tops[i]))
        warn += [f"beat {i + 1}: text shrunk to fit, shorten it: {l!r}" for l in small]
    inputs = ["-i", base, "-i", os.path.join(tmp, "head.png")]
    chain, last = "[0:v][1:v]overlay=0:0[v0]", "v0"
    for i, b in enumerate(spec["beats"]):
        inputs += ["-i", os.path.join(tmp, f"b{i}.png")]
        chain += f";[{last}][{i + 2}:v]overlay=0:0:enable='between(t,{b[0]},{b[1]})'[v{i + 1}]"
        last = f"v{i + 1}"
    run([tool("ffmpeg"), "-v", "error", "-y", *inputs, "-filter_complex", chain, "-map", f"[{last}]", "-map", "0:a",
         "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", out])

    # 3. a strip: one frame from the middle of each beat, to check the labels at a glance
    strip = out[:-4] + "-strip.jpg"
    picks = "+".join(f"eq(n\\,{int((b[0] + min(b[1], length)) / 2 * 30)})" for b in spec["beats"])
    run([tool("ffmpeg"), "-v", "error", "-y", "-i", out, "-vf",
         f"select='{picks}',scale=216:-1,tile={len(spec['beats'])}x1", "-frames:v", "1", strip])
    return out, strip, warn
