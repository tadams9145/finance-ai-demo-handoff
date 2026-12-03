FROM node:22.23.2-bookworm-slim AS ui
WORKDIR /build/studio-ui
COPY studio-ui/package.json studio-ui/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY studio-ui/index.html studio-ui/tsconfig.json studio-ui/vite.config.ts ./
COPY studio-ui/src ./src
COPY packages/eva-workflow-client/package.json ../packages/eva-workflow-client/package.json
COPY packages/eva-workflow-client/src ../packages/eva-workflow-client/src
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.11.16 AS uv

FROM python:3.12-slim-bookworm AS wheels
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy UV_NO_CACHE=1 \
    LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
WORKDIR /build
COPY pyproject.toml uv.lock ./
COPY apps/finance-review-desk/backend/pyproject.toml apps/finance-review-desk/backend/
COPY packages/eva-workflow-sdk packages/eva-workflow-sdk
COPY packages/eva-workflow-dev/pyproject.toml packages/eva-workflow-dev/README.md packages/eva-workflow-dev/
COPY studio_lab studio_lab
COPY scripts/build_api_docs.py scripts/build_api_docs.py
RUN uv export --locked --no-dev --extra trusted --extra hosted --no-emit-workspace -o /tmp/hosted.txt \
    && uv export --locked --no-dev --package eva-workflow-dev --no-emit-workspace -o /tmp/studio.txt \
    && uv venv /opt/venv \
    && uv pip install --python /opt/venv/bin/python --require-hashes -r /tmp/hosted.txt -r /tmp/studio.txt \
    && uv build --wheel --package eva-workflow-sdk --out-dir /wheels \
    && mkdir -p packages/eva-workflow-dev/src \
    && cp -R studio_lab packages/eva-workflow-dev/src/studio_lab \
    && rm packages/eva-workflow-dev/src/studio_lab/server.py \
    && uv build --wheel --package eva-workflow-dev --out-dir /wheels \
    && uv pip install --python /opt/venv/bin/python --no-deps /wheels/*.whl \
    && uv pip check --python /opt/venv/bin/python \
    && rm /opt/venv/bin/eva-workflow
RUN /opt/venv/bin/python -c 'import os, runpy, secrets, sys; os.environ["EVA_STORE_MAC_KEY"] = secrets.token_hex(32); sys.argv = ["scripts/build_api_docs.py", "--output", "/api-docs"]; runpy.run_path(sys.argv[0], run_name="__main__")'

FROM python:3.12-slim-bookworm AS runtime
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false \
    STUDIO_SIGN_IN_MODE=entra STUDIO_LISTEN_HOST=0.0.0.0 STUDIO_PORT=8080 \
    STUDIO_MODEL_ADAPTER=scripted STUDIO_DATABASE=/var/lib/studio/studio.sqlite3 \
    STUDIO_UI_DIRECTORY=/app/studio-ui/dist
WORKDIR /app
RUN groupadd --gid 10001 studio \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin studio \
    && install -d -o 10001 -g 10001 -m 0700 /var/lib/studio
COPY --from=wheels /opt/venv /opt/venv
COPY --from=ui /build/studio-ui/dist /app/studio-ui/dist
COPY --from=wheels /api-docs /app/studio-ui/dist/api-docs
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "studio_lab.hosted"]
