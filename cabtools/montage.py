"""Join the opening seconds of several ads into one vertical clip (a source for a breakdown).

    python3 cab.py montage openings.mp4 mx_Kp3urxNs:0:5 <id>:0:4 ...

Each piece is framed 1080x1920 like a breakdown, its sound faded out over the last quarter second.
The pieces are joined in one re-encode (a stream copy breaks on clips whose sound starts before the
picture), and the result's length is checked against the sum of the pieces.
"""
import os
import tempfile

from .common import die, probe, run, tool, vertical


def piece(src, start, secs, out):
    w, h, dur, has_audio = probe(src)
    if start >= dur:
        die(f"{os.path.basename(src)} is {dur:.1f} s long; can't start at {start}")
    secs = min(secs, dur - start)
    audio = (f"[0:a]aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur={secs},"
             f"afade=t=out:st={max(secs - 0.25, 0)}:d=0.25[a]" if has_audio else
             f"anullsrc=r=44100:cl=stereo,atrim=0:{secs}[a]")
    run([tool("ffmpeg"), "-v", "error", "-y", "-ss", str(start), "-t", str(secs), "-i", src, "-filter_complex",
         f"[0:v]fps=30,{vertical(w, h)},setsar=1[v];{audio}", "-map", "[v]", "-map", "[a]", "-t", str(secs),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-ar", "44100", out])
    return secs


def montage(out, parts, find):
    """parts: ["ID:start:secs", ...]; find(ID) returns the ad's mp4 path."""
    tmp = tempfile.mkdtemp(prefix="cab-montage-")
    files, want = [], 0.0
    for i, p in enumerate(parts):
        try:
            vid, start, secs = p.rsplit(":", 2)
            start, secs = float(start), float(secs)
        except ValueError:
            die(f"each piece is ID:start:seconds, like mx_Kp3urxNs:0:5 (got {p!r})")
        f = os.path.join(tmp, f"p{i}.mp4")
        want += piece(find(vid), start, secs, f)
        files.append(f)
    ins = sum((["-i", f] for f in files), [])
    streams = "".join(f"[{i}:v][{i}:a]" for i in range(len(files)))
    run([tool("ffmpeg"), "-v", "error", "-y", *ins, "-filter_complex",
         f"{streams}concat=n={len(files)}:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", out])
    got = probe(out)[2]
    if abs(got - want) > 0.5:
        die(f"the joined clip is {got:.1f} s but the pieces add up to {want:.1f} s; check the pieces")
    return out, got
