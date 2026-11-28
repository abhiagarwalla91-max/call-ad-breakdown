"""A contact sheet: one frame every few seconds, each stamped with its time.

Captions only tell you what is said. The sheet shows what is on screen (footage, on-screen
text, small print, the form, the phone), so whoever writes the beats can see it too.
"""
import os
import tempfile

from PIL import Image, ImageDraw

from .common import font, probe, run, tool


def sheet(src, out, every=None, cols=5, width=288):
    w, h, dur, _ = probe(src)
    every = every or max(1.0, round(dur / 30, 1))  # about 30 frames, at least one a second
    tmp = tempfile.mkdtemp(prefix="cab-sheet-")
    pick = f"select='eq(n\\,0)+gt(floor(t/{every})\\,floor(prev_t/{every}))',scale={width}:-2"
    run([tool("ffmpeg"), "-v", "error", "-y", "-i", src, "-vf", pick, "-fps_mode", "vfr",
         os.path.join(tmp, "f%04d.jpg")])
    frames = sorted(f for f in os.listdir(tmp) if f.endswith(".jpg"))
    if not frames:
        return None
    first = Image.open(os.path.join(tmp, frames[0]))
    fw, fh = first.size
    rows = (len(frames) + cols - 1) // cols
    label = 30
    im = Image.new("RGB", (cols * fw, rows * (fh + label)), (16, 16, 16))
    d = ImageDraw.Draw(im)
    f = font("bold", 20)
    for k, name in enumerate(frames):
        x, y = (k % cols) * fw, (k // cols) * (fh + label)
        im.paste(Image.open(os.path.join(tmp, name)), (x, y + label))
        t = k * every  # the first frame of each step, within one frame
        d.text((x + 8, y + 4), f"{int(t // 60)}:{t % 60:04.1f}", font=f, fill=(255, 214, 10))
    im.save(out, quality=82)
    return out
