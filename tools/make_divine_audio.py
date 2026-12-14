#!/usr/bin/env python3
"""
Make a pre-recorded "divine voice" MP3 for every verse, once.

For each verse it:
  1. gets a voice recording of "Chapter X, verse Y. <English meaning>"
       - from ElevenLabs (set ELEVENLABS_API_KEY and --voice-id), or
       - from your own file raw/<id>.wav|.mp3 (made with Piper, Indic Parler-TTS, or a voice actor)
  2. puts an optional Sanskrit chant in front of it: chant/<id>.mp3 (a real recording you have rights to)
  3. adds the divine effects with ffmpeg: slightly deeper and slower, temple-hall echo,
     a soft tanpura-style drone underneath, fade in and out
  4. writes audio/<chapter>_<verse>.mp3 and audio/manifest.json, which the web app picks up

Use a voice you designed or have permission to use. Never clone a real person's voice without consent.

Examples:
  python3 tools/make_divine_audio.py --voice-id YOUR_DESIGNED_VOICE_ID
  python3 tools/make_divine_audio.py --only 2.47 6.5      # just a few verses, to try settings
  python3 tools/make_divine_audio.py --pitch 0.92 --slow 0.9 --echo 0.35 --drone 0.10
Needs: Python 3.8+, ffmpeg on PATH. No pip packages.
"""
import argparse, json, os, re, shutil, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NUM = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy"]

# ElevenLabs voice settings per tone: lower stability = more expressive
TONE = {
    "comforting": {"stability": 0.55, "style": 0.35},
    "firm":       {"stability": 0.45, "style": 0.55},
    "uplifting":  {"stability": 0.40, "style": 0.60},
    "serene":     {"stability": 0.65, "style": 0.25},
}

def words(n): return NUM[n] if n < 20 else TENS[n // 10] + (" " + NUM[n % 10] if n % 10 else "")

def load_verses():
    src = (ROOT / "verses.js").read_text(encoding="utf-8")
    m = re.search(r"window\.VERSES\s*=\s*(\[.*?\n\]);", src, re.S)
    return json.loads(m.group(1))

def script_for(v):
    c, n = (int(x) for x in v["id"].split("."))
    return f"Chapter {words(c)}, verse {words(n)}. ... {v['en']}"

def elevenlabs(text, out, voice_id, model, tone):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key: sys.exit("Set ELEVENLABS_API_KEY, or put your own recordings in raw/<id>.wav")
    body = {"text": text, "model_id": model,
            "voice_settings": {**TONE.get(tone, TONE["serene"]), "similarity_boost": 0.8, "use_speaker_boost": True}}
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
        data=json.dumps(body).encode(), method="POST",
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=120) as r: out.write_bytes(r.read())

def divine(voice_in, chant_in, out, a):
    """ffmpeg: deepen, slow, echo, drone, fades."""
    inputs = []
    if chant_in: inputs += ["-i", str(chant_in)]
    inputs += ["-i", str(voice_in)]
    vi = 1 if chant_in else 0
    sr = 44100
    fx = (f"[{vi}:a]aresample={sr},asetrate={int(sr*a.pitch)},aresample={sr},"
          f"atempo={a.slow / a.pitch:.4f},"
          f"aecho=0.8:0.85:70|140|260:{a.echo:.2f}|{a.echo*0.6:.2f}|{a.echo*0.35:.2f},"
          f"apad=pad_dur=1.5[v]")
    if chant_in:
        fx += f";[0:a]aresample={sr},aecho=0.8:0.85:70|140:{a.echo:.2f}|{a.echo*0.6:.2f}[c];[c][v]concat=n=2:v=0:a=1[s]"
    else:
        fx += ";[v]anull[s]"
    if a.drone > 0:
        # Sa, Pa, upper Sa, low Sa, slowly breathing
        tones = [(130.81, 1.0), (196.0, .6), (261.63, .5), (65.41, .8)]
        srcs = ";".join(f"sine=f={f}:r={sr},volume={g:.2f},tremolo=f={0.13+i*0.04:.2f}:d=0.35[t{i}]" for i, (f, g) in enumerate(tones))
        mix = "".join(f"[t{i}]" for i in range(len(tones)))
        fx += (f";{srcs};{mix}amix=inputs={len(tones)}:normalize=0,lowpass=f=900,volume={a.drone:.3f}[dr];"
               f"[s][dr]amix=inputs=2:duration=first:normalize=0[m]")
    else:
        fx += ";[s]anull[m]"
    fx += ";[m]afade=t=in:d=1.2,areverse,afade=t=in:d=2.5,areverse,loudnorm=I=-16:TP=-1.5[o]"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fx, "-map", "[o]",
           "-ac", "2", "-ar", str(sr), "-b:a", "128k", str(out)]
    subprocess.run(cmd, check=True)

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--voice-id", help="ElevenLabs voice id (a voice you designed in Voice Design)")
    p.add_argument("--model", default="eleven_multilingual_v2")
    p.add_argument("--only", nargs="*", help="verse ids to make, e.g. 2.47 6.5")
    p.add_argument("--pitch", type=float, default=0.93, help="below 1 = deeper (default 0.93)")
    p.add_argument("--slow", type=float, default=0.92, help="below 1 = slower (default 0.92)")
    p.add_argument("--echo", type=float, default=0.30, help="temple echo strength 0-0.6")
    p.add_argument("--drone", type=float, default=0.08, help="drone loudness, 0 for none")
    p.add_argument("--force", action="store_true", help="remake files that already exist")
    a = p.parse_args()
    if not shutil.which("ffmpeg"): sys.exit("ffmpeg not found; install it first")

    raw, chant, out = ROOT / "raw", ROOT / "chant", ROOT / "audio"
    raw.mkdir(exist_ok=True); out.mkdir(exist_ok=True)
    man_path = out / "manifest.json"
    manifest = json.loads(man_path.read_text()) if man_path.exists() else {}

    for v in load_verses():
        vid = v["id"]
        if a.only and vid not in a.only: continue
        stem = vid.replace(".", "_")
        dest = out / f"{stem}.mp3"
        if dest.exists() and not a.force:
            manifest[vid] = f"audio/{stem}.mp3"; continue
        voice = next((raw / f"{stem}{ext}" for ext in (".wav", ".mp3") if (raw / f"{stem}{ext}").exists()), None)
        if voice is None:
            if not a.voice_id:
                print(f"skip {vid}: no raw/{stem}.wav and no --voice-id"); continue
            voice = raw / f"{stem}.mp3"
            print(f"voice {vid} …", end=" ", flush=True)
            elevenlabs(script_for(v), voice, a.voice_id, a.model, v.get("tone", "serene"))
        c = chant / f"{stem}.mp3"
        print(f"processing {vid}", flush=True)
        divine(voice, c if c.exists() else None, dest, a)
        manifest[vid] = f"audio/{stem}.mp3"

    man_path.write_text(json.dumps(manifest, indent=1))
    print(f"done: {len(manifest)} verses in audio/manifest.json")

if __name__ == "__main__":
    main()
