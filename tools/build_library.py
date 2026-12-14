#!/usr/bin/env python3
"""
Build library.json: all verses of the Bhagavad Gita for the app.

Inputs
  source/verse.json   Devanagari text from github.com/gita/gita (Unlicense). Only the Sanskrit
                      text is used; its word meanings and transliteration are NOT used.
  tools/meanings/chNN.json   English meanings written for this project, {"2.47": "...", ...}
  tools/meanings_ml/*.json   Malayalam meanings written for this project (optional, any verses)
Output
  library.json        [{"id","c","v","sp","dev","iast","mls","en","ml"?}, ...]  mls = the Sanskrit in Malayalam script  one verse per line

Run: python3 tools/build_library.py      (needs: pip install indic_transliteration)
"""
import json, re, sys
from pathlib import Path
from indic_transliteration import sanscript
from indic_transliteration.sanscript import transliterate

ROOT = Path(__file__).resolve().parent.parent

SPEAKER_RE = re.compile(r"^\s*(धृतराष्ट्र\s*उवाच|स[ञं]\s*जय\s*उवाच|संजय\s*उवाच|सञ्जय\s*उवाच|अर्जुन\s*उवाच|श्रीभगवानुवाच|श्री\s*भगवानुवाच)\s*")
SPEAKER_OF = [("धृतराष्ट्र", "Dhritarashtra"), ("जय", "Sanjaya"), ("अर्जुन", "Arjuna"), ("भगवान", "Krishna")]

def clean(dev):
    sp = None
    m = SPEAKER_RE.match(dev)
    if m:
        sp = next(name for key, name in SPEAKER_OF if key in m.group(1))
        dev = dev[m.end():]
    lines = [l.strip() for l in dev.strip().split("\n") if l.strip()]
    text = " ".join(lines)
    text = re.sub(r"[।॥|]+\s*[\d०-९]+\.[\d०-९]+\s*[।॥|]+", "", text)   # verse number like ।।1.47।।
    text = re.sub(r"\s+", " ", text).strip()
    text = text.replace("\u0943\u093c", "\u0944").replace("\u093c", "")                        # stray nukta (no nukta in Sanskrit)
    text = re.sub(r"\u094d([\u093e-\u094c])([\u0915-\u0939])", "\u094d\\2\\1", text)  # vowel sign typed before conjunct consonant
    halves = [h.strip() for h in re.split(r"[।॥]+", text) if h.strip()]
    return sp, halves

CHILLU = {"ന": "ൻ", "ണ": "ൺ", "ല": "ൽ", "ള": "ൾ", "ര": "ർ"}
def modern_ml(t):
    """Write Malayalam-script Sanskrit the way modern Malayalam books do: chillu letters for a
    consonant with no vowel at the end of a word, ർ before another consonant, and ം for a final m."""
    t = re.sub(r"ര്(?=[ക-ഹ])(?!യ)", "ർ", t)
    t = re.sub(r"([നണലളര])്(?=$|[\s/])", lambda m: CHILLU[m.group(1)], t)
    t = re.sub(r"മ്(?=$|[\s/])", "ം", t)
    return t

def main():
    src = json.loads((ROOT / "source" / "verse.json").read_text(encoding="utf-8"))
    meanings = {}
    for f in sorted((ROOT / "tools" / "meanings").glob("ch*.json")):
        meanings.update(json.loads(f.read_text(encoding="utf-8")))
    meanings_ml = {}
    for f in sorted((ROOT / "tools" / "meanings_ml").glob("*.json")):
        meanings_ml.update(json.loads(f.read_text(encoding="utf-8")))
    out, speaker, last_ch, missing = [], None, None, []
    for r in sorted(src, key=lambda r: (r["chapter_number"], r["verse_number"])):
        c, v = r["chapter_number"], r["verse_number"]
        if c != last_ch: speaker, last_ch = None, c
        sp, halves = clean(r["text"])
        speaker = sp or speaker
        vid = f"{c}.{v}"
        iast = [transliterate(h, sanscript.DEVANAGARI, sanscript.IAST) for h in halves]
        mls = [modern_ml(transliterate(h, sanscript.DEVANAGARI, sanscript.MALAYALAM)) for h in halves]
        en = meanings.get(vid, "")
        if not en: missing.append(vid)
        out.append({"id": vid, "c": c, "v": v, "sp": speaker or "", "dev": " / ".join(halves), "iast": " / ".join(iast), "mls": " / ".join(mls), "en": en})
        if vid in meanings_ml: out[-1]["ml"] = meanings_ml[vid]
    body = "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n]\n"
    (ROOT / "library.json").write_text(body, encoding="utf-8")
    print(f"{len(out)} verses, {len(out) - len(missing)} with meanings, {len(body)//1024} KB")
    if missing: print("missing meanings:", " ".join(missing[:40]), "…" if len(missing) > 40 else "")

if __name__ == "__main__":
    main()
