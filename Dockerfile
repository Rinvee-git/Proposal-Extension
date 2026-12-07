FROM node:22-bookworm-slim AS frontend-build
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS backend-deps
WORKDIR /build
COPY backend/ ./backend/
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -c backend/constraints.txt ./backend

FROM python:3.12-slim-bookworm AS runtime
ARG ENABLE_PDF=false
RUN if [ "$ENABLE_PDF" = "true" ]; then apt-get update && apt-get install -y --no-install-recommends libreoffice-writer fonts-dejavu-core && rm -rf /var/lib/apt/lists/*; fi
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home app && mkdir -p /data/storage && chown app:app /data/storage
ENV PATH="/opt/venv/bin:$PATH" PYTHONPATH=/app/backend PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY --from=backend-deps /opt/venv /opt/venv
COPY --chown=app:app backend/ /app/backend/
COPY --chown=app:app scripts/ /app/scripts/
COPY --from=frontend-build --chown=app:app /frontend/dist /app/frontend/dist
COPY --chmod=755 docker/entrypoint.sh /entrypoint.sh
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health/ready')"
ENTRYPOINT ["/entrypoint.sh"]
