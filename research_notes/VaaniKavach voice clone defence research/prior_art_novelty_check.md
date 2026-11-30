# Prior-art and novelty check for five candidate voice-clone-call defences (A–E), as of 30 November 2026

Conventions used throughout:
- **VERIFIED** = I opened the URL in this session and the quoted words were read from the page/PDF text.
- **PARTIALLY VERIFIED** = bibliographic data confirmed from a primary index, but the page with the abstract did not render; the quote comes from a search-engine snippet of that page.
- **NOT VERIFIED** = seen only in search results, or the page returned an error; listed with URL so it can be checked by hand.
- Quotes are verbatim. Patent text for Chinese patents is Google Patents' machine translation.
- "Not found" always means "not found after the searches listed in the search log", never "does not exist".

---

## Key question 1 — For each of A–E: what is the closest prior work, and which elements are covered vs not covered?

### Takeaway
None of the five ideas is cleanly new. A is already shipped (Google, June 2026) and patented/published in several forms since 2013; D's core (Lombard reflex to an injected stimulus as phone liveness) is in a 2011 IBM patent and a 2025 IEEE S&P paper; B and E are partially covered; C is the only idea for which no direct match was found, but its nearest neighbours are close and recent.

### Cited Findings

#### Idea A — silent automated call-back / out-of-band presence attestation — verdict: ALREADY DONE (peer-to-peer and enterprise variants both shipped; residual gaps are narrow)

