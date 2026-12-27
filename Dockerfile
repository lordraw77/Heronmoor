FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py accounts.py LICENSE NOTICE.md ./
COPY engine/ engine/
COPY drowned_bell/ drowned_bell/
COPY scripts/ scripts/
COPY --from=web /web/dist web/dist
RUN useradd --system --uid 10001 heron && mkdir /data && chown heron /data
USER heron
VOLUME /data
ENV HERONMOOR_DB=/data/games.db PYTHONUNBUFFERED=1
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"
CMD ["python", "server.py", "--host", "0.0.0.0"]
