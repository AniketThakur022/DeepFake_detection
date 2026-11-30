import numpy as np

from vaanikavach.context import Policy, decide, normalise, spot_keywords
from vaanikavach.features import prosody
from vaanikavach.metrics import cllr, eer, min_dcf, rates_at


def test_eer_known_values():
    rng = np.random.default_rng(0)
    y = np.r_[np.zeros(4000), np.ones(4000)]
    s = np.r_[rng.normal(0, 1, 4000), rng.normal(2, 1, 4000)]
    assert abs(eer(s, y)[0] - 0.1587) < 0.01                    # d' = 2  ->  EER = Phi(-1)
    assert eer(np.r_[np.zeros(5), np.ones(5)], np.r_[np.zeros(5), np.ones(5)])[0] == 0.0
    assert eer(np.r_[np.ones(5), np.zeros(5)], np.r_[np.zeros(5), np.ones(5)])[0] == 1.0


def test_min_dcf_bounds_and_cllr():
    y = np.r_[np.zeros(100), np.ones(100)]
    perfect = np.r_[np.full(100, -5.0), np.full(100, 5.0)]
    assert min_dcf(perfect, y) == 0.0
    assert abs(min_dcf(np.zeros(200), y) - 1.0) < 1e-9          # no information -> normalised cost 1
    assert cllr(perfect, y) < 0.02 and abs(cllr(np.zeros(200), y) - 1.0) < 1e-9
    r = rates_at(perfect, y, 0.0)
    assert r["false_alarm_rate"] == 0.0 and r["miss_rate"] == 0.0


def test_keywords_hindi_marathi_english_hinglish():
    assert set(spot_keywords("मम्मी तुरंत पचास हज़ार रुपये भेजो, किसी को मत बताना")) == {"money", "urgency", "secrecy"}
    assert set(spot_keywords("आई, मला ताबडतोब पैसे पाठव, अपघात झाला आहे")) == {"money", "urgency"}
    assert set(spot_keywords("Please share the OTP right now, this is the police")) == {"otp", "urgency", "authority"}
    assert set(spot_keywords("beta jaldi paise bhejo")) == {"money", "urgency"}


def test_keywords_no_false_hits_on_substrings_or_small_talk():
    assert spot_keywords("I will spin the wheel, my opinion is to keep hoping") == {}
    assert spot_keywords("आज मौसम बहुत अच्छा है और हम पार्क जा रहे हैं") == {}
    assert normalise("हज़ार") == normalise("हजार")


def test_policy_tiers_and_overrides():
    assert decide(10, {}).tier == "low"
    d = decide(35, {"money": ["rupees"], "urgency": ["urgent"]}, unknown_number=True, voice_match="Maa")
    assert d.tier == "high" and d.pre_transaction_warning and d.risk == 73.0     # 35 + 15 + 8 + 15
    otp = decide(13, {"otp": ["otp"], "money": ["bank"], "urgency": ["right now"]}, unknown_number=True)
    assert otp.tier == "medium" and otp.pre_transaction_warning                    # missed by audio, caught by context
    assert decide(3, {"otp": ["otp"]}).tier == "low"                               # e.g. a genuine delivery call
    assert decide(5, {}, handshake_verdict="denied").risk == 100.0
    assert decide(5, {}, handshake_verdict="invalid").tier == "high"
    assert decide(95, {}, handshake_verdict="confirmed").tier == "low"
    unverified = decide(10, {}, handshake_verdict="not_this_device")
    assert unverified.risk == 55.0 and unverified.tier == "medium"                 # unverified, not proven fake
    ent = decide(80, {}, Policy(mode="enterprise"))
    assert "supervisor" in ent.action
    assert decide(50, {}, Policy(medium=60, high=90)).tier == "low"      # thresholds are configurable


def test_prosody_features_shape_and_silence(tone_speechlike):
    f = prosody.extract(tone_speechlike)
    assert f.shape == (len(prosody.FEATURES),)
    assert 0.5 < f[prosody.FEATURES.index("voiced_frac")] <= 1.0
    silent = prosody.extract(np.zeros(32_000, np.float32))
    assert silent.shape == f.shape                                        # no crash on silence; NaNs allowed


def test_sound_alike_matching_recovers_recogniser_spellings():
    # spellings produced by speech recognisers for the Hindi and Marathi scam scripts
    hi = spot_keywords("मेरा एकसीरेंट होगया है मैं असपताल में हूँ मुजे तुरन्त प्चास हाजार रुप्ये बेजो")
    assert {"money", "urgency"} <= set(hi) and "एक्सीडेंट" in hi["urgency"] and "भेजो" in hi["money"]
    mr = spot_keywords("माझा अपघा झाला आहे मला ताबडतो पन्नास हजर रुपे पाठो")
    assert {"money", "urgency"} <= set(mr)
    assert spot_keywords("माझा अपघा झाला आहे", fuzzy=False) == {}          # exact matching alone misses it


def test_sound_alike_matching_stays_off_common_words():
    for benign in ("स्केटर सॉकेट में गिर गया", "कराटे और कार्टून", "बैक्टीरिया पर शोध", "रफ्तार बढ़ गई", "फिनलैंड की यात्रा",
                   "हे अंतर्गत आहे आणि तरंग उठले", "तो झाला आणि गेला"):
        assert spot_keywords(benign) == {}, benign
