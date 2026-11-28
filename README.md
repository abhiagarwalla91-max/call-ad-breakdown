# Call Ad Breakdown

Paste a YouTube ad link. Get the ad back as a vertical video with what a media buyer sees drawn on it, beat by beat: the hook, why it gets the views, how it stays approved, and what to copy.

<p align="center"><img src="docs/sample.gif" width="320" alt="A 12.5 million view auto insurance ad, broken down beat by beat"></p>

<p align="center"><em>A 12.5 million view auto insurance ad, broken down. One command:</em><br>
<code>python3 cab.py "https://www.youtube.com/watch?v=mx_Kp3urxNs"</code></p>

The call ads that print on YouTube (auto insurance, Medicare, final expense, home services) reuse a handful of moves. This makes them visible, one ad at a time, in a format you can post.

## What it does

1. Downloads the ad and YouTube's captions with [yt-dlp](https://github.com/yt-dlp/yt-dlp). When YouTube rate-limits you, it waits and tries again.
2. Turns the captions into a clean transcript with timestamps, and makes a contact sheet: one frame every second or so, stamped with its time.
3. Claude writes the beats into a small JSON spec. Or you do: the method is in [`prompts/beats.md`](prompts/beats.md).
4. Draws the beats on the video as a vertical 1080x1920 MP4 with ffmpeg and Pillow, plus a strip of one frame per beat so you can check the labels.

It runs on your machine and needs no API keys. When Claude writes the beats, it reads the transcript and the frame sheet; nothing else leaves your machine.

## Install

You need Python 3.9 or newer, ffmpeg, yt-dlp, and Pillow.

**macOS**

```bash
brew install ffmpeg yt-dlp
git clone https://github.com/abhiagarwalla91-max/call-ad-breakdown
cd call-ad-breakdown
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
python3 cab.py doctor
```

**Linux (Debian, Ubuntu)**

```bash
sudo apt install ffmpeg fonts-dejavu-core python3-venv
git clone https://github.com/abhiagarwalla91-max/call-ad-breakdown
cd call-ad-breakdown
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt yt-dlp
python3 cab.py doctor
```

**Windows**: use WSL and follow the Linux steps.

`cab.py` finds the `.venv` on its own, so plain `python3 cab.py` works without activating it. `doctor` tells you what's missing. Keep yt-dlp current (`brew upgrade yt-dlp`, or `.venv/bin/pip install -U yt-dlp`): YouTube changes often, and an old yt-dlp is the usual reason a download fails.

## Use it

### With Claude Code

Open [Claude Code](https://claude.com/claude-code) in this folder and give it a link:

```text
/call-ad-breakdown https://www.youtube.com/watch?v=VIDEO_ID
```

The skill in `.claude/skills/call-ad-breakdown/` fetches the ad, reads the transcript, looks at the frames, writes the beats, renders the video, checks the labels, and hands you the beats as text for your post.

### One command in the terminal

```bash
python3 cab.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

Put the link in quotes (zsh, the macOS shell, treats the `?` as a wildcard). Everything lands in `ads/VIDEO_ID/`:

| File | What it is |
|---|---|
| `breakdown.mp4` | The breakdown video |
| `breakdown-strip.jpg` | One frame per beat, to check the labels |
| `spec.json` | The beats. Edit it and render again. |
| `transcript.txt` | What is said, with timestamps |
| `sheet.jpg` | What is on screen, with timestamps |
| `meta.json` | Title, channel, views, length |

Who writes the beats:

- **Claude Code is installed** (`claude` on your PATH): it writes them, through `claude -p`.
- **It isn't**: you get a draft. Each beat shows the ad's own words and a placeholder label. Write the labels (see [`prompts/beats.md`](prompts/beats.md)), then render again:

```bash
python3 cab.py render ads/VIDEO_ID/spec.json
```

### With any other AI chat

Paste [`prompts/beats.md`](prompts/beats.md), then the contents of `transcript.txt` and `meta.json`, and attach `sheet.jpg`. Save the JSON it gives you as `ads/VIDEO_ID/spec.json` and render.

## The spec

```json
{"src": "mx_Kp3urxNs.mp4",
 "out": "breakdown.mp4",
 "head": "12.5 MILLION VIEWS. HOW A MEDIA BUYER READS IT.",
 "beats": [[0, 8, "1. A COMMAND", "\"Stop letting them increase your rates.\"", "Over car wash footage, easy to keep watching."],
           [8, 14, "2. HIS OLD BILL", "\"I was paying over $150.\"", "A real page, the price crossed out."],
           [14, 24, "3. HIS NEW NUMBER", "\"$38 a month for the same exact coverage.\"", "His number. It never promises yours."],
           [24, 34.5, "4. THE STEPS, ON A PHONE", "Make and model, a few quick questions.", "You watch the form get filled in."],
           [34.5, 38, "5. A DARE TO CLOSE", "\"Let's see if you can beat my $38.\"", "Copy this: a dare, not a promise."]]}
```

| Field | |
|---|---|
| `src` | The ad, relative to the spec file |
| `out` | The video to write |
| `head` | The line across the top |
| `beats` | `[start, end, LABEL, line, line]`, seconds. The label is yellow, the lines white. |
| `cuts` | Optional. The parts of a long ad to keep: `[[0, 22], [41, 54]]`. Beat times then count in the cut video. |
| `label_top` | Optional. Where the beat labels sit, in px from the top of 1920 (default 1420). Move them off the ad's own captions. A list sets it per beat: `[300, 300, 1480]`. |

This one is in [`examples/mx_Kp3urxNs.json`](examples/mx_Kp3urxNs.json); `python3 cab.py` uses it when you give it that ad.

## More commands

```bash
python3 cab.py fetch "<link>"                  # just download: ad, captions, transcript, sheet
python3 cab.py render ads/<id>/spec.json       # draw a spec
python3 cab.py sheet <id> 0.5                  # a contact sheet, one frame every 0.5 s
python3 cab.py steal ads/<id>/steal.json       # the ad's opening, then the same opening in 3 other verticals
python3 cab.py montage out.mp4 <id>:0:5 <id2>:0:4   # join the openings of several ads into one clip
python3 cab.py doctor                          # check the setup
```

The `steal` spec format is at the top of [`cabtools/steal.py`](cabtools/steal.py).

Settings, all optional: `CAB_ADS_DIR` (where downloads go), `CAB_FONT_BOLD` and `CAB_FONT_REGULAR` (a .ttf of your own), `CAB_FFMPEG`, `CAB_FFPROBE`, `CAB_YT_DLP` (tool paths), `CAB_NO_CLAUDE=1` (always write a draft), `CAB_CLAUDE_MODEL` (the model `claude -p` uses).

## Good to know

- **YouTube says 429** (too many requests): the fetch waits 1, 3, then 10 minutes between tries. If it still fails, wait an hour, or update yt-dlp (see Install).
- **The ads belong to their owners.** Use breakdowns for study and commentary. `ads/` is in `.gitignore`, so downloads never end up in your repo.
- **Automatic captions mishear words.** The contact sheet shows the ad's on-screen text; when the two disagree, the screen wins.
- **Fonts**: Arial on macOS and Windows, DejaVu Sans on Linux. ffmpeg's `drawtext` isn't needed; the labels are drawn with Pillow.

## License

MIT. See [LICENSE](LICENSE).
