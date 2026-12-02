# VaaniKavach web app

One React + TypeScript application with two faces, served by the API server:

- **Family app** (`/`): mobile-first and installable. Set up a device, pair with a family member, check a call or a voice note, ask the other person's phone "is this you?", answer such questions, delete your data. English and Hindi.
- **Console** (`/#/console`): for fraud and contact-centre teams. Sign in with an API key; analyse recordings, replay one as a live stream, try the caller check with simulated phones (including attacks on the relay), watch events, set policy, manage API keys, read the model evaluation.

| | | |
|---|---|---|
| ![Check screen](../docs/screenshots/01-check-screen.png) | ![Safety number](../docs/screenshots/03-safety-number.png) | ![Live listening](../docs/screenshots/09-listening-live.png) |
| ![Verdict after the real person denied](../docs/screenshots/08-clone-denied-by-real-person.png) | ![A shared voice note](../docs/screenshots/12-shared-voice-note.png) | |

![Console: analysis of a cloned voice](../docs/screenshots/14-console-analysis.png)

![Console: a replayed handshake reply is rejected](../docs/screenshots/13-console-caller-check.png)

## How the family app protects the handshake

- The device makes an Ed25519 key pair in the browser (WebCrypto). The private key is **non-extractable** and stays in the browser's IndexedDB; only the public key goes to the server.
- When two devices pair, each pins the other's public key. Both people compare a 6-digit safety number that each device computes from the two keys. A server that swapped a key would change the number.
- A question is signed by the asking device. The answering device answers only questions from a device it paired with, addressed to it, and fresh.
- The answer is verified on the asking device against the pinned key, the question's nonce and a time window. If a key later changes on the server, the app refuses to use that pairing and says so.
- The protocol code is [`src/lib/handshake.ts`](src/lib/handshake.ts). It is checked against the Python reference with shared test vectors: signatures made in Python verify in TypeScript, and both reach the same verdict for every combination of states ([`tests/handshake.test.ts`](tests/handshake.test.ts)).

Limits that come from being a web app: it cannot read the phone's call state or the call audio (put the call on loudspeaker, or check a recording or a voice note); it receives questions only while it is open (an alert can appear while it is in the background); it needs HTTPS with a trusted certificate for the microphone, the key and installation. The Hindi text was written by the team and has not been reviewed by a professional translator.

## Develop

```bash
npm ci
```

Run the API server on port 8000 (see [`../server/README.md`](../server/README.md)), then:

```bash
npm run dev
```

The dev server on http://localhost:5173 proxies `/v1` and `/samples` to the API (`VK_API` changes the target).

```bash
npm run typecheck
```

```bash
npm test
```

```bash
npm run build
```

`npm run build` writes `dist/`, which the API server serves (`VK_WEB_DIR`).

## End-to-end test

[`e2e/e2e.cjs`](e2e/e2e.cjs) drives two browser profiles as two people's phones, plus the console, against a running server with the real models. It needs Playwright with Chromium.

```bash
node e2e/e2e.cjs https://your-server "$VK_ADMIN_API_KEY"
```

It covers: registration with browser-made keys, pairing and equal safety numbers, asking and answering in both directions, a late answer, no answer (never "confirmed"), saving a voice with consent, a cloned voice matched to a contact and denied by the real person, a genuine recording, live listening through a microphone fed from a sample file, a voice note handed to the share target, data deletion, and the console (relay attacks rejected, analysis, live stream, events, policy validation, key creation, model page). It fails on any browser console error or Content-Security-Policy violation. When the browser does not trust the server's certificate, the service-worker step is reported as skipped.

## Layout

```
src/lib/        handshake.ts (protocol), identity.ts (keys in IndexedDB), api.ts, live.ts (device link),
                stream.ts (live scoring), audio.ts (microphone, WAV, resampling)
src/family/     the family app            src/console/    the console
src/components/ decision card, risk chart, icons          src/i18n.ts   English and Hindi text
public/         manifest, service worker (offline shell, share target), audio worklet, icons
tests/          unit tests and the shared handshake vectors      e2e/   the browser test
```