- **Google, "How Android helps keep you safe from impersonation scams with fake call detection"**, Eric Lynch, Troy Kensinger, Oren Schetrit, 2 June 2026. VERIFIED. Shipped product that automatically queries the impersonated contact's own phone during the call: "If a scammer tries to impersonate your contact, that initial confirmation signal will be missing. Your device will instantly notice this and ping your contact's actual device to double-check. If their real device says, "I'm not making a call right now," you'll get a warning on your screen advising you to hang up immediately." — [Google blog](https://blog.google/security/android-fake-call-detection/)
- Same post, automatic and silent: "This feature is on by default and works automatically behind the scenes." and "their device sends a silent confirmation signal in real time to your device to verify the call is legitimate and truly coming from the contact’s device." — [Google blog](https://blog.google/security/android-fake-call-detection/)
- Same post, explicitly framed as a voice-clone defence: "giving you an extra layer of defense against sophisticated AI-voice cloning scams" and Google calls it "an industry-first protection that can detect and flag suspected spoofed calls when your contact and you are both using Phone by Google". — [Google blog](https://blog.google/security/android-fake-call-detection/)
- Same post, transport and requirements: "Because this digital handshake uses end-to-end encrypted Rich Communication Services (RCS) technology, it is completely private." Footnote: "Available on Android 12+ devices with Phone by Google, Contacts, and Google Messages installed. Requires RCS capability in Google Messages. Both contact and call recipient must use Phone by Google." — [Google blog](https://blog.google/security/android-fake-call-detection/)
- Same post, open to third parties: "we built this feature on top of Rich Communication Services (RCS) , an open standard – making it possible for other apps and device manufacturers to adopt this technology." — [Google blog](https://blog.google/security/android-fake-call-detection/)
- Press confirmation of the mechanism (3 June 2026). VERIFIED: "the recipient's device checks with the actual phone associated with that contact." — [Analytics India Magazine](https://analyticsindiamag.com/ai-news/googles-new-feature-verifies-calls-to-stop-ai-impersonation-scams)
- Press confirmation that it is not audio-based (3 June 2026, updated 5 Oct 2026). VERIFIED: "Fake Call Detection does not analyze audio at all." and "It only functions when both the caller and the recipient are using Phone by Google." — [Notebookcheck](https://www.notebookcheck.net/android-fake-call-detection-google-uses-rcs-to-stop-ai-scams.1314360.0.html)
- **Enterprise variant is also shipped — Google "Verified financial calls"** (Android help page, opened Nov 2026). VERIFIED: "When your bank calls, your Android phone can automatically ask your bank's official app for verification." If the bank cannot confirm: "Your Android phone automatically ends the call to help prevent a potential scam." — [Android Help](https://support.google.com/android/answer/17080867)
- **Enterprise variant, earlier and manual — Monzo "call status"**, Priyesh Patel, 6 Sept 2023. VERIFIED: "If you’re on a call and open the Monzo app, you should see a banner at the top of the home tab." The user must open the app; it is not automatic. — [Monzo blog](https://monzo.com/blog/2023/09/06/making-it-clear-when-were-on-a-call-with-you/)
- **Patent — US 11,005,989 B1, "Validating automatic number identification data"**, inventor Bjorn Markus Jakobsson, assignee RightQuestion LLC, priority 7 Nov 2013, granted 11 May 2021. VERIFIED. Callee asks a verification service, which messages the device that owns the displayed number over a second channel, and that device answers automatically: "Using a second communications channel, a message to a device associated with the observed caller ID is transmitted." and "a component on the phone is configured to intercept or receive the message and initiate a response to the verification service provider". — [Google Patents](https://patents.google.com/patent/US11005989B1/en)
- Same patent, the reply contains call state, including "no call": "the call information includes one or more of: invalid number, unknown number, no call in progress, the call start time (if there is a call in progress), the phone number for the current call, and a score indicating the validity of the number". Dependent claims cover keys and timestamps: "wherein the value is generated based at least in part on one of symmetric key cryptography and asymmetric key cryptography" and "a timestamp associated with the call and a called phone number". — [Google Patents](https://patents.google.com/patent/US11005989B1/en)
- **Patent — US 11,070,667 B2, "Detecting a spoofed call"**, Barrett Kreiner and Ryan Schaub, AT&T Intellectual Property I LP, priority 5 Dec 2018, granted 20 July 2021. VERIFIED. Network-side version of the same presence test: the system identifies a spoofed call based on "whether a caller party user equipment associated with a caller identification number (caller ID number) is in an “idle” status", and "the spoofing detector 810 can send a query message (e.g., using SIP messaging protocol) to network elements". — [Google Patents](https://patents.google.com/patent/US11070667B2/en)
- **Paper — CEIVE**, Haotian Deng, Weicheng Wang, Chunyi Peng (Purdue), MobiCom 2018. VERIFIED. Callee-only app that infers whether the real number owner is actually in the call: "Given an incoming call, Ceive leverages a callback session and its associated call signaling observed at the phone to infer the call state of the other party. It further compares with the anticipated call state, thus quickly verifying whether the incoming call comes from the originating number." — [MobiCom 2018 PDF](https://www.cs.purdue.edu/homes/chunyi/pubs/mobicom18-deng.pdf)
- **Paper — Caller ID Verification (CIV), "Spoofing Against Spoofing"**, Shen Wang, Mahshid Delavar, Muhammad Ajmal Azad, Farshad Nabizadeh, Steve Smith, Feng Hao, arXiv 2306.06198, 2023. VERIFIED. Automated challenge–response to the real number owner's phone: "Bob’s CIV calls back the number on the caller ID display and transmits a random 𝑛-digit number as a challenge 𝑐" and "The CIV on the caller’s phone will process the challenge automatically." — [arXiv 2306.06198](https://arxiv.org/pdf/2306.06198)
- **Paper — AuthentiCall**, Bradley Reaves, Logan Blue, Hadi Abdullah, Luis Vargas, Patrick Traynor, Thomas Shrimpton, USENIX Security 2017. VERIFIED (abstract page). Cryptographic caller authentication over a data side channel: "AuthentiCall not only cryptographically authenticates both parties on the call, but also provides strong guarantees of the integrity of conversations made over traditional phone networks." and it allows "users to ignore calls claiming a particular Caller ID that are unable or unwilling to provide proof of that assertion". — [USENIX Security 2017](https://www.usenix.org/conference/usenixsecurity17/technical-sessions/presentation/reaves)
- **Paper that states idea A as a research direction for deepfake calls** — Guy Frankovits and Yisroel Mirsky, "Discussion Paper: The Threat of Real Time Deepfakes", WDC '23 workshop, arXiv 2306.02487, 4 June 2023. VERIFIED: "a real-time deepfake caller could be revealed by simply determining the caller’s origin or by verifying the status of the supposed caller (e.g., can we verify that the true individual is in a call right now?)" — [arXiv 2306.02487](https://arxiv.org/pdf/2306.02487)
- **Paper — CallShield**, Mouna Rabh, Yazan Boshmaf, Mashael Alsabah, Shammur Chowdhury, Mohamed Hefeeda, Issa Khalil, arXiv 2601.09327, 14 Jan 2026. VERIFIED (abstract). Trusted-contact authentication, but in-band and not a third-device query: "the first caller identity authentication system that operates entirely at the audio layer" and it "relies on pairwise shared secrets among trusted contacts". — [arXiv 2601.09327](https://arxiv.org/abs/2601.09327)
- **STIR/SHAKEN** authenticates the number at carrier level, not the person, and has coverage limits; as summarised in the CIV paper (VERIFIED): "STIR/SHAKEN relies on a public key infrastructure (PKI) to manage digital certificates" and "it only works with IP-based systems (e.g., SIP), leaving the traditional non-IP systems (e.g., SS7) unprotected". — [arXiv 2306.06198](https://arxiv.org/pdf/2306.06198)
- **Apple iMessage Contact Key Verification** is not a call defence (page dated 7 May 2026). VERIFIED: "iMessage Contact Key Verification isn't designed to prevent fraud such as phishing or other text message-based scams." — [Apple Support](https://support.apple.com/en-us/118246)
- **Consumer "verify caller" apps exist, mostly manual.** GetTrusted by LastID (App Store listing, version 2.0.0). VERIFIED: "Tap "Verify Caller" during any call." and "If they can't verify, you'll know before it's too late." The listing does not say whether the other phone answers automatically. — [App Store](https://apps.apple.com/es/app/gettrusted/id6747593381)
- Other consumer apps seen only in search results — NOT VERIFIED: Trust Onion, rotating codewords the caller must say aloud ([Help Net Security](https://www.helpnetsecurity.com/?p=389730)); Kin Verify, described in a search snippet as "one tap to ask the real person" (listing returned 404: [App Store](https://apps.apple.com/app/kin-verify/id6763321409)); OurSecretPhrase, paired-device phrase ([site](https://oursecretphrase.com/)); Truecaller Family Protection, an admin can end scam calls for relatives, no identity check ([TechCrunch](https://www.techcrunch.com/2025/12/09/truecaller-now-lets-users-protect-households-from-scam-calls/)).
- Samsung is reported (from code strings, November 2026) to be preparing a similar "Caller device check". NOT VERIFIED, page returned 403. — [Android Authority](https://androidauthority.com/samsung-one-ui-phone-fake-call-scam-3735478)
- Earlier academic and carrier-level relatives, NOT VERIFIED beyond bibliographic data: CallerDec, Mustafa, Xu, Sadeghi, Schulz, "You Can Call but You Can't Hide: Detecting Caller ID Spoofing Attacks", DSN 2014, pp. 168–179 (title/authors/venue confirmed, mechanism not read) — [repository record](https://scholarcommons.sc.edu/csce_facpub/178); AB Handshake operator-to-operator call validation — [vendor page](https://abhandshake.com/ab-handshake-call-validation); GSMA/UK Finance "Scam Signal" API, which lets banks correlate a payment with a live call — [GSMA](https://www.gsma.com/solutions-and-impact/technologies/security/scams/gsma_study/scam-signal/).

Coverage map for A:

| Element of idea A | Covered by |
|---|---|
| Receiver's phone automatically queries the impersonated person's own phone mid-call | Google fake call detection (2026); Jakobsson patent (2013 priority, via a service); CIV (2023) |
| Reply is the device's call state ("not making a call" / "no call in progress") | Google (2026); Jakobsson patent; AT&T patent (network side); CEIVE (inferred) |
| Silent, automatic, seconds, no hang-up | Google (2026); CIV; CEIVE |
| Cryptographic keys, nonce/timestamp | Jakobsson dependent claims; AuthentiCall; Google (E2EE RCS, protocol details not published) |
| Works regardless of voice quality (no audio analysis) | Google (2026), stated by Notebookcheck |
| Enterprise variant (ask the bank's app) | Google Verified financial calls (2026, automatic); Monzo (2023, manual) |
| Trigger = caller merely claims to be / sounds like a contact, from an unknown or different number | NOT found in a shipped system; suggested without a system by Frankovits & Mirsky (2023) |
| Positive answer bound to this callee ("yes — on a call with you") | Jakobsson patent returns "the phone number for the current call"; Google's first signal is sent by the caller's device to the callee |
| Works across Android and iPhone, or without a specific dialer | NOT found |

#### Idea B — "sounds-like-but-isn't" alarm — verdict: PARTIALLY DONE (the voice-match × number-match matrix is patented since 2014, but with the opposite interpretation; the clone-alarm reading was not found)

- **Patent — US 9,906,642 B2, "Identity identification method and apparatus and communication terminal"**, inventor Wentao Jing, ZTE Corp, priority 20 June 2014, granted 27 Feb 2018. VERIFIED. The phone stores contact voiceprints and reacts to exactly the "voice matches a contact, number does not" case: "if the voiceprint matches, but the number does not match, a prompt is given to the user", with the example prompt "please note that XXX is using a new number to talk with you". It treats this as benign. — [Google Patents](https://patents.google.com/patent/US9906642B2/en)
- Same patent, the opposite cell is the one treated as suspicious: "if the voiceprint does not match, but the number matches, a prompt is given to the user", example "please note that the caller talking with you now is not XXX". — [Google Patents](https://patents.google.com/patent/US9906642B2/en)
- **Patent — CN103700371A, "Voiceprint identification-based incoming call identity identification system and identification method"**, Ma Shidian, Han Mou, Zhao Hongjie, Wang Shaohua, Jiangsu University, priority 13 Dec 2013, published 2 April 2014. VERIFIED (machine translation): the device "compares the acoustic features of the caller with the voiceprint models of known contacts stored in advance one by one during the call" so that "when a known contact uses an unrecorded phone number in a different communication device to talk to the owner of the phone, the caller's voice can be used to assist in identifying his identity." — [Google Patents](https://patents.google.com/patent/CN103700371A/en)
- **Patent application — US 2024/0089371 A1 (granted as US 12,401,744 B2), "Defensive deepfake for detecting live deepfaked audio and video"**, Sanjay Lohar et al., Bank of America, priority 9 Sept 2022. VERIFIED. Compares a live caller against a stored baseline of the claimed person plus synthetic exemplars: "the program may compare the telephonic voice, in real-time, to the voice baseline and the deepfake voices." It discusses a call from "an unknown number, not associated with the target individual" and notes "Malicious actors may be able to spoof a caller-ID display." It does not use "voice matches + number wrong" as the alarm rule. — [Google Patents](https://patents.google.com/patent/US20240089371A1/en)
- **Patent — US 11,423,926 B2, "Real-time voice phishing detection"**, Ewald Enzinger and Robert O. Robson, Eduworks Corp, priority 20 Dec 2019, granted 23 Aug 2022. VERIFIED. Trusted-speaker voice profiles plus a synthesis detector, usable on a mobile phone: "a library of voice profiles can be maintained for trusted, authenticated speakers" and "if a call is received ostensibly from a known, trusted individual, it can be sufficient to enable the spoofing detector to make sure that the trusted individual is not being impersonated". Identity lookup can come from "a local directory (such as a contact list on a mobile phone, or a database of voice profiles)". — [Google Patents](https://patents.google.com/patent/US11423926B2/en)
- **Enterprise practice — Pindrop "Voice Mismatch"** (June 2022). VERIFIED via press: "the ability to detect intentionally deceptive callers by alerting when a voice is a mismatch to enrolled users". This is the opposite polarity to B (alarm on voice mismatch, not on voice match). — [Help Net Security](https://www.helpnetsecurity.com/2022/06/07/pindrop-product-features/)
- Pindrop's device-side product page offers "Add ANI validation and spoof detection." and "Continuously authenticates humans against their prior enrollment." It does not describe a "voice matches but device does not" alarm. VERIFIED. — [Pindrop](https://pindrop.com/capability/device/phoneprinting)
- No consumer app doing B was found. Related shipped consumer features analyse the audio for synthesis or match against known criminals, not against the user's own contacts — NOT VERIFIED (search results only): LG U+ ixi-O "Anti-DeepVoice" ([GSMA case study](https://www.gsma.com/solutions-and-impact/technologies/security/scams/gsma_study/real-time-on-device-vishing-detection-anti-deepvoice-protection/)); Truecaller AI Call Scanner ([ThePrint](https://theprint.in/ani-press-releases/introducing-the-worlds-first-ai-call-scanner-by-truecaller-the-fastest-most-accurate-ai-voice-scam-detection-system/2107001)).

Coverage map for B:

| Element of idea B | Covered by |
|---|---|
| Consumer phone stores voiceprints of contacts and matches each caller against them | ZTE (2014); Jiangsu University (2013) |
| Detects "voice matches contact, number does not" and prompts the user | ZTE (2014) — as a benign "new number" notice |
| Voice baseline of a known person used against deepfake calls | Bank of America (2022); Eduworks (2019) |
| Treats high voice similarity + wrong provenance as evidence of a clone | NOT found |
| Enterprise voice + device fusion | Pindrop (alarm on mismatch, opposite polarity) |

#### Idea C — re-compression (codec) consistency cue — verdict: NO DIRECT PRIOR WORK FOUND after these searches; close neighbours exist

- **Closest — PCL-NET**, "Exposing and Mitigating Neural Codec Vulnerabilities in Audio Deepfake Detection", Abdullah, Awais Khan, Khalid Mahmood Malik, arXiv 2610.07216, 5 Oct 2026. VERIFIED (abstract). Uses original-vs-codec-compressed consistency, but as a training loss to remove codec sensitivity, not as an inference-time cue: "fine-tuning a pretrained XLS-R (300M) encoder with a pairwise consistency objective" with the aim of "disentangling codec artifacts from the real-versus-fake decision". — [arXiv 2610.07216](https://arxiv.org/abs/2610.07216)
- **Compression as an auxiliary signal — "A Compressed Synthetic Speech Detection Method with Compression Feature Embedding"**, Jinghong Zhang, Xiaowei Yi, Xianfeng Zhao, Interspeech 2023. VERIFIED. Predicts the compression type alongside real/fake; does not re-compress at inference: "The compression branch aims to distinguish between different compression modes and compression qualities, and the output is multiple labels." — [ISCA archive](https://www.isca-archive.org/interspeech_2023/zhang23ca_interspeech.pdf)
- **Transformation-consistency at inference, different task — WaveGuard**, Shehzeen Hussain, Paarth Neekhara, Shlomo Dubnov, Julian McAuley, Farinaz Koushanfar, USENIX Security 2021. VERIFIED (abstract). Detects adversarial audio (not synthetic speech) by transforming the input and comparing outputs: the framework "incorporates audio transformation functions" and "analyses the ASR transcriptions of the original and transformed audio". — [USENIX Security 2021](https://www.usenix.org/conference/usenixsecurity21/presentation/hussain)
- **Test-time augmentation for deepfake detectors, used for uncertainty — RAPTOR study**, Ajinkya Kulkarni, Sandipana Dowerah, Atharva Kulkarni, Tanel Alumäe, Mathew Magimai Doss, arXiv 2603.06164, 6 March 2026. VERIFIED (abstract). The paper introduces "a test-time augmentation protocol with perturbation-based aleatoric uncertainty" to "expose calibration differences invisible to standard metrics"; the abstract does not say codecs are among the perturbations and does not use the score change as a detection feature. — [arXiv 2603.06164](https://arxiv.org/abs/2603.06164)
- **Reconstruction-through-a-codec as a detection basis, music domain — "AI-Generated Music Detection and its Challenges"**, Darius Afchar, Gabriel Meseguer-Brocal, Romain Hennequin (Deezer), arXiv 2501.10111, 17 Jan 2025. VERIFIED (abstract). Trains on "artificial reconstructions", "achieving a convincing accuracy of 99.8%", and warns about "robustness to audio manipulation, generalisation to unseen models". — [arXiv 2501.10111](https://arxiv.org/abs/2501.10111)
- **Codec-history forensics on neural transcoding — "Tracing the Origins: Legacy Codec Identification in Neural Audio Transcoding"**, Wonje Heo, Shinee Youn, Yooshin Kim, Chuck Chae, Donghoon Shin, arXiv 2609.14916, 14 Sept 2026. VERIFIED (abstract): "traditional codec traces persist even after neural transcoding". Not applied to synthetic speech detection. — [arXiv 2609.14916](https://arxiv.org/abs/2609.14916)
- **Caution about codec-based cues — "Neural Encoding Detection is Not All You Need for Synthetic Speech Detection"**, Luca Cuccovillo, Xin Wang, Milica Gerhardt, Patrick Aichroth, arXiv 2604.16700, 17 April 2026. VERIFIED (abstract). The paper discusses "the risk of overcommitting to approaches that may not stand the test of time". — [arXiv 2604.16700](https://arxiv.org/abs/2604.16700)
- **Classic double-compression audio forensics exists for MP3, AMR and AAC**, aimed at detecting that a file was compressed twice, not at detecting synthesis. PARTIALLY VERIFIED (title, authors, journal and date confirmed via Crossref; publisher page redirected to a login, so no quote): Bianchi, Rosa, Fontani, Rocciolo, Piva (family names as listed by Crossref), "Detection and localization of double compression in MP3 audio tracks", EURASIP Journal on Information Security, 2014 — [Springer](https://link.springer.com/article/10.1186/1687-417X-2014-10); [Crossref record](https://api.crossref.org/works/10.1186/1687-417X-2014-10). NOT VERIFIED (search results only): "Forensic Analysis and Localization of Multiply Compressed MP3 Audio Using Transformers" — [arXiv 2203.16499](https://arxiv.org/pdf/2203.16499); AMR and AAC double-compression papers were seen only in search summaries.
- **Prediction-trace features for synthetic speech** (short-term and long-term prediction is the modelling used inside CELP telephony codecs such as AMR): Borrelli, Bestagini, Antonacci, Sarti, Tubaro, "Synthetic speech detection through short-term and long-term prediction traces", EURASIP Journal on Information Security, 2021. PARTIALLY VERIFIED (bibliographic data confirmed via Crossref; feature details not read, so its closeness to idea C is unconfirmed). — [Crossref record](https://api.crossref.org/works/10.1186/s13635-021-00116-3); [PoliMi repository](https://re.public.polimi.it/retrieve/e0c31c11-a9e7-4599-e053-1705fe0aef77/s13635-021-00116-3.pdf)
- No patent describing "re-encode with a second codec and compare detection scores" was found. — search log, queries C9 and C13

Coverage map for C:

| Element of idea C | Covered by |
|---|---|
| Compare a detector's representation of audio vs its codec-re-encoded copy | PCL-NET (training loss only, goal is invariance) |
| Use response to an inference-time transformation as a detection signal | WaveGuard (adversarial examples, ASR output) |
| Test-time perturbations on deepfake detectors | RAPTOR (uncertainty/calibration only) |
| Double-compression traces as forensic evidence | MP3/AMR/AAC forensics (detects recompression itself) |
| Telephony-codec re-encoding delta as an explicit real-vs-synthetic feature | NOT found |

#### Idea D — involuntary-reflex liveness probing (Lombard / delayed auditory feedback) — verdict: PARTIALLY DONE, core Lombard idea ALREADY DONE (patent 2011, paper 2025); DAF variant and evaluation against live TTS/VC callers not found

- **Patent — US 8,589,167 B2 / WO 2012/154798 A1, "Speaker liveness detection"**, Aaron K. Baughman and Jason W. Pelecanos, IBM, priority 11 May 2011. VERIFIED. Plays an unpredictable sound to the remote speaker and tests for the Lombard reflex: "A signal representative of an unpredictable audio stimulus is provided to a putative live speaker within a putative live recording environment." and "The examining includes at least one of audio feedback analysis, Lombard analysis, and evoked otoacoustic response analysis." — [Google Patents](https://patents.google.com/patent/WO2012154798A1/en)
- Same patent, it names the measured reflex features: "the speaker's speech may change in several ways such as a change in phonetic fundamental frequency, sound intensity, vowel duration, spectral tilting, and speech dynamics". — [Google Patents](https://patents.google.com/patent/WO2012154798A1/en)
- Same patent, it is for phone calls and covers synthetic voices: "One or more embodiments provide automatic liveness detection in over-the-phone communication."; "While the user is speaking, the IVR plays a known but random sample of audio at differing levels"; and it claims "reliable detection of playback of pre-recorded and synthesized voices either through a direct line connection or through playback into the telephone handset". — [Google Patents](https://patents.google.com/patent/WO2012154798A1/en)
- **Paper — "Lombard-VLD: Voice Liveness Detection Based on Human Auditory Feedback"**, Hongcheng Zhu, Zongkun Sun, Yanzhen Ren, Kun He, Yongpeng Yan, Zixuan Wang, Wuyang Liu, Yuhong Yang, Weiping Tu (Wuhan University), 2025 IEEE Symposium on Security and Privacy, DOI 10.1109/SP61157.2025.00226. PARTIALLY VERIFIED: title, authors, venue and DOI confirmed via Crossref; the IEEE page did not render, so this quote is from the search-engine snippet of that page: "live speakers can physiologically and involuntarily adjust their speaking patterns in a noisy background but loudspeakers cannot". Its target is loudspeaker replay, not TTS callers. — [IEEE Xplore](https://ieeexplore.ieee.org/document/11023446/); [Crossref record](https://api.crossref.org/works/10.1109/sp61157.2025.00226)
- **Paper — PITCH**, Govind Mittal, Arthur Jakobsson, Kelly O. Marshall, Chinmay Hegde, Nasir Memon, ACM ASIA CCS '25, arXiv 2402.18085. VERIFIED. Its taxonomy has voluntary challenges and caller-side playback, but no reflex probe: the words "Lombard", "reflex" and "involuntary" do not occur in the paper text (v4). Playback is produced on the caller's side: "Subjects speak while a recorded voice is playing", and "We excluded playback challenges (#18, #19, #20), which necessitated a secondary device for background sound playback". — [arXiv 2402.18085v4](https://arxiv.org/html/2402.18085v4)
- PITCH result relevant to D: voluntary loudness change was a weak challenge. In Table 3 the row "#8 Speak Loudly" has AUC 62, below the paper's 70% cut-off for "underperforming challenges". — [arXiv 2402.18085v4](https://arxiv.org/html/2402.18085v4)
- **Paper — D-CAPTCHA**, "Deepfake CAPTCHA: A Method for Preventing Fake Calls", Lior Yasur, Guy Frankovits, Fred M. Grabovski, Yisroel Mirsky, arXiv 2301.03064, 2023. VERIFIED. Task list includes "Talk & Playback", "Vary Volume", "Cough", "Yawn"; no task plays noise to the caller to elicit a reflex, and Lombard is not mentioned. — [ar5iv 2301.03064](https://ar5iv.labs.arxiv.org/html/2301.03064)
- **Follow-up — DF-CAPTCHA**, Guy Frankovits, Lior Yasur, Fred M. Grabovski, Yisroel Mirsky, arXiv 2609.11404, 10 Sept 2026. VERIFIED (abstract only): "This paper presents DF-CAPTCHA, an active defense against real-time deepfake impersonation in voice and video calls." Abstract does not mention reflex or noise probing; full text not read. — [arXiv 2609.11404](https://arxiv.org/abs/2609.11404)
- Patents on conversational timing as a liveness cue (response delay of the caller) exist — NOT VERIFIED (search results only): "Deepfake detection", application 2024/0363103 — [Justia](https://patents.justia.com/patent/20240363103); "Active voice liveness detection system", US 12,592,239 B2 — [Google Patents](https://patents.google.com/patent/US12592239B2/en).
- Delayed auditory feedback as a liveness or anti-spoofing probe: nothing found. — search log, queries D3 and D9

Coverage map for D:

| Element of idea D | Covered by |
|---|---|
| Remote system plays unpredictable noise to the speaker during a phone call | IBM patent (2011) |
| Checks for Lombard reflex (pitch, intensity, vowel duration) as liveness | IBM patent (2011); Lombard-VLD (2025) |
| Stated to catch synthesized voices | IBM patent (2011), as a claim without evaluation against modern TTS |
| Evaluated against real-time TTS / voice-conversion callers | NOT found |
| Delayed auditory feedback variant | NOT found |
| Integration in a deepfake-call challenge–response taxonomy | NOT found (absent from PITCH and D-CAPTCHA) |

#### Idea E — Indian-language "shibboleth" challenges — verdict: PARTIALLY DONE (generic linguistic/foreign-word challenges, including one Hindi sentence, are in PITCH; an Indic-specific challenge set was not found; evidence partly contradicts the premise)

- **PITCH taxonomy includes a "Language / Articulation" class**. VERIFIED: "Hesitation: Pronouncing difficult sequences or foreign words tests RTDFs’ ability to handle ‘guessing’ phonetic patterns" and "Phonetics: Reproducing sounds not native to the speaker’s language (e.g., rolling Rs) challenges RTDFs’ adaptability to phonological structures absent in their training data." — [arXiv 2402.18085v4](https://arxiv.org/html/2402.18085v4)
- PITCH already uses a Hindi sentence as a foreign-word prompt for English-speaking subjects (appendix A.2). VERIFIED: "Hindi: ’Bandar bhagate hue chhat par chadh gaya.’" — [arXiv 2402.18085v4](https://arxiv.org/html/2402.18085v4)
- PITCH claims multilingual extension as straightforward. VERIFIED: "though our evaluation focused on English speakers, Pitch ’s taxonomy is fundamentally language-agnostic and extends readily to multilingual implementations." — [arXiv 2402.18085v4](https://arxiv.org/html/2402.18085v4)
- Foreign words were among PITCH's best challenges: Table 3 row "#12 Foreign Words" has AUC 97, against 56 for "#0 No Challenge". — [arXiv 2402.18085v4](https://arxiv.org/html/2402.18085v4)
- **Evidence against part of E's premise — PSP benchmark**, Venkata Pushpak Teja Menta, "PSP: An Interpretable Per-Dimension Accent Benchmark for Indic Text-to-Speech", arXiv 2604.25476, 28 April 2026. VERIFIED (abstract). Current TTS rarely fails on Hindi retroflexes: "retroflex collapse grows monotonically with phonological difficulty Hindi < Telugu < Tamil (~1%, ~40%, ~68%)". The same abstract supports the idea for other languages and dimensions: "commercial WER-leaders do not uniformly lead on retroflex or prosodic fidelity". — [arXiv 2604.25476](https://arxiv.org/abs/2604.25476)
- The phonemic features E relies on are recognised as TTS weak points in that benchmark: "these features include retroflex articulation, aspiration, vowel length, and the Tamil retroflex approximant". — [arXiv 2604.25476](https://arxiv.org/abs/2604.25476)
- D-CAPTCHA has no language-specific task; its study used "20 English speaking volunteers". VERIFIED. — [ar5iv 2301.03064](https://ar5iv.labs.arxiv.org/html/2301.03064)
- Indic work found is passive detection datasets, not challenge–response — NOT VERIFIED (search results only): IndicSynth, ACL 2025 ([ACL Anthology](https://aclanthology.org/2025.acl-long.1070)); Indic-CodecFake / SATYAM, Findings of ACL 2026 ([arXiv 2604.19949](https://arxiv.org/abs/2604.19949)).
- No patent was found that selects challenge phrases by language, dialect or phonological difficulty for speech synthesis; the liveness patents found use random phrases or phrase repetition. — search log, query E8

Coverage map for E:

| Element of idea E | Covered by |
|---|---|
| Ask caller to say linguistically hard material; score the response | PITCH (2024/2025) |
| Foreign-language sentences, including Hindi, as challenges | PITCH (for English speakers) |
| Claim that the approach extends to other languages | PITCH (stated, not evaluated) |
| Challenge set built from Indic phonology for native Indian-language speakers (retroflex/dental, aspiration, schwa deletion) | NOT found |
| Code-mixed Hinglish and number/date reading as challenges | NOT found |
| Evidence that current TTS fails these in Hindi | Contradicted for retroflexes (~1% collapse); schwa deletion, code-mixing and numerals not measured in sources opened |

### Inferences
- A's headline claim ("expose the impersonation by asking the real person's phone") cannot be presented as new: a 2023 paper proposed it for deepfake calls, patents from 2013 and 2018 describe the query and the "no call in progress"/"idle" answer, and Google shipped an automatic consumer version in June 2026 and an automatic bank-app version the same year.
- The gap Google leaves is the trigger. Its check starts from the caller ID matching a saved contact, so a scammer who calls from an unfamiliar number and merely sounds like, or says they are, the relative is outside its scope. Idea B could supply that trigger. This A+B combination is the part not found anywhere.
- B on its own re-labels a cell of ZTE's 2014 decision table. The same observation (voice matches, number differs) has a common innocent cause — the contact is using another phone — which is exactly how ZTE reads it. B therefore cannot distinguish a clone from a borrowed phone without a second check such as A.
- C's novelty is real but thin: the nearest paper (PCL-NET, October 2026) computes the same original-vs-recompressed comparison and deliberately trains the model to make the difference vanish. A paper claiming C must explain why the residual difference is informative rather than a confound.
- D's distinctive claim (a reflex a TTS agent would not show) was made by IBM in 2011. What remains open is empirical: no source opened measures whether modern real-time TTS or voice-conversion callers fail a Lombard probe over a real phone channel.
- E's defensible contribution is an evaluation and a dataset, not the concept. For Hindi, the retroflex contrast looks like a poor choice of shibboleth given the PSP numbers.

### Gaps
- Google has not published the protocol behind fake call detection (keys, nonce, replay protection, what the callee learns). All protocol-level comparison with idea A's signed nonce/timestamp design is therefore unresolved.
- Full claims of US 9,906,642 B2 (ZTE) and US 12,401,744 B2 (Bank of America) were not read to the end; only description passages were checked. A patent attorney should read the claims before any filing on B.
- The Lombard-VLD abstract and full text could not be opened (IEEE page returned empty content). Whether it tests TTS played through a loudspeaker, or any telephone scenario, is unknown.
- Full text of DF-CAPTCHA (arXiv 2609.11404, Sept 2026) was not read; its challenge list may include items relevant to D or E.
- Patent searches were run through general web search with patent terms, plus direct opening of Google Patents pages. No structured query was run inside Google Patents, WIPO Patentscope or Espacenet search interfaces, and no Indian Patent Office (InPASS) search was done. Chinese-language patent coverage is limited to one query.
- App-store coverage is shallow: Google Play and App Store pages are hard to search and several listings failed to load (Kin Verify 404, Vouchd truncated).
- Whether Lombard-style or noise-adaptive TTS can fake the reflex was not searched.

#### Search log — exact queries run (WebSearch; "ext" = extended mode)
Idea A
1. AuthentiCall efficient identity and content authentication for phone calls Reaves USENIX Security 2017
2. patent verify caller identity query impersonated contact's device "on a call" voice clone out-of-band (ext)
3. Monzo call status in-app "are we calling you" feature impersonation scam
4. family app verify caller deepfake voice clone cryptographic challenge contact's phone confirms call (ext)
5. arXiv deepfake call defense out-of-band verification callee queries claimed caller device presence attestation (ext)
6. Google Patents "second device" "confirm" "currently on a call" caller impersonation "trusted contact" verification request
7. Android "fake call detection" RCS handshake limitations bypass both phones Phone by Google analysis (ext)
8. Google "verified financial calls" Android banking app checks if bank is calling in-call protection
9. OurSecretPhrase OR "Trust Onion" OR "Detectifia" OR "CallerGuard" app paired devices verify family caller during call automatic no code word
10. Truecaller "Family Protection" OR "verified" call impersonation relative in-call check app-to-app "is really calling" 2025 2026
11. Apple iOS 26 OR iOS 27 call verification contacts impersonation "Contact Key Verification" phone calls deepfake caller verify device
12. CallerDec "You Can Call but You Can't Hide" detecting caller ID spoofing attacks Mustafa Xu Sadeghi Schulz call-back covert channel
13. AB Handshake call validation out-of-band originating terminating operator confirm call details real time "call registry"
14. "Scam Signal" API UK Finance GSMA bank checks whether customer is on a call during payment
15. "Kin Verify" app "ask the real person" voice clone scam one tap safe word circle
16. call authentication relay attack call-state privacy leakage presence "denial of service" AuthentiCall OR "caller verification" out-of-band weaknesses analysis (ext)
17. Google patent spoofed call detection contact device "not placing a call" OR "no outgoing call" query caller device messaging channel verify call originated 2024 2025 (ext)
18. 2026 paper protocol "impersonated" contact's phone automatically responds "not in a call" challenge-response deepfake vishing defense peer-to-peer family smartphone prototype (ext)
19. Samsung OR Xiaomi OR Honor OR Apple "fake call detection" equivalent RCS caller device verification adopt 2026 iPhone support cross-platform

Idea B
1. voice matches family member but number does not match contact alert voice clone detection app voiceprint contacts (ext)
2. patent "voiceprint" "contact" incoming call voice similarity "different number" impersonation warning synthetic voice known contact (ext)
3. Pindrop voice match device mismatch phoneprint fraud detection "voice" "device" mismatch risk
4. arXiv speaker verification callee side detect impersonation of known contacts enrolled voiceprints phone call smartphone (ext)
5. McAfee Deepfake Detector Truecaller AI Call Scanner Norton Genie voice clone detection family voice enrollment "sounds like"
6. US20250252968A1 synthetic voice fraud detection caller voice matches enrolled user but device identifier does not correspond
7. 声纹 来电 联系人 冒充 号码不一致 语音克隆 提醒 专利 亲友 AI合成
8. "voice" matches "known contact" "unknown number" deepfake impersonation alert patent application 2024 2025 "voice clone" family member speaker embedding call (ext)
9. Honor Samsung LG U+ SK Telecom on-device anti-deepvoice call detection family voice registered voiceprint impersonation warning
10. Pindrop "Voice Mismatch" feature June 2022 enrolled device familial fraud blog

Idea C
1. double compression detection audio AMR MP3 AAC recompression forensics survey "double compressed" speech
2. arXiv synthetic speech detection codec re-encoding consistency score change test-time augmentation deepfake audio detector (ext)
3. audio deepfake detection "re-compression" OR "recompression" feature difference "neural codec" resynthesis residual detection real vs fake (ext)
4. "error level analysis" audio OR speech deepfake detection re-encode difference embedding perturbation robustness cue (ext)
5. audio deepfake detection reconstruction error neural codec autoencoder resynthesis difference real speech vs synthetic "reconstruction error" DIRE audio (ext)
6. synthetic speech detection perturbation sensitivity score stability "test-time" transformation consistency anti-spoofing countermeasure (ext)
7. WaveGuard input transformation compression detect adversarial audio compare transcription Hussain USENIX 2021
8. "double compression" OR "double encoding" synthetic speech deepfake detection feature codec history "bona fide" transcoding cue spoof detection compression artifacts as evidence (ext)
9. patent "re-encoding" OR "re-encode" audio "second" codec compare detection score synthetic speech deepfake difference original and re-encoded (ext)
10. "test-time augmentation" audio deepfake detection OR "speech anti-spoofing" paper
11. training-free zero-shot synthetic speech detection reconstruction discrepancy codec OR vocoder resynthesize input compare embedding distance (ext)
12. Borrelli "Synthetic speech detection through short-term and long-term prediction traces" LPC residual codec features
13. "recompression" OR "re-compressed" OR "double compression" "synthetic speech" OR "spoofed speech" detection feature "calibration" codec inference-time difference
14. detect AI-generated audio OR music autoencoder reconstruction residual "reconstruction" real vs generated fits decoder better detection Deezer codec artifact

Idea D
1. Lombard effect liveness detection voice anti-spoofing noise induced vocal effort challenge-response speaker verification (ext)
2. PITCH AI-assisted tagging of deepfake audio calls challenge-response taxonomy challenges list
3. delayed auditory feedback liveness detection deepfake voice call real-time interactive detection reflex (ext)
4. "Lombard-VLD" voice liveness detection human auditory feedback authors abstract
5. patent deepfake voice call inject noise OR tone to caller measure involuntary response Lombard synthetic voice agent detection "liveness" (ext)
6. arXiv real-time voice deepfake detection active probing interruption barge-in response latency LLM voice agent human turn-taking challenge (ext)
7. D-CAPTCHA audio deepfake challenge Yasur Mirsky "Deepfake CAPTCHA" challenges list playback noise real-time voice conversion
8. "Lombard" deepfake OR "voice conversion" OR "text-to-speech" call liveness challenge noise played to caller "Lombard reflex" detection real-time 2025 2026 (ext)
9. "delayed auditory feedback" speaker liveness OR anti-spoofing OR "bot detection" OR "voice authentication" patent OR paper disfluency induced

Idea E
1. Hindi TTS errors retroflex dental aspiration schwa deletion evaluation text-to-speech Indian languages pronunciation mistakes (ext)
2. challenge-response deepfake voice detection Indian languages Hindi tongue twister shibboleth caller verification (ext)
3. Indic audio deepfake detection dataset Hindi Marathi code-mixed Hinglish spoof IndicSynth IndicFake MLAAD
4. linguistic challenge voice cloning fails language-specific phonemes "challenge-response" multilingual deepfake call detection phoneme-level mispronunciation TTS detection (ext)
5. code-mixed Hinglish text-to-speech number date reading normalization errors Indian TTS benchmark 2025 2026
6. "shibboleth" deepfake voice OR "voice clone" pronunciation challenge language-specific sounds verify caller human real-time TTS fails (ext)
7. India voice clone scam detection app Hindi challenge caller speak phrase verify AI voice startup IIT 2025 2026 regional language
8. patent deepfake call challenge caller "repeat" phrase "language" OR "dialect" selected difficult for speech synthesis "tongue twister" liveness voice verification (ext)

Direct lookups besides web search: Crossref API (metadata for Lombard-VLD, Bianchi et al. 2014, Borrelli et al. 2021); Google Patents pages for US11005989B1, US11070667B2, US9906642B2, CN103700371A, US20240089371A1, US11423926B2, WO2012154798A1; arXiv abstract/HTML/PDF pages cited above. Semantic Scholar API returned HTTP 429 and was not used.

---

## Key question 2 — For A specifically: is there any paper, patent or product in which a third party's device (the person being impersonated) is automatically queried during a call to confirm or deny that they are the caller?

### Takeaway
Yes — at least one shipped product, one granted patent and one academic prototype do this, and a 2023 paper proposes it specifically against real-time deepfake callers. The answer disproves novelty for the core of idea A.

### Cited Findings
- **Product (shipped June 2026):** Android fake call detection in Phone by Google. The callee's phone automatically asks the contact's real phone, which answers automatically: "ping your contact's actual device to double-check. If their real device says, "I'm not making a call right now," you'll get a warning". VERIFIED. — [Google blog](https://blog.google/security/android-fake-call-detection/)
- Rollout scope stated by Google: "We are rolling out fake call detection globally in Phone by Google to Android 12+ devices this month starting with Pixel devices". VERIFIED. — [Google blog](https://blog.google/security/android-fake-call-detection/)
- **Product (enterprise, 2026):** Android Verified financial calls — the phone automatically asks the bank's app. "When your bank calls, your Android phone can automatically ask your bank's official app for verification." VERIFIED. — [Android Help](https://support.google.com/android/answer/17080867)
- **Patent (priority 2013):** US 11,005,989 B1 — a message goes to "a device associated with the observed caller ID" over "a second communications channel", an on-phone component will "intercept or receive the message and initiate a response", and the response can report "no call in progress". The query is brokered by a verification service rather than sent peer-to-peer. VERIFIED. — [Google Patents](https://patents.google.com/patent/US11005989B1/en)
- **Patent (priority 2018):** US 11,070,667 B2 — asks the network, not the handset, whether the real subscriber's device "is in an “idle” status" while a call claims to come from it. VERIFIED. — [Google Patents](https://patents.google.com/patent/US11070667B2/en)
- **Paper (2023):** CIV — the callee's phone sends a challenge to the displayed number and "The CIV on the caller’s phone will process the challenge automatically." Uses the phone network (call-back with DTMF or spoofed caller ID) rather than the internet. VERIFIED. — [arXiv 2306.06198](https://arxiv.org/pdf/2306.06198)
- **Paper (2018):** CEIVE — no cooperation from the real owner's phone is needed; the callee's phone places a call-back and uses signalling "to infer the call state of the other party". VERIFIED. — [MobiCom 2018 PDF](https://www.cs.purdue.edu/homes/chunyi/pubs/mobicom18-deng.pdf)
- **Paper (2023), idea stated for deepfakes:** Frankovits and Mirsky ask "can we verify that the true individual is in a call right now?" as an out-of-band defence against real-time deepfake callers. VERIFIED. — [arXiv 2306.02487](https://arxiv.org/pdf/2306.02487)
- Google's check is tied to saved contacts and their numbers. Press: "It also may not cover calls from businesses, unknown numbers or contacts using unsupported devices." (Fox News / CyberGuy, 7 June 2026). VERIFIED. — [Fox News](https://www.foxnews.com/tech/android-fake-call-detection-warns-scams)
- For unknown numbers, a later explainer says: "there is no real device to check against, so this mechanism does not apply." (6 Oct 2026). VERIFIED. — [XenoSpectrum](https://xenospectrum.com/en/fake-call-detection-docomo-call-ai/)

### Inferences
- Every element of A's peer-to-peer variant except the trigger and the published protocol details is present in Google's product. A reviewer or patent examiner who finds the 2 June 2026 blog post will treat A as anticipated.
- The one scenario none of these sources covers is a call from a number that does not belong to the contact, where the identity claim comes from the voice or from what the caller says. In that scenario the system must first decide whom to ask; that step is where B connects to A.
- Google's "industry-first" wording is contradicted, at least at the concept level, by the 2013 Jakobsson patent and the 2018/2023 academic prototypes; the team should not repeat that phrase about its own work either.

### Gaps
- No Google patent corresponding to fake call detection was located; one may exist unpublished (US applications publish about 18 months after filing).
- Whether any consumer family-safety app performs the query automatically (rather than by user tap or spoken code) could not be confirmed from the store listings that loaded.
- CallerDec (DSN 2014) is frequently cited as callee-side end-to-end caller-ID verification; its mechanism was not read in this session.

---

## Key question 3 — Are there known weaknesses or attacks on such schemes?

### Takeaway
Documented weaknesses are mostly deployment limits (both parties need the same app, saved contacts only, no iPhone) plus two attack classes shown in the literature: manipulating the real owner's call state, and use of the genuine device by someone else. Relay, privacy-leak and denial-of-service analyses specific to presence-attestation were not found.

### Cited Findings
- **Both ends must run the same software.** Google: "Both contact and call recipient must use Phone by Google." VERIFIED. — [Google blog](https://blog.google/security/android-fake-call-detection/)
- **No cross-platform cover.** "this condition is not met if, for example, the other party uses an iPhone." VERIFIED. — [XenoSpectrum](https://xenospectrum.com/en/fake-call-detection-docomo-call-ai/)
- **Unknown-number calls are out of scope**, which is the usual "calling from a friend's phone" script: "there is no real device to check against, so this mechanism does not apply." VERIFIED. — [XenoSpectrum](https://xenospectrum.com/en/fake-call-detection-docomo-call-ai/)
- **Device attestation is not person attestation.** If someone else uses the real phone, "the genuine device would send the verification signal normally." VERIFIED. — [XenoSpectrum](https://xenospectrum.com/en/fake-call-detection-docomo-call-ai/)
- **No published behaviour when the real phone is offline or silent.** Three sources opened (Google blog, 9to5Google, XenoSpectrum) describe only the case where the real device replies that it is not calling. VERIFIED as an absence in those pages. — [9to5Google](https://9to5google.com/2026/06/02/google-phone-fake-call-detection/)
- **Call-state manipulation attack (the "real person is on another call" problem).** CEIVE evaluates an attacker who "first dials A when dialing B, and hangs up once the call is accepted by B", and reports that in this "targeted attack against Ceive" the system "just fails without deterministic inference and reaches an ambiguity outcome (N/A)". VERIFIED. — [MobiCom 2018 PDF](https://www.cs.purdue.edu/homes/chunyi/pubs/mobicom18-deng.pdf)
- The same paper names the general risk: "the adversary designates special attacks against Ceive to manipulate call states (e.g., making the authentic caller busy or stuck at certain hard-to-differentiate state)". VERIFIED. — [MobiCom 2018 PDF](https://www.cs.purdue.edu/homes/chunyi/pubs/mobicom18-deng.pdf)
- **Shared numbers break call-state checks.** CEIVE: "It does not work with a multi-line caller, where multiple phone lines share the same number". VERIFIED. — [MobiCom 2018 PDF](https://www.cs.purdue.edu/homes/chunyi/pubs/mobicom18-deng.pdf)
- **Call forwarding / multiple devices complicate "idle" checks.** AT&T's patent notes "sometimes a subscriber might be using a call re-direct service to make a legitimate call using another device". VERIFIED. — [Google Patents](https://patents.google.com/patent/US11070667B2/en)
- **Latency of call-back approaches.** CEIVE "completes within tens of seconds (up to 23 seconds in our tests)". VERIFIED. — [MobiCom 2018 PDF](https://www.cs.purdue.edu/homes/chunyi/pubs/mobicom18-deng.pdf)
- **Start-of-call checks can be evaded** by switching to a deepfake later, according to a search summary of the Frankovits–Mirsky discussion paper. NOT VERIFIED (the sentence was not located in the PDF text read). — [arXiv 2306.02487](https://arxiv.org/pdf/2306.02487)
- **Privacy claim only, no analysis.** Google asserts the handshake "is completely private" because it uses end-to-end encrypted RCS; no independent analysis of what a contact can learn about another contact's call state was found. VERIFIED as a vendor claim. — [Google blog](https://blog.google/security/android-fake-call-detection/)

### Inferences
- An attacker who can make the real person's phone busy at the right moment (for example by calling them, or by having an accomplice keep them talking) turns "idle" into "on a call", so a design that only asks "are you on a call?" is weaker than one that asks "are you on a call with this user?". Idea A's bound answer ("yes — on a call with you") addresses this; Jakobsson's patent already returns "the phone number for the current call".
- A presence query is itself a signal that leaks whether a contact is on a call. Any family-circle design needs rate limits and mutual authorisation, otherwise a circle member, or anyone holding a stolen circle key, can poll another member's call state. No source opened analyses this.
- If the real phone is offline, the scheme has no answer. A design that fails closed (warn) will produce false alarms whenever a relative has no data coverage; one that fails open gives the attacker a jamming or timing strategy. This trade-off is unaddressed in the public material on Google's feature.
- Relay is possible in principle if the attacker controls a device enrolled as the contact (compromised phone, cloned app instance); the XenoSpectrum remark about another person using the genuine device is the nearest documented case.

### Gaps
- No paper or advisory was found that analyses relay attacks, call-state privacy leakage or denial of service against Google's fake call detection or any peer-to-peer presence-attestation scheme (query A16 returned only adjacent VoLTE/Wi-Fi-calling side-channel work).
- The full AuthentiCall paper (threat model, server trust, enrolment) could not be downloaded; only the abstract page was read.
- No data found on false-alarm rates in the field for Google's feature.

---

## Key question 4 — Which of the five ideas has the strongest honest novelty claim, and how should it be worded?

### Takeaway
No single idea is safely novel; the most defensible claims are (1) the combination of B as the trigger for A on calls from unrecognised numbers, (2) C as a narrow technical feature, and (3) E as a first Indic evaluation rather than a first idea. Claims for A alone or for Lombard probing alone would be disproved by the sources above.

### Cited Findings
- A alone is anticipated by a shipped product: "ping your contact's actual device to double-check" (Google, 2 June 2026). VERIFIED. — [Google blog](https://blog.google/security/android-fake-call-detection/)
- That product does not cover unknown numbers: "there is no real device to check against, so this mechanism does not apply." VERIFIED. — [XenoSpectrum](https://xenospectrum.com/en/fake-call-detection-docomo-call-ai/)
- B's signal pair was patented with the benign reading: "please note that XXX is using a new number to talk with you" (ZTE, priority 2014). VERIFIED. — [Google Patents](https://patents.google.com/patent/US9906642B2/en)
- The A idea was voiced for deepfake callers in 2023 without an implementation: "verifying the status of the supposed caller". VERIFIED. — [arXiv 2306.02487](https://arxiv.org/pdf/2306.02487)
- C's nearest work uses the same comparison to suppress, not exploit, the difference: "disentangling codec artifacts from the real-versus-fake decision" (PCL-NET, Oct 2026). VERIFIED. — [arXiv 2610.07216](https://arxiv.org/abs/2610.07216)
- D's core is in a 2011 patent: "The examining includes at least one of audio feedback analysis, Lombard analysis, and evoked otoacoustic response analysis." VERIFIED. — [Google Patents](https://patents.google.com/patent/WO2012154798A1/en)
- E's generic form is in PITCH, which says its taxonomy "extends readily to multilingual implementations". VERIFIED. — [arXiv 2402.18085v4](https://arxiv.org/html/2402.18085v4)
- E's Hindi retroflex premise is weak: "Hindi < Telugu < Tamil (~1%, ~40%, ~68%)" retroflex collapse in current TTS. VERIFIED. — [arXiv 2604.25476](https://arxiv.org/abs/2604.25476)

### Inferences
Ranking by strength of an honest novelty claim (strongest first):

1. **A+B combined (voice-triggered presence attestation for calls from unrecognised numbers).** Not found as a system. Suggested wording: "To our knowledge, as of November 2026, no published system uses a callee-side match between the caller's voice and an enrolled contact — on a call that does not originate from that contact's number — as the trigger for an automatic, cryptographically authenticated query to that contact's own device asking whether it is in a call with the user. Existing device-attestation features (e.g. Android fake call detection, 2026) are triggered by the caller ID and do not apply to unknown numbers; earlier voiceprint-contact systems (e.g. ZTE, 2014) treat a voice match from a new number as benign." This wording must be accompanied by citations to Google (2026), Jakobsson (2013), CIV (2023), Frankovits and Mirsky (2023) and ZTE (2014).
2. **C (re-compression delta as an inference-time cue).** No direct match found. Suggested wording: "To our knowledge, as of November 2026, no published work uses the change in a detector's embedding or score under inference-time telephony-codec re-encoding as an explicit feature for synthetic-speech detection; prior work uses original-versus-compressed consistency only as a training objective for codec invariance (PCL-NET, 2026), uses test-time perturbation only for uncertainty estimation (RAPTOR, 2026), or analyses double compression to establish compression history rather than synthesis." This is a narrow claim and stands or falls on experiments.
3. **E (Indic challenge set).** Claim an evaluation, not the concept. Suggested wording: "PITCH (2025) evaluated linguistic challenges with English-speaking subjects only and states that its taxonomy should extend to other languages; to our knowledge, as of November 2026, no published study has constructed or evaluated a challenge–response set for native speakers of Indian languages (Hindi, Marathi, code-mixed Hinglish)." Avoid asserting that TTS fails on Hindi retroflexes.
4. **D (reflex probing).** Only an empirical claim is defensible. Suggested wording: "Lombard-reflex liveness was proposed for telephone speaker verification (IBM, 2011) and demonstrated against loudspeaker replay (Lombard-VLD, 2025); to our knowledge, as of November 2026, no published study has evaluated it against real-time text-to-speech or voice-conversion callers in a live call, nor has delayed auditory feedback been evaluated as a liveness probe."
5. **B alone.** Weakest as a stand-alone claim; it is ZTE's decision table with one cell re-labelled. Suggested wording, if used at all: "Prior consumer voiceprint systems interpret a contact-voice match from an unknown number as the contact using a new number; we instead treat it as a potential cloning indicator and resolve the ambiguity with an out-of-band check."
6. **A alone.** No novelty claim is defensible. The honest positioning is as an independent, cross-platform, family-circle implementation of a known mechanism, with any contribution limited to what Google's feature lacks (unknown-number trigger, callee-bound positive answer, published protocol, iPhone/any-dialer support).

General wording rules that follow from the evidence:
- Do not use "first", "novel" or "industry-first" for A, D or the generic form of E.
- Say "system", "evaluation" or "combination", not "idea", since the ideas for A and D were published years ago.
- Always pair a claim with the dated closest work, so that a reader sees the gap being claimed is deliberate.

### Gaps
- A structured patent search (Google Patents advanced search, Patentscope, Espacenet, InPASS) for the A+B combination has not been done; given how obvious the combination becomes once Google's feature is known, a filing made after June 2026 by another party cannot be ruled out. Patent applications filed since about May 2025 are also not yet public.
- Whether the A+B combination is patentable (as opposed to publishable) is a legal question about obviousness over Google (2026) plus ZTE (2014) that these notes cannot answer.
- No experiments exist in the sources to show that C's cue separates real from synthetic speech after a real telephone channel; the claim wording above is about absence of prior publication only.
