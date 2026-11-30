"""Download the public data used by the prototype.

* FLEURS (Google, CC BY 4.0): genuine read speech in Hindi, Marathi, Telugu.
* ASVspoof 2019 LA (ODC-By): a seeded SUBSET fetched file-by-file from the
  official zip on Edinburgh DataShare using HTTP range requests, so the full
  7.6 GB archive is never downloaded.

Nothing downloaded here is committed to git.
"""
from __future__ import annotations

import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # run from anywhere

import argparse
import random
import tarfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from huggingface_hub import hf_hub_download
from remotezip import RemoteZip

from vaanikavach.config import DATA_DIR

ASV_URL = "https://datashare.ed.ac.uk/server/api/core/bitstreams/a9f87c35-f055-4015-80e2-2fdff0d46269/content"
FLEURS = {"hi_in": ["train", "dev", "test"], "mr_in": ["train", "dev", "test"], "te_in": ["dev", "test"]}
ASV_PLAN = {  # split -> (bona fide count, spoof per attack)
    "train": ("ASVspoof2019.LA.cm.train.trn.txt", 1500, 250),
    "dev": ("ASVspoof2019.LA.cm.dev.trl.txt", 400, 100),
    "eval": ("ASVspoof2019.LA.cm.eval.trl.txt", 1000, 100),
}


def fleurs() -> None:
    for lang, splits in FLEURS.items():
        out = DATA_DIR / "fleurs" / lang
        out.mkdir(parents=True, exist_ok=True)
        for split in splits:
            tsv = hf_hub_download("google/fleurs", f"data/{lang}/{split}.tsv", repo_type="dataset")
            (out / f"{split}.tsv").write_bytes(Path(tsv).read_bytes())
            if (out / split).is_dir() and any((out / split).iterdir()):
                print("have", lang, split)
                continue
            tar = hf_hub_download("google/fleurs", f"data/{lang}/audio/{split}.tar.gz", repo_type="dataset")
            with tarfile.open(tar) as t:
                t.extractall(out, filter="data")
            print("extracted", lang, split, flush=True)


def asvspoof(workers: int = 8, seed: int = 2026) -> None:
    out = DATA_DIR / "asvspoof19"
    out.mkdir(parents=True, exist_ok=True)
    with RemoteZip(ASV_URL, timeout=120) as z:
        for n in z.namelist():
            if "cm_protocols" in n and n.endswith(".txt"):
                z.extract(n, out)
    rng = random.Random(seed)
    wanted: list[tuple[str, str]] = []  # (zip member, split)
    manifest_lines = ["split\tfile\tspeaker\tattack\tlabel"]
    for split, (proto, n_bona, n_per_attack) in ASV_PLAN.items():
        rows = [l.split() for l in (out / "LA/ASVspoof2019_LA_cm_protocols" / proto).read_text().splitlines()]
        groups = defaultdict(list)
        for spk, utt, _, attack, label in rows:
            groups[attack if label == "spoof" else "bonafide"].append((spk, utt, attack, label))
        for key in sorted(groups):
            items = sorted(groups[key])
            rng.shuffle(items)
            for spk, utt, attack, label in items[: n_bona if key == "bonafide" else n_per_attack]:
                member = f"LA/ASVspoof2019_LA_{split}/flac/{utt}.flac"
                wanted.append((member, split))
                manifest_lines.append(f"{split}\t{member}\t{spk}\t{attack}\t{label}")
    (out / "subset_manifest.tsv").write_text("\n".join(manifest_lines) + "\n")
    todo = [m for m, _ in wanted if not (out / m).exists()]
    print(f"ASVspoof subset: {len(wanted)} files, {len(todo)} to fetch", flush=True)

    def fetch(chunk: list[str]) -> int:
        with RemoteZip(ASV_URL, timeout=120) as z:
            for m in chunk:
                for attempt in range(4):
                    try:
                        z.extract(m, out)
                        break
                    except Exception as e:  # network hiccup: retry
                        if attempt == 3:
                            print("FAILED", m, e, flush=True)
        return len(chunk)

    chunks = [todo[i::workers] for i in range(workers)]
    with ThreadPoolExecutor(workers) as ex:
        done = sum(ex.map(fetch, [c for c in chunks if c]))
    print("fetched", done, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["fleurs", "asvspoof"], default=None)
    a = ap.parse_args()
    if a.only in (None, "asvspoof"):
        asvspoof()
    if a.only in (None, "fleurs"):
        fleurs()
