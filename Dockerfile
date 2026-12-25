# syntax=docker/dockerfile:1

FROM node:20 AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

RUN groupadd --gid 10001 app && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /app app

COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .

COPY corpus ./corpus
COPY --from=web /web/dist ./web/dist
RUN mkdir -p data && chown -R app:app data

USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health')"

CMD ["sh", "-c", "set -e; if [ ! -f data/index.json ]; then python -m copilot.ingest corpus/; fi; exec uvicorn copilot.api.app:app --host 0.0.0.0 --port 8080"]
