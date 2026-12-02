"""Build one manifest of every clip used for training, calibration and testing.

Splits
  train  ASVspoof 2019 LA train subset (English, attacks A01-A06)
         + FLEURS train (Hindi, Marathi genuine) + MMS/Piper train clips
  dev    ASVspoof dev subset + FLEURS dev + MMS/Piper dev clips  (calibration, fusion)
  test   ASVspoof eval subset (unseen attacks A07-A19) + FLEURS test (hi, mr, te)
         + MMS/Piper/Kokoro test clips, tagged by how "unseen" they are:
           seen           same TTS system and voice as in training, new sentences
           unseen_voice   Piper voices / speaker ids never used in training
           unseen_system  Kokoro (never used in training)
           unseen_lang    Telugu (language never used in training)
"""
from __future__ import annotations

import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # run from anywhere

import csv
import random
from pathlib import Path

from vaanikavach.config import DATA_DIR

SEED = 2026
FLEURS_PICK = {("hi_in", "train"): 1000, ("mr_in", "train"): 1000, ("hi_in", "dev"): 239, ("mr_in", "dev"): 300,
               ("hi_in", "test"): 418, ("mr_in", "test"): 500, ("te_in", "test"): 400}
LANG = {"hi_in": "hi", "mr_in": "mr", "te_in": "te"}
COLS = ["clip_id", "path", "label", "source", "system", "lang", "split", "group", "speaker", "gender"]


def main() -> None:
    rng = random.Random(SEED)
    rows: list[dict] = []

    asv = DATA_DIR / "asvspoof19"
    missing = 0
    for r in csv.DictReader(open(asv / "subset_manifest.tsv"), delimiter="\t"):
        p = asv / r["file"]
        if not p.exists():
            missing += 1
            continue
        split = {"train": "train", "dev": "dev", "eval": "test"}[r["split"]]
        rows.append(dict(clip_id=p.stem, path=str(p), label=int(r["label"] == "spoof"), source="asvspoof19",
                         system=r["attack"] if r["label"] == "spoof" else "bonafide", lang="en", split=split,
                         group="asv_eval" if split == "test" else "", speaker=r["speaker"], gender=""))
    print("ASVspoof files missing on disk:", missing)

    for (lang, split), n in FLEURS_PICK.items():
        items = list(csv.reader(open(DATA_DIR / "fleurs" / lang / f"{split}.tsv", encoding="utf8"), delimiter="\t",
                                quoting=csv.QUOTE_NONE))
        rng.shuffle(items)
        for it in items[:n]:
            p = DATA_DIR / "fleurs" / lang / split / it[1]
            if p.exists():
                rows.append(dict(clip_id=f"fleurs_{lang}_{p.stem}", path=str(p), label=0, source="fleurs",
                                 system="bonafide", lang=LANG[lang], split=split,
                                 group="real_" + LANG[lang] if split == "test" else "", speaker="",
                                 gender=it[6].strip().lower()))

    synth: list[dict] = []
    for system in ("mms", "piper", "kokoro"):
        man = DATA_DIR / "synth" / system / "manifest.tsv"
        if man.exists():
            synth += [dict(r, _dir=str(man.parent)) for r in csv.DictReader(open(man, encoding="utf8"), delimiter="\t")]
    seen_voices = {r["voice"] for r in synth if r["split"] in ("train", "dev")}
    for r in synth:
        if r["split"] != "test":
            group = ""
        elif r["lang"] == "te_in":
            group = "unseen_lang"
        elif r["system"] == "kokoro":
            group = "unseen_system"
        elif r["voice"] not in seen_voices:
            group = "unseen_voice"
        else:
            group = "seen"
        rows.append(dict(clip_id=Path(r["file"]).stem, path=str(Path(r["_dir"]) / r["file"]), label=1,
                         source=r["system"], system=r["voice"], lang=LANG[r["lang"]], split=r["split"], group=group,
                         speaker=r["voice"], gender=""))

    out = DATA_DIR / "manifest.tsv"
    with open(out, "w", encoding="utf8", newline="") as fh:
        w = csv.DictWriter(fh, COLS, delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    c = Counter((r["split"], r["source"], r["lang"], r["label"], r["group"]) for r in rows)
    for k in sorted(c):
        print(k, c[k])
    print("total", len(rows), "->", out)


if __name__ == "__main__":
    main()
