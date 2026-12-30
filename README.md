# raw-reel

A Claude Code skill. Give it the raw clips from your phone, get back a cut and captioned vertical reel.

```
/raw-reel clip1.mov clip2.mov
```

1. It listens to the clips and times every word and every silence.
2. Claude picks the good take of each line, and drops the mistakes and the dead air.
3. It shows you the plan and waits for your yes.
4. It makes the reel: cuts, small zooms, captions, cleaned voice. 1080x1920, ready to upload.

Hindi and Hinglish work. Captions come out in Roman ("Bhai, kab tak mehnat karoge?") unless you ask for Devanagari.

## Install

You need [Claude Code](https://claude.com/claude-code). It has been tested on a Mac only.

```bash
git clone https://github.com/Abhi1999-eng/raw-reel ~/.claude/skills/raw-reel
```

```bash
brew install ffmpeg whisper-cpp uv
```

The speech model, once (574 MB):

```bash
mkdir -p ~/.cache/raw-reel && curl -L -o ~/.cache/raw-reel/model.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin
```

Open a new Claude Code chat and type `/raw-reel` followed by your clips.

## Where your video goes

The clips are cut and rendered on your own computer, and the originals are never changed. Claude does read the
transcript, and looks at one small contact sheet of 12 frames to check the captions.

## Settings

| Variable | What it does |
|---|---|
| `RAW_REEL_LANG` | Language spoken, for example `hi` or `en`. Default: detected. |
| `RAW_REEL_MODEL` | Path to another whisper.cpp model. |
| `RAW_REEL_DTW` | The matching timing preset if you change the model, for example `small`. Default: `large.v3.turbo`. |

## What it won't do

- No stickers, music, transitions or templates. If that is what you want, Instagram's Edits app or CapCut will do it faster.
- It is for one person talking. It is not for montages or gaming clips.
- Claude can't hear the result. Listen once before you post.
- On Windows and Linux, HDR clips from an iPhone may look pale. The colour fix uses a tool that only Macs have.

Built with Claude by Abhishek Chaubey, [Scaleqode](https://scaleqode.com). MIT licence.
