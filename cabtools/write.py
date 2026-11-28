"""Write the spec: with Claude Code's command line if it's installed, else a draft to edit by hand."""
import json
import os
import re
import shutil
import subprocess

from .captions import parse_transcript
from .common import default_head

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def draft(folder, vid, meta, length, n=5):
    """A placeholder spec from the captions: the ad's own words at each beat, labels to rewrite.
    It renders, so you can see the layout, but it is not a breakdown until the labels say what each part does."""
    rows = parse_transcript(os.path.join(folder, "transcript.txt"))
    n = max(1, min(n, len(rows) or 1, int(length // 4) or 1))
    edges = [round(length * k / n, 1) for k in range(n + 1)]
    beats = []
    for k in range(n):
        a, b = edges[k], edges[k + 1] if k < n - 1 else round(length, 2)
        said = [t for s, t in rows if a <= s < b]
        quote = said[0] if said else "(nothing said here: describe what is on screen)"
        if len(quote) > 44:
            quote = quote[:42].rsplit(" ", 1)[0] + "..."
        beats.append([a, b, f"{k + 1}. WHAT THIS PART DOES", f"\"{quote}\"", "Why it works, in plain words."])
    return {"draft": True, "src": f"{vid}.mp4", "out": "breakdown.mp4", "head": default_head(meta.get("view_count")),
            "beats": beats}


def with_claude(folder, vid, length, timeout=600):
    """Ask Claude Code (claude -p) to write the spec. Returns the spec, or None if it can't."""
    exe = os.environ.get("CAB_CLAUDE") or shutil.which("claude")
    if not exe or os.environ.get("CAB_NO_CLAUDE") or os.environ.get("CLAUDECODE"):
        # inside a Claude Code session the agent writes the spec itself (see the skill)
        return None
    rel = os.path.relpath(folder, ROOT)
    prompt = (f"Write the breakdown spec for the YouTube ad {vid}. Follow prompts/beats.md exactly. "
              f"Read {rel}/transcript.txt, {rel}/meta.json and look at the frames in {rel}/sheet.jpg. "
              f"The video is {length:.1f} seconds long. \"src\" is \"{vid}.mp4\" and \"out\" is \"breakdown.mp4\". "
              "Reply with the JSON spec only, in one ```json block.")
    cmd = [exe, "-p", prompt, "--allowedTools", "Read", "--output-format", "text", "--strict-mcp-config"]
    if os.environ.get("CAB_CLAUDE_MODEL"):
        cmd += ["--model", os.environ["CAB_CLAUDE_MODEL"]]
    print("  Claude is writing the beats (claude -p) ...", flush=True)
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        print("  Claude took too long; writing a draft instead.")
        return None
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", r.stdout, re.S) or re.search(r"(\{.*\})", r.stdout, re.S)
    if r.returncode != 0 or not m:
        print(f"  Claude didn't return a spec ({(r.stderr or r.stdout).strip()[:300]}); writing a draft instead.")
        return None
    try:
        spec = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        print(f"  Claude's spec isn't valid JSON ({e}); writing a draft instead.")
        return None
    spec.setdefault("out", "breakdown.mp4")
    spec["src"] = f"{vid}.mp4"
    return spec
