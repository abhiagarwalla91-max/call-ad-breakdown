"""Steal the opening: the real ad's first seconds, then a card that moves its opening line into other verticals.

steal.json (paths are relative to the spec file):
  {"src": "mx_Kp3urxNs.mp4", "out": "steal.mp4", "card": "steal-card.png",
   "secs": 8, "total": 15,
   "tag": "ONE COMMAND, FOUR VERTICALS",
   "real": "THE REAL AD: 12.5 MILLION VIEWS",
   "line": "Stop letting them increase your rates.",
   "rows": [["MEDICARE", "..."], ["FINAL EXPENSE", "..."], ["HOME INSURANCE", "..."]]}

The card (1080x1350) is saved as its own PNG too, to post as an image.
"""
import json
import os
import tempfile

from PIL import Image, ImageDraw

from .common import H, W, die, font, probe, run, tool, vertical

BG, PANEL, GOLD, GREY, BLUE, TEXT, RULE = "#0E1116", "#1B2028", "#F5B301", "#9AA3B0", "#7AA2FF", "#F3F5F8", "#2A313B"
CW, CH = 1080, 1350


def wrap(text, f, maxw):
    out, cur = [], ""
    for word in text.split():
        t = f"{cur} {word}".strip()
        if f.getlength(t) <= maxw or not cur:
            cur = t
        else:
            out.append(cur)
            cur = word
    return out + ([cur] if cur else [])


def draw_card(spec, path):
    n = len(spec["line"]) + sum(len(v) for _, v in spec["rows"])
    qs, rs = (44, 33) if n < 520 else (38, 29) if n < 700 else (34, 26)
    im = Image.new("RGB", (CW, CH * 2), BG)  # drawn tall, then centred on the card
    d = ImageDraw.Draw(im)
    x, maxw, y = 80, CW - 160, 0
    small = font("bold", 26)

    def caps(text, f, color, x0, y, spacing=3):
        cx = x0
        for ch in text:
            d.text((cx, y), ch, font=f, fill=color)
            cx += f.getlength(ch) + spacing
        return y + f.size + 8

    y = caps(spec.get("tag", "ONE OPENING LINE, FOUR VERTICALS"), small, GREY, x, y) + 26
    # the real ad's line, in a panel with a gold bar
    qf, big = font("bold", qs), font("bold", 30)
    qlines = wrap(f"\u201c{spec['line']}\u201d", qf, maxw - 90)
    ph = 36 + big.size + 16 + len(qlines) * int(qs * 1.28) + 36
    d.rounded_rectangle((x, y, x + maxw, y + ph), 16, fill=PANEL)
    d.rectangle((x, y, x + 10, y + ph), fill=GOLD)
    yy = caps(spec["real"], big, GOLD, x + 50, y + 36, 2) + 8
    for l in qlines:
        d.text((x + 50, yy), l, font=qf, fill=TEXT)
        yy += int(qs * 1.28)
    y += ph + 34
    y = caps(spec.get("arrow", "THE SAME SHAPE, NEW WORDS"), font("bold", 30), GREY, x, y) + 26
    rf = font("regular", rs)
    for k, v in spec["rows"]:
        d.line((x, y, x + maxw, y), fill=RULE, width=2)
        y = caps(k, small, BLUE, x, y + 22) + 2
        for l in wrap(f"\u201c{v}\u201d", rf, maxw):
            d.text((x, y), l, font=rf, fill=TEXT)
            y += int(rs * 1.32)
        y += 28
    h = y - 28
    if h > CH - 120:
        print(f"  note: the card's text is {h - CH + 120}px too tall; shorten the rows")
    card = Image.new("RGB", (CW, CH), BG)
    card.paste(im.crop((0, 0, CW, min(h, CH - 120))), (0, max(60, (CH - h) // 2)))
    card.save(path)


def render(spec_path):
    spec = json.load(open(spec_path, encoding="utf-8"))
    here = os.path.dirname(os.path.abspath(spec_path))
    for k in ("src", "real", "line", "rows"):
        if k not in spec:
            die(f"steal spec has no {k!r}")
    src = os.path.join(here, spec["src"])
    out = os.path.join(here, spec.get("out", "steal.mp4"))
    png = os.path.join(here, spec.get("card", "steal-card.png"))
    secs, total = spec.get("secs", 8), spec.get("total", 15)
    draw_card(spec, png)
    w, h, dur, has_audio = probe(src)
    fade = max(total - 1.5, 0)
    audio = (f"[0:a]atrim=0:{total},asetpts=PTS-STARTPTS,apad=whole_dur={total},afade=t=out:st={fade}:d=1.5[a]"
             if has_audio else f"anullsrc=r=44100:cl=stereo,atrim=0:{total}[a]")
    pad_y = (H - CH) // 2
    chain = (f"[0:v]trim=0:{secs},setpts=PTS-STARTPTS,fps=30,{vertical(w, h)},setsar=1[ad];"
             f"[1:v]scale={CW}:{CH},pad={W}:{H}:0:{pad_y}:color=0x0E1116,setsar=1,fps=30,trim=0:{total - secs},"
             f"setpts=PTS-STARTPTS[cd];[ad][cd]concat=n=2:v=1:a=0[v];{audio}")
    run([tool("ffmpeg"), "-v", "error", "-y", "-i", src, "-loop", "1", "-t", str(total), "-i", png,
         "-filter_complex", chain, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium",
         "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
         "-t", str(total), out])
    return out, png
