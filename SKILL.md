---
name: raw-reel
description: Turn raw phone clips of someone talking into a finished vertical reel - finds the good take of every line, cuts mistakes and dead air, adds captions, cleans the voice. Use for "/raw-reel clip.mov", "edit my reel", "meri video edit kar do", or when given one or more talking-head recordings.
argument-hint: "clip1.mov [clip2.mov ...]"
---

# Raw clips to a finished reel

The script does the measuring and the rendering. You do the part a script can't: decide which
take is the good one and what each caption should say. Reply in the language the person writes in.

`R="uv run --with pillow python <this folder>/reel.py"`

## 1. Listen
`$R listen WORKDIR clip1.mov clip2.mov ...` (WORKDIR: a new folder beside the clips)
It converts iPhone HDR to normal colour, transcribes, and prints every word with its start time and every
silence. Times are good to about 0.1 s, so start a piece 0.05 s before its first word. Set `RAW_REEL_LANG=hi` for Hindi or Hinglish. The original clips are never changed.
If something is missing, run `$R check`; it prints the one command that installs it.

## 2. Decide, then ask
Read the transcript and work out:
- Which take of each line to keep. Usually the last complete one. Drop false starts, "sorry", "ek minute".
- Dead air: anything silent for more than 0.35 s goes, but leave a short breath before a punchline.
- Order of the clips. The strongest line goes first, only if the sense survives.
- Where the transcript misheard. Fix it from context. If you can't tell, ask; never guess a name or a number.

Show the person: the lines in order, what you dropped and why, and the length before and after.
**Wait for their yes before rendering**, unless they said to go straight through.

## 3. Plan
Write `WORKDIR/plan.json`. All times are in seconds **in the source clip**, copied from step 1.
```json
{
  "pieces":   [{"clip": 0, "from": 0.10, "to": 1.42, "zoom": 1.0}, {"clip": 0, "from": 1.42, "to": 4.60, "zoom": 1.12}],
  "captions": [{"clip": 0, "from": 0.10, "to": 0.90, "text": "Bhai, *kab tak*"}]
}
```
- A piece is one shot, 1 to 3 seconds. Cut on a word boundary. Alternate zoom between 1.0 and about 1.12.
- A caption is 2 to 5 words, exactly what was said. One `*starred*` highlight at most, and not on every line.
- Hindi speech gets Roman Hinglish captions unless they ask for Devanagari.
- No stickers, music or effects unless asked.

## 4. Make and check
`$R make WORKDIR` writes `reel.mp4` (1080x1920) and `sheet.jpg`, and reports length, black frames,
leftover silence and loudness. Look at `sheet.jpg` yourself: a caption on the face, a cut-off head or
a half word means fix the plan and run it again. You can't hear the result, so say that and ask them to listen once.

Then give them the file, the length before and after, and anything that came out weak.
