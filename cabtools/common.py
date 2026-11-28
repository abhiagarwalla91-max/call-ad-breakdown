"""Shared helpers: finding ffmpeg and fonts, probing a video, framing it vertical."""
import json
import os
import shutil
import subprocess
import sys

from PIL import ImageFont

W, H = 1080, 1920  # the output frame: vertical, 1080x1920

# Font file names only. Pillow searches the system font folders for them
# (macOS, Windows, and the usual Linux folders). Set CAB_FONT_BOLD / CAB_FONT_REGULAR to use your own.
BOLD = ["Arial Bold.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "FreeSansBold.ttf"]
REGULAR = ["Arial.ttf", "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "FreeSans.ttf"]
MONO = ["Menlo.ttc", "consola.ttf", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"]


def die(msg):
    sys.exit(f"\ncall-ad-breakdown: {msg}")


def find_tool(name):
    """Path of ffmpeg, ffprobe or yt-dlp: $CAB_FFMPEG etc. first, then next to this python (a venv), then PATH."""
    here = shutil.which(name, path=os.path.dirname(sys.executable))
    return os.environ.get("CAB_" + name.upper().replace("-", "_")) or here or shutil.which(name)


def tool(name):
    path = find_tool(name)
    if not path:
        die(f"{name} not found. Install it (see README, 'Install') or set CAB_{name.upper().replace('-', '_')}.")
    return path


_font_cache = {}


def font_file(kind):
    env = os.environ.get({"bold": "CAB_FONT_BOLD", "regular": "CAB_FONT_REGULAR", "mono": "CAB_FONT_MONO"}[kind])
    names = ([env] if env else []) + {"bold": BOLD, "regular": REGULAR, "mono": MONO}[kind]
    if kind in _font_cache:
        return _font_cache[kind]
    for n in names:
        try:
            ImageFont.truetype(n, 20)
            _font_cache[kind] = n
            return n
        except OSError:
            continue
    die(f"no {kind} font found (tried {', '.join(names)}). Set CAB_FONT_{kind.upper()} to a .ttf file.")


def font(kind, size):
    return ImageFont.truetype(font_file(kind), size)


def run(cmd, **kw):
    """Run a command; on failure show its error output and stop."""
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        die(f"{os.path.basename(cmd[0])} failed:\n{(r.stderr or r.stdout).strip()[-1500:]}")
    return r


def probe(src):
    """Width, height, duration (s) and whether the file has sound."""
    r = run([tool("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
             "-of", "json", src])
    d = json.loads(r.stdout)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        die(f"no video stream in {src}")
    has_audio = any(s.get("codec_type") == "audio" for s in d["streams"])
    return int(v["width"]), int(v["height"]), float(d["format"]["duration"]), has_audio


def vertical(w, h):
    """ffmpeg filter that frames any ad as 1080x1920. A vertical ad fills the frame;
    a landscape or square ad sits in the middle on a blurred copy of itself."""
    if w / h < 0.7:
        return f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    return (f"split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:5[bg];"
            f"[b]scale={W}:-2[fg];[bg][fg]overlay=0:(H-h)/2")


def views_text(n):
    """12512345 -> '12.5 MILLION VIEWS'. Empty when the count is unknown."""
    if not n:
        return ""
    if n >= 1_000_000:
        v = f"{(n // 100_000) / 10:.1f}".rstrip("0").rstrip(".")  # rounded down: never overstate
        return f"{v} MILLION VIEWS"
    return f"{n:,} VIEWS"


def default_head(n):
    v = views_text(n)
    return f"{v}. HOW A MEDIA BUYER READS IT." if v else "HOW A MEDIA BUYER READS IT."
