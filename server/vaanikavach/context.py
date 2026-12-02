"""Context engine: what is being asked for, and what to do about it.

Two parts:

* Keyword spotting for money / OTP / urgency / secrecy / authority requests in
  Hindi, Marathi, English and romanised Hindi. Speech is transcribed in memory:
  Hindi and Marathi with the open Vakyansh wav2vec2 CTC models, English with
  Whisper (faster-whisper), routed by Whisper's language identification. A
  lexicon is then matched, with sound-alike matching for Devanagari so that
  recogniser spelling variants still hit. Only the matched categories are kept:
  transcripts are never stored or logged.
* A transparent, rule-based risk policy that combines the audio score with the
  keywords, the call's provenance and the handshake verdict, and returns a risk
  tier and a recommended action. The weights are a configurable policy, not a
  learned model: there is no labelled scam-call corpus to learn them from yet.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from functools import lru_cache

import numpy as np

from .config import ASR_MODEL, DEFAULT_THRESHOLDS, INDIC_ASR, SAMPLE_RATE

LEXICON: dict[str, list[str]] = {
    "money": [
        # English / romanised
        "money", "rupees", "rupee", "transfer", "payment", "upi", "account", "bank", "lakh", "lakhs", "thousand",
        "amount", "gpay", "google pay", "phonepe", "paytm", "wallet", "deposit", "paise", "paisa", "rupaye",
        "bhejo", "bhej do", "khata", "khate", "hazaar", "hazar",
        # Hindi
        "पैसे", "पैसा", "रुपये", "रुपए", "रुपया", "रुपे", "भेजो", "भेज दो", "भेजिए", "ट्रांसफर", "खाते", "खाता", "अकाउंट",
        "बैंक", "यूपीआई", "हजार", "लाख", "पेमेंट", "रकम",
        # Marathi
        "पाठव", "खात्यात", "बँक", "रक्कम", "ट्रान्सफर",
    ],
    "otp": [
        "otp", "o t p", "one time password", "pin", "cvv", "password", "verification code", "passcode", "kyc",
        "aadhaar", "aadhar",
        "ओटीपी", "ओ टी पी", "पिन", "पासवर्ड", "कोड", "सीवीवी", "केवाईसी", "आधार",
    ],
    "urgency": [
        "urgent", "urgently", "immediately", "right now", "emergency", "accident", "hospital", "arrest", "arrested",
        "jail", "kidnap", "kidnapped", "hurry", "quickly", "help me", "turant", "jaldi", "bachao",
        "तुरंत", "जल्दी", "जल्द", "इमरजेंसी", "एक्सीडेंट", "दुर्घटना", "अस्पताल", "हॉस्पिटल", "गिरफ्तार", "जेल", "अपहरण",
        "किडनैप", "मुसीबत", "बचाओ",
        "ताबडतोब", "लगेच", "लवकर", "अपघात", "रुग्णालय", "अटक", "तुरुंग", "संकट",
    ],
    "secrecy": [
        "don't tell", "do not tell", "dont tell", "keep it secret", "between us", "kisi ko mat batana", "mat batana",
        "किसी को मत बताना", "मत बताना", "किसी को नहीं बताना", "कोणाला सांगू नको", "सांगू नका",
    ],
    "authority": [
        "police", "customs", "cbi", "income tax", "courier", "parcel", "digital arrest", "court", "warrant",
        "narcotics",
        "पुलिस", "पोलीस", "सीबीआई", "कस्टम", "पार्सल", "आयकर", "कोर्ट", "वारंट",
    ],
}


def normalise(text: str) -> str:
    """Lower-case, NFC, drop the nukta and punctuation, collapse spaces."""
    t = unicodedata.normalize("NFC", unicodedata.normalize("NFD", text.lower()).replace("़", ""))
    t = re.sub(r"[^\w\sऀ-ॿ']", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# Sound-alike matching for Devanagari. Recognisers often write a word with a different vowel length, a missing
# half-letter or the wrong aspiration ("बेजो" for "भेजो", "रुप्ये" for "रुपये", "एकसीरेंट" for "एक्सीडेंट").
_FOLD = str.maketrans({"ख": "क", "घ": "ग", "छ": "च", "झ": "ज", "ठ": "ट", "ढ": "ड", "थ": "त", "ध": "द", "फ": "प",
                       "भ": "ब", "ण": "न", "ष": "स", "श": "स", "ळ": "ल", "ी": "ि", "ू": "ु", "ई": "इ", "ऊ": "उ",
                       "ॉ": "ा", "ॅ": "े", "ऑ": "आ", "ँ": "ं"})
_VIRAMA, _NASALS = "\u094d", "नमङञण"


def soft(word: str) -> str:
    """Spelling-tolerant form: nukta and virama dropped, aspiration and vowel length folded, and a half
    nasal before a consonant written as an anusvara. 'भेजो' and 'बेजो' give the same string."""
    w = unicodedata.normalize("NFD", word).replace("\u093c", "")
    out = []
    for i, ch in enumerate(w):
        if ch == _VIRAMA or ch == "\u0903":
            continue
        if ch in _NASALS and i + 1 < len(w) and w[i + 1] == _VIRAMA:
            out.append("ं")
            continue
        out.append(ch)
    return "".join(out).translate(_FOLD)


def _one_edit(a: str, b: str) -> bool:
    """True if ``a`` and ``b`` differ by exactly one substitution, insertion or deletion."""
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    return any(a == b[:i] + b[i + 1:] for i in range(len(b)))


@lru_cache(maxsize=1)
def _patterns() -> dict[str, list[tuple[str, re.Pattern, list[tuple[str, str]]]]]:
    """category -> (lexicon entry, exact regex, [(normalised word, soft form)] for Devanagari entries)."""
    out = {}
    for cat, words in LEXICON.items():
        pats = []
        for w in words:
            n = normalise(w)
            if re.search(r"[\u0900-\u097f]", n):
                pats.append((w, re.compile(re.escape(n)), [(t, soft(t)) for t in n.split()]))
            else:
                pats.append((w, re.compile(r"(?<![a-z])" + re.escape(n) + r"(?![a-z])"), []))
        out[cat] = pats
    return out


def _word_sounds_like(lex: tuple[str, str], tok: tuple[str, str]) -> bool:
    (_, l_soft), (_, t_soft) = lex, tok
    if len(l_soft) >= 4 and t_soft.startswith(l_soft):                 # same sounds; endings may follow
        return True
    # one wrong, missing or extra letter in a word of 5+ letters that starts with the same letter
    return len(l_soft) >= 5 and t_soft[:1] == l_soft[:1] and _one_edit(t_soft, l_soft)


def _sounds_like(lex: list[tuple[str, str]], tokens: list[tuple[str, str]]) -> bool:
    """All words of a lexicon entry appear, in order, as sound-alikes of consecutive tokens."""
    return any(all(_word_sounds_like(k, t) for k, t in zip(lex, tokens[i:i + len(lex)]))
               for i in range(len(tokens) - len(lex) + 1))


def spot_keywords(text: str, fuzzy: bool = True) -> dict[str, list[str]]:
    """Category -> lexicon entries found in ``text`` (exact match, plus sound-alike match for Devanagari)."""
    t = normalise(text)
    tokens = [(w, soft(w)) for w in t.split() if re.search(r"[\u0900-\u097f]", w)]
    hits = {}
    for cat, pats in _patterns().items():
        found = sorted({w for w, p, sk in pats if p.search(t) or (fuzzy and sk and _sounds_like(sk, tokens))})
        if found:
            hits[cat] = found
    return hits


@lru_cache(maxsize=1)
def _whisper():
    from faster_whisper import WhisperModel

    return WhisperModel(ASR_MODEL, device="cpu", compute_type="int8", cpu_threads=4)


@lru_cache(maxsize=2)
def _ctc(lang: str):
    from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor

    name = INDIC_ASR[lang]
    proc, model = Wav2Vec2Processor.from_pretrained(name), Wav2Vec2ForCTC.from_pretrained(name).eval()
    vocab = {i: t for t, i in proc.tokenizer.get_vocab().items()}
    return proc, model, vocab


def _ctc_transcribe(wav: np.ndarray, lang: str) -> str:
    """Greedy CTC decoding (collapse repeats, drop blanks)."""
    import torch

    proc, model, vocab = _ctc(lang)
    with torch.inference_mode():
        ids = model(**proc(wav, sampling_rate=SAMPLE_RATE, return_tensors="pt")).logits[0].argmax(-1).tolist()
    blank, out, prev = model.config.pad_token_id, [], None
    for i in ids:
        if i != prev and i != blank:
            out.append(vocab.get(i, ""))
        prev = i
    text = "".join(t for t in out if t not in ("<s>", "</s>", "<unk>", "<pad>")).replace("|", " ")
    return re.sub(r"\s+", " ", text).strip()


def transcribe(wav: np.ndarray, language: str | None = None) -> tuple[str, str]:
    """(text, language). ``wav``: mono float32 at 16 kHz. ``language`` = "hi", "mr" or "en" skips language ID.

    Routing: English -> Whisper; Hindi -> Hindi CTC model; Marathi -> Marathi CTC model. Whisper often confuses
    Hindi and Marathi (and labels them as other Indic languages) on short phone audio, so for any non-English
    result both Indic models are run and their transcripts are joined for keyword matching.
    """
    wav = wav.astype(np.float32)
    lang = language
    if lang is None:
        lang, _prob, _all = _whisper().detect_language(wav)
    if lang == "en":
        segments, _ = _whisper().transcribe(wav, language="en", beam_size=1, vad_filter=True, temperature=0.0,
                                            condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segments).strip(), "en"
    if language in INDIC_ASR:
        return _ctc_transcribe(wav, language), language
    return " ".join(_ctc_transcribe(wav, lg) for lg in INDIC_ASR), lang


# ---------------------------------------------------------------------------------------------- policy
@dataclass
class Policy:
    """Client-configurable thresholds and weights (risk points on the 0-100 scale)."""
    medium: float = DEFAULT_THRESHOLDS["medium"]
    high: float = DEFAULT_THRESHOLDS["high"]
    money: float = 15.0
    otp: float = 20.0                           # nobody legitimate needs your OTP read out on a call
    urgency: float = 8.0
    secrecy: float = 8.0
    authority: float = 5.0
    voice_match_unknown_number: float = 15.0    # sounds like a protected contact, but not from their number
    unverified_floor: float = 55.0              # contact's phone is idle and silent: at least "medium"
    mode: str = "consumer"                      # or "enterprise"


@dataclass
class Decision:
    audio_risk: float
    risk: float
    tier: str
    action: str
    pre_transaction_warning: bool
    reasons: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        return asdict(self)


ACTIONS = {
    "consumer": {
        "low": "No action needed.",
        "medium": "Be careful. Ask something only they would know, or call back on the saved number.",
        "high": "Hang up and call back on the saved number.",
    },
    "enterprise": {
        "low": "Continue as normal.",
        "medium": "Require step-up authentication (MFA) before any transaction.",
        "high": "Block the transaction and escalate to a supervisor.",
    },
}


def decide(audio_risk: float, keywords: dict[str, list[str]], policy: Policy | None = None, *,
           unknown_number: bool = False, voice_match: str | None = None,
           handshake_verdict: str | None = None) -> Decision:
    """Combine the evidence into one risk score, a tier and an action."""
    p = policy or Policy()
    risk, reasons = float(audio_risk), [f"audio forensics score {audio_risk:.0f}/100"]
    asks_money = bool(keywords.get("money") or keywords.get("otp"))
    for cat, pts, why in (("money", p.money, "money is being requested"), ("otp", p.otp, "an OTP, PIN or password is being requested"),
                          ("urgency", p.urgency, "urgency language detected"), ("secrecy", p.secrecy, "secrecy language detected"),
                          ("authority", p.authority, "authority language detected")):
        if keywords.get(cat):
            risk += pts
            reasons.append(why)
    if voice_match and unknown_number:
        risk += p.voice_match_unknown_number
        reasons.append(f"voice resembles protected contact '{voice_match}' but the number is not theirs")

    who = f"'{voice_match}'" if voice_match else "the contact"
    if handshake_verdict in ("denied", "invalid"):
        risk = 100.0
        reasons.append(f"{who} says this is not them (answer from their own phone)" if handshake_verdict == "denied"
                       else "the verification reply failed its signature check: possible attack on the check itself")
    elif handshake_verdict == "not_this_device":
        risk = max(risk, p.unverified_floor)
        reasons.append(f"the phone of {who} is idle and they have not confirmed yet: caller unverified")
    elif handshake_verdict == "confirmed":
        risk = min(risk, 20.0)
        reasons.append("identity confirmed by the contact's own phone")

    risk = float(np.clip(risk, 0.0, 100.0))
    tier = "high" if risk >= p.high else "medium" if risk >= p.medium else "low"
    return Decision(audio_risk=round(float(audio_risk), 1), risk=round(risk, 1), tier=tier,
                    action=ACTIONS[p.mode if p.mode in ACTIONS else "consumer"][tier],
                    pre_transaction_warning=asks_money and tier != "low", reasons=reasons)
