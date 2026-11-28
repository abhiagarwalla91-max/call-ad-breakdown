---
name: call-ad-breakdown
description: Break down a YouTube ad the way a media buyer reads it. Downloads the ad and its captions, writes what each part of the ad does (the hook, why it gets the views, how it stays approved, what to copy), and draws it on the video as a vertical 1080x1920 breakdown. Use when someone pastes a YouTube ad link and asks to break it down, read it, explain why it works, or make a breakdown video.
argument-hint: <youtube link or video id>
allowed-tools: Bash(python3 cab.py:*), Read, Write, Edit
---

# Call ad breakdown

Run everything from the folder that holds `cab.py` (this repo's root).

## 1. Fetch

```bash
python3 cab.py fetch "<link or id>"
```

Always quote the link: zsh reads the `?` in a YouTube link as a wildcard. This writes `ads/<id>/`: the ad (`<id>.mp4`), `meta.json` (views, length, size), `transcript.txt` (the words with timestamps) and `sheet.jpg` (a frame every second or so, stamped with its time). If YouTube answers 429, the fetch waits and retries on its own; tell the user if it finally fails.

## 2. Look and read

Read `ads/<id>/meta.json`, `ads/<id>/transcript.txt`, and look at `ads/<id>/sheet.jpg`. The sheet matters: footage, on-screen text, small print ("Actor portrayal"), the form, a phone, a real bill. Automatic captions mishear words; trust the on-screen text in the sheet when the two disagree. No captions? Work from the sheet and say so to the user.

## 3. Write the spec

Follow `prompts/beats.md` exactly. Write `ads/<id>/spec.json`: `"src": "<id>.mp4"`, `"out": "breakdown.mp4"`, a `head`, and 4 or 5 beats that cover the ad from the first second to the last. Across the beats, answer the four questions: the hook, why it gets the views, how it stays approved, what to copy.

If a spec is already there, ask before you overwrite it.

## 4. Render and check

```bash
python3 cab.py render ads/<id>/spec.json
```

Then look at `ads/<id>/breakdown-strip.jpg` (one frame per beat). Fix and render again if:
- the command printed a `check:` line (text shrunk to fit, overlapping beats),
- a label covers the ad's own burned-in captions or a face (move it with `"label_top"`: 1580 lower, 300 for the top, or a list with one number per beat when the ad's captions move),
- a label doesn't say what the beat does.

## 5. Hand it over

Tell the user where `ads/<id>/breakdown.mp4` is, and paste the beats as plain text: one line per beat, the label and its two lines, so they can post the read with the video.

## Extras, only when asked

- **Steal the opening**: write `ads/<id>/steal.json` (format at the top of `cabtools/steal.py`): the ad's first line, then the same shape of line in three other verticals. Render with `python3 cab.py steal ads/<id>/steal.json`. Keep the shape, change every word, and keep each new line inside that vertical's ad rules.
- **Several openings in one clip**: `python3 cab.py montage openings.mp4 <id>:0:5 <id2>:0:4`, then break that clip down like any ad.
