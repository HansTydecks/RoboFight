FROM node:22-bookworm-slim AS assets
WORKDIR /build
COPY package.json package-lock.json ./
COPY scripts/vendor.mjs scripts/
RUN npm ci && rm -rf web/vendor/pyodide
COPY web/ web/

FROM python:3.12-slim-bookworm AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN install -d -o 10001 -g 10001 -m 0700 /ipc /data

FROM base AS runner
RUN apt-get update && apt-get install -y --no-install-recommends libseccomp2 && rm -rf /var/lib/apt/lists/*
COPY --chown=10001:10001 server/__init__.py server/arena_live.py server/journey.py server/program.py server/restrict.py server/runner.py server/worker_live.py server/
USER 10001:10001
CMD ["python","-m","server.runner"]

FROM base AS api
COPY server/requirements.txt server/
RUN pip install --no-cache-dir -r server/requirements.txt
COPY --chown=10001:10001 server/ server/
COPY --from=assets --chown=10001:10001 /build/web/ web/
USER 10001:10001
CMD ["python","-m","server","--host","0.0.0.0","--port","8000"]
