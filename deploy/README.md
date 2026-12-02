# Deploying VaaniKavach

One machine, Docker, and a domain name are enough. The stack is:

```
            HTTPS (443)                      ┌────────────┐
 phones ───────────────▶  Caddy  ──────────▶ │    api     │ ── PostgreSQL  (keys, devices, pairings,
 console                  (TLS, HTTP/2)      │ web app +  │                 encrypted voiceprints, events)
 media gateway ─ gRPC ─▶                     │ REST / WS  │ ── Redis       (live messages, rate limits)
            (50051, optional)                └────────────┘ ── models volume (pretrained models, 4.4 GB)
```

Everything on this page marked *(measured)* was measured on the test machine described under [What was tested](#what-was-tested). Nothing has been deployed to a public server by us: that needs your hosting account.

## 1. What you need

| | Minimum | Notes |
|---|---|---|
| Machine | 4 CPU cores, 8 GB RAM, 20 GB disk, x86-64 Linux | No GPU needed. The API process peaked at 3.5 GB of memory with all models loaded *(measured)*; the optional gRPC service loads a second copy. |
| Software | Docker Engine with the Compose plugin | Tested with Docker 29.9 and Compose 5.7. |
| Network | Ports 80 and 443 open to the internet; a DNS record for your domain pointing at the machine | Needed for an automatic public HTTPS certificate. |
| First start | Internet access from the machine to huggingface.co | The model download is 4.4 GB *(measured)*. |

HTTPS is not optional for the family app. Browsers only allow the microphone, the signing key (WebCrypto) and installation on HTTPS pages.

## 2. Start it

```bash
git clone https://github.com/AniketThakur022/DeepFake_detection.git
```

```bash
cd DeepFake_detection/deploy
```

```bash
cp .env.example .env
```

Build the image (about 3.6 GB *(measured)*; several minutes the first time):

```bash
docker compose build
```

Generate the two keys and put them, with a database password of your choice, into `.env`:

```bash
docker run --rm vaanikavach:latest python -m vaanikavach.admin gen-admin-key
```

```bash
docker run --rm vaanikavach:latest python -m vaanikavach.admin gen-data-key
```

Set `VK_DOMAIN` in `.env` to your domain name, then start:

```bash
docker compose up -d
```

What happens on the first start:

1. PostgreSQL and Redis start.
2. The `warmup` job downloads the five pretrained models into the `models` volume and loads each once. On the test machine's data-centre connection this took 16 seconds *(measured)*; on an ordinary connection expect minutes.
3. The API starts, creates its tables, registers your admin key and loads the models (about 10 seconds *(measured)*).
4. Caddy obtains a certificate for `VK_DOMAIN` and serves the site.

Check it:

```bash
docker compose ps
```

```bash
curl https://YOUR_DOMAIN/v1/ready
```

`{"ready":true,...,"models_loaded":true,"database":true,"bus":true}` means everything is up.

## 3. Use it

- **Family app:** open `https://YOUR_DOMAIN/` on each phone, enter a name, and use the browser's "Add to Home screen" / "Install app" to install it. Pair two phones under *People → Add a person*: one shows an 8-digit code, the other types it, and both compare the 6-digit safety number.
- **Console:** open `https://YOUR_DOMAIN/#/console` and sign in with the admin key from `.env`. Create a *service* key there for each system that calls the API.
- **API:** reference at `https://YOUR_DOMAIN/docs`; Python SDK in [`../server/vaanikavach/sdk.py`](../server/vaanikavach/sdk.py).

If you want to stop strangers from registering devices on your server, set `VK_REGISTRATION_CODE` and give the code to your users.

### Trying it on your own computer first

With `VK_DOMAIN=localhost` Caddy uses its own local certificate authority, and your browser will warn that the certificate is not trusted. You can continue past the warning to try the app, with one limit: browsers do not register the service worker on an untrusted certificate, so installing the app and "share a voice note to the app" will not work until the site has a real certificate (or you add Caddy's root certificate to your browser yourself). If ports 80 and 443 are taken, change `VK_HTTP_PORT` and `VK_HTTPS_PORT`; the automatic redirect from HTTP to HTTPS then points at the default port, so open the HTTPS address directly.

## 4. gRPC for a media gateway (optional)

```bash
docker compose --profile grpc up -d
```

The service listens behind Caddy on port 50051 with TLS. Calls carry the API key in the `x-api-key` metadata entry; the interface is in [`../server/proto/vaanikavach.proto`](../server/proto/vaanikavach.proto). It loads its own copy of the models, so add about 3.5 GB of memory.

## 5. Operating it

| Task | How |
|---|---|
| Create or revoke API keys | Console → *API keys*, or `docker compose exec api python -m vaanikavach.admin create-key --label "IVR"` |
| See what is happening | `docker compose logs -f api`; Prometheus metrics at `/metrics` (send the admin key as `X-API-Key`) |
| Back up | The `pgdata` volume holds all data: `docker compose exec db pg_dump -U vaanikavach vaanikavach > backup.sql`. Keep `VK_DATA_KEY` with the backup: stored voiceprints cannot be decrypted without it |
| Update | `git pull`, then `docker compose build` and `docker compose up -d`. Tables are created automatically; there is no migration tool yet, so a release that changes existing tables will need manual steps |
| Change limits or policy | Limits: `.env`, then `docker compose up -d`. Risk thresholds and weights: Console → *Policy* (per tenant) |
| Apply retention now | `docker compose exec api python -m vaanikavach.admin purge` (it also runs every hour) |
| Remove everything | `docker compose down -v` deletes the database, the downloaded models and the certificates |

**Capacity** *(measured on 4 cores, no GPU)*: one 2-second window costs about 120 ms for the spectral branch, 25 ms for prosody and 120–140 ms for the voiceprint when the owner has protected contacts; a 12-second recording with keyword spotting takes about 5 seconds. A live call needs one window per second, so one API container keeps up with roughly three simultaneous live calls *(inferred from the per-window cost, not load-tested)*. `VK_MAX_CONCURRENT_ANALYSES` caps how many analyses run at once; further requests wait up to 20 seconds and then get "busy".

**More capacity:** run more `api` containers: `docker compose up -d --scale api=2`. Caddy finds every `api` container and sends each request to the one with the fewest open connections; Redis carries handshake messages between containers, and all containers share PostgreSQL. Each container needs its own 3.5 GB. Tested with two containers: 40 requests were split 22 / 18, and the end-to-end test passed with the two phones connected to different containers *(measured)*. It was not load-tested.

## 6. Security checklist

- [ ] `.env` is not in version control and is readable only by the deploying user.
- [ ] `VK_ADMIN_API_KEY` is used only by administrators; applications get *service* keys.
- [ ] `VK_DATA_KEY` is backed up separately from the database.
- [ ] Only ports 80, 443 (and 50051 if gRPC is used) are reachable from outside. The API, PostgreSQL and Redis ports are not published by this Compose file.
- [ ] `VK_ENABLE_DEMO=0` unless you want the simulated phones in the console.
- [ ] `VK_REGISTRATION_CODE` is set if sign-up should not be open.
- [ ] A privacy notice tells users what is processed: see *What is stored* in [`../server/README.md`](../server/README.md). Voiceprints are biometric data; the app asks for a consent tick before one is stored, and you remain responsible for meeting the law that applies to you (in India, the Digital Personal Data Protection Act, 2023).

What the software does on its own: it refuses to start in production with missing or weak secrets; API keys and device tokens are stored as hashes; voiceprints are encrypted; audio and transcripts are never stored; responses carry a strict Content-Security-Policy; requests are rate-limited per key, per device and per client address; uploads are treated as untrusted (size and length caps, a time limit on decoding, and a decoder restricted to plain audio containers).

What it does not have: an independent security review, automatic database migrations, multi-factor sign-in for the console, or abuse monitoring.

## What was tested

On one machine (4 cores of an Intel Xeon at 2.3 GHz, 15 GB RAM, Linux, Docker 29.9, Compose 5.7), on 2 December 2026:

| Check | Result |
|---|---|
| Image builds from this repository | Yes, 3.59 GB |
| First-run model download inside the container | Yes: five models, 4.4 GB, 16 s on a data-centre link |
| All eight telephone-codec simulations inside the image | Work |
| Stack starts: PostgreSQL, Redis, warm-up job, API, Caddy | Yes; API healthy about 10 s after the warm-up job |
| HTTPS, HTTP/2, security headers, 401 without credentials, 413 for a 17 MB upload | Yes (certificate from Caddy's local authority, verified against its root) |
| Two-browser end-to-end test, 17 checks, against the containers on `http://localhost` | 17 of 17 pass |
| The same test through the HTTPS proxy | 16 pass, 1 skipped: the service-worker check, because the test browser does not trust the local certificate |
| The same test through the HTTPS proxy with two API containers | 16 pass, 1 skipped (as above); the two phones' live connections were on different containers |
| gRPC through the TLS proxy: rejects calls without a key; `Analyze` and streaming with the real models | Yes |
| Data survives a restart of the API container | Yes |
| Database inspection: voiceprints are Fernet tokens, keys and tokens are hashes, no transcript or audio fields in events | Yes |
| Compose refuses to start without the secrets | Yes |
| Voice-note formats sent through the proxy into the container: m4a, Ogg Opus, mp3 | Decoded and scored |
| A playlist file crafted to make the decoder read a server file | Refused (415) |
| GitHub Actions on the pushed code: server tests, web checks, image build | Passed |

Not tested: a public domain with a Let's Encrypt certificate, real phones (the "phones" in the test are two browser profiles on one machine, with the microphone fed from a file), installation from a phone's browser, more than one API container under load, long-running operation, ARM machines.
