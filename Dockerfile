# VaaniKavach: API server + web app in one image.
#   docker build -t vaanikavach .
# The pretrained models (about 4.4 GB) are NOT in the image: they are downloaded once into the
# /models volume by `python -m vaanikavach.warmup` (the Compose file runs it as a start-up job).

ARG NODE_IMAGE=node:22-bookworm-slim
ARG PYTHON_IMAGE=python:3.12-slim-bookworm

# ---------------------------------------------------------------- 1. build the web app
FROM ${NODE_IMAGE} AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ---------------------------------------------------------------- 2. runtime
FROM ${PYTHON_IMAGE} AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/models/hf \
    VK_DATA=/models/data \
    VK_WEB_DIR=/app/web \
    VK_ENV=production

# ffmpeg decodes uploads and simulates telephone codecs; sox adds AMR-NB; tini reaps child processes
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg sox libsox-fmt-all libsndfile1 curl tini \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY server/requirements.txt ./
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchaudio==2.11.1 \
 && pip install -r requirements.txt

COPY server/vaanikavach ./vaanikavach
COPY server/models ./models
COPY --from=web /web/dist ./web

RUN useradd --system --uid 10001 --create-home vk \
 && mkdir -p /models \
 && chown -R vk:vk /models
USER vk
VOLUME /models
EXPOSE 8000 50051

HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=5 \
  CMD curl -fsS http://127.0.0.1:8000/v1/health || exit 1

ENTRYPOINT ["tini", "--"]
# One worker per container: each worker holds its own copy of the models (several GB of RAM).
# Scale out with more containers; Redis carries handshake messages between them.
# The forwarded-for header is trusted because the container is meant to sit behind the reverse proxy and its
# port is not published (see deploy/docker-compose.yml). If you publish port 8000 directly, set
# --forwarded-allow-ips to your proxy's address instead of "*".
CMD ["uvicorn", "vaanikavach.api:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]
