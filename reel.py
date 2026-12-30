#!/usr/bin/env python3
"""raw-reel: listen to raw clips, then cut and caption them from a plan. See SKILL.md."""
import json, os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

W, H, FPS = 1080, 1920, 30
MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin"
MODEL = Path(os.environ.get("RAW_REEL_MODEL", Path.home() / ".cache/raw-reel/model.bin"))
FONTS = ["/System/Library/Fonts/Supplemental/Arial Black.ttf", "C:/Windows/Fonts/ariblk.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def run(*a, err=False):
    p = subprocess.run([str(x) for x in a], capture_output=True, text=True, errors="replace")
    if p.returncode:
        sys.exit(f"{a[0]} failed:\n{p.stderr[-1500:]}")
    return p.stderr if err else p.stdout


def probe(f, entries, stream=True):
    sel = ["-select_streams", "v:0"] if stream else []
    return run("ffprobe", "-v", "error", *sel, "-show_entries", entries, "-of", "csv=p=0", f).strip().strip(",")


def length(f):
    return float(probe(f, "format=duration", False))


def check(quiet=False):
    ok = True
    for tool, how in (("ffmpeg", "brew install ffmpeg"), ("whisper-cli", "brew install whisper-cpp")):
        if not shutil.which(tool):
            ok = False; print(f"missing {tool}: {how}")
    if not MODEL.exists():
        ok = False; print(f"missing speech model: mkdir -p '{MODEL.parent}' && curl -L -o '{MODEL}' {MODEL_URL}")
    if ok and not quiet:
        print("all set")
    return ok


def normalise(job):
    i, src, out = job
    dst = out / f"clip{i}.mp4"
    if dst.exists() and dst.stat().st_mtime > Path(src).stat().st_mtime: return dst
    hdr = re.search(r"arib-std-b67|smpte2084", probe(src, "stream=color_transfer"))
    if hdr and shutil.which("avconvert"):          # Apple's converter keeps the skin tone the phone showed
        sdr = out / f"sdr{i}.mov"
        run("avconvert", "-p", "Preset1920x1080", "-s", src, "-o", sdr, "--replace"); src = sdr
    elif hdr:
        print(f"  clip {i} is HDR and this is not a Mac: colours may look pale")
    run("ffmpeg", "-v", "error", "-y", "-i", src, "-vf",
        f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={FPS},"
        "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
        "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", dst)
    return dst


def listen(out, clips):
    if not check(True):
        sys.exit(1)
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as ex:
        norm = list(ex.map(normalise, [(i, c, out) for i, c in enumerate(clips)]))
    data = []
    for i, f in enumerate(norm):
        wav = out / f"clip{i}.wav"
        run("ffmpeg", "-v", "error", "-y", "-i", f, "-vn", "-ac", "1", "-ar", "16000", wav)
        run("whisper-cli", "-m", MODEL, "-f", wav, "-l", os.environ.get("RAW_REEL_LANG", "auto"), "-ojf", "-of", out / f"clip{i}", "-np",
            "-nfa", "-dtw", os.environ.get("RAW_REEL_DTW", "large.v3.turbo"))   # whisper's plain word times drift into the silences; DTW ones don't
        words = []
        for s in json.loads((out / f"clip{i}.json").read_text(errors="replace"))["transcription"]:
            for tok in s["tokens"]:
                x = tok["text"]
                if x.startswith("[_") or not x.strip(): continue
                if x.startswith(" ") or not words: words.append({"w": x.strip(), "from": tok["t_dtw"] / 100})
                else: words[-1]["w"] += x
        log = run("ffmpeg", "-i", wav, "-af", "silencedetect=n=-34dB:d=0.35", "-f", "null", "-", err=True)
        st, en = re.findall(r"silence_start: ([-\d.]+)", log), re.findall(r"silence_end: ([-\d.]+)", log)
        sil = [[max(0, round(float(a), 2)), round(float(en[k]) if k < len(en) else length(f), 2)] for k, a in enumerate(st)]
        data.append({"clip": i, "file": Path(clips[i]).name, "length": round(length(f), 2), "words": words, "silences": sil})
        print(f"\nclip {i}  {Path(clips[i]).name}  {length(f):.1f}s")
        print("  " + "  ".join(f"[{w['from']:.2f}] {w['w']}" for w in words))
        print("  silent: " + (", ".join(f"{a}-{b}" for a, b in sil) or "none"))
    (out / "words.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
    print(f"\ntotal {sum(d['length'] for d in data):.1f}s raw")


def caption_png(text, path):
    from PIL import Image, ImageDraw, ImageFont
    font_file = next((f for f in FONTS if Path(f).exists()), None) or sys.exit("no caption font found: add one to FONTS")
    words, hot = [], False
    for tok in re.split(r"(\*)", text):
        if tok == "*": hot = not hot
        else: words += [(w, hot) for w in tok.split()]
    size = 84
    while True:
        font = ImageFont.truetype(font_file, size); sp = font.getlength(" ")
        lines, cur, wd = [], [], 0
        for w, h in words:
            l = font.getlength(w)
            if cur and wd + sp + l > W - 170: lines.append((cur, wd)); cur, wd = [], 0
            wd += (sp if cur else 0) + l; cur.append((w, h, l))
        lines.append((cur, wd))
        if (len(lines) <= 2 and max(x[1] for x in lines) <= W - 120) or size <= 48: break
        size -= 6
    if len(lines) == 2:                              # even lines, so one word is never left alone below
        ws = lines[0][0] + lines[1][0]; width = lambda part: sum(x[2] for x in part) + sp * (len(part) - 1)
        cut = min(range(1, len(ws)), key=lambda k: abs(width(ws[:k]) - width(ws[k:])))
        lines = [(ws[:cut], width(ws[:cut])), (ws[cut:], width(ws[cut:]))]
    lh = int(size * 1.22); im = Image.new("RGBA", (W, lh * len(lines) + 40)); d = ImageDraw.Draw(im)
    for r, (ws, wd) in enumerate(lines):
        x = (W - wd) / 2
        for w, h, l in ws:
            d.text((x, 14 + r * lh), w, font=font, fill="#FFC83D" if h else "white", stroke_width=7, stroke_fill="black"); x += l + sp
    im.save(path)


def make(out):
    plan = json.loads((out / "plan.json").read_text()); pieces, caps = plan["pieces"], plan.get("captions", [])
    clips = sorted({p["clip"] for p in pieces}); idx = {c: k for k, c in enumerate(clips)}
    t, starts = 0.0, []
    for p in pieces:
        p["n"] = round((p["to"] - p["from"]) * FPS); starts.append(t); t += p["n"] / FPS
    inputs = [x for c in clips for x in ("-i", out / f"clip{c}.mp4")]
    fc, shown = [], []
    for k, p in enumerate(pieces):
        a, n, z = p["from"], p["n"], p.get("zoom", 1.0); L = n / FPS; w, h = 2 * round(W * z / 2), 2 * round(H * z / 2)
        fc.append(f"[{idx[p['clip']]}:v]trim=start={a}:duration={L + .1},setpts=PTS-STARTPTS,fps={FPS},trim=end_frame={n},scale={w}:{h}:flags=lanczos,"
                  f"crop={W}:{H}:(iw-ow)/2:(ih-oh)*{p.get('y', .4)},setsar=1[v{k}]")
        fc.append(f"[{idx[p['clip']]}:a]atrim=start={a}:duration={L},asetpts=PTS-STARTPTS,apad=whole_dur={L},afade=t=in:d=0.015,afade=t=out:st={L - .02:.3f}:d=0.02[a{k}]")
        for c in caps:                               # caption times are source times: map them through the cuts
            f, e = max(c["from"], a), min(c["to"], a + L)
            if c["clip"] == p["clip"] and e - f > .05: shown.append([starts[k] + f - a, starts[k] + e - a, c["text"]])
    merged = []
    for s in sorted(shown):
        if merged and merged[-1][2] == s[2] and s[0] - merged[-1][1] < .06: merged[-1][1] = s[1]
        else: merged.append(s)
    fc.append("".join(f"[v{k}][a{k}]" for k in range(len(pieces))) + f"concat=n={len(pieces)}:v=1:a=1[base][snd]")
    last = "base"
    for k, (f, e, text) in enumerate(merged):
        png = out / f"cap{k}.png"; caption_png(text, png); inputs += ["-i", png]
        fc.append(f"[{last}][{len(clips) + k}:v]overlay=0:{plan.get('caption_y', 1290)}:enable='between(t,{f:.3f},{e - .001:.3f})'[o{k}]"); last = f"o{k}"
    fc.append("[snd]highpass=f=80,afftdn=nf=-28,acompressor=threshold=-20dB:ratio=3:attack=5:release=80:makeup=2,loudnorm=I=-14:TP=-1.5:LRA=9[clean]")
    reel = out / "reel.mp4"
    run("ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", f"[{last}]", "-map", "[clean]", "-c:v", "libx264", "-crf", "18",
        "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", reel)
    log = run("ffmpeg", "-i", reel, "-vf", "blackdetect=d=0.05", "-af", "silencedetect=n=-34dB:d=0.6,ebur128", "-f", "null", "-", err=True)
    raw = sum(d["length"] for d in json.loads((out / "words.json").read_text()))
    print(f"reel.mp4  {raw:.1f}s raw -> {length(reel):.1f}s  ({len(pieces)} cuts, {len(merged)} captions)")
    print("black frames:", "none" if "black_start" not in log else re.findall(r"black_start:\S+", log))
    print("silence over 0.6s:", re.findall(r"silence_start: \S+", log) or "none")
    print("loudness:", re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1], "LUFS")
    n = 12; run("ffmpeg", "-v", "error", "-y", "-i", reel, "-vf", f"fps={n}/{length(reel):.3f},scale=270:-1,tile=6x2", "-frames:v", "1", out / "sheet.jpg")


if __name__ == "__main__":
    cmd, *a = sys.argv[1:] or ["check"]
    if cmd == "check": check()
    elif cmd == "listen" and len(a) > 1: listen(Path(a[0]), a[1:])
    elif cmd == "make" and a: make(Path(a[0]))
    else: sys.exit("usage: reel.py check | listen WORKDIR clip... | make WORKDIR")
