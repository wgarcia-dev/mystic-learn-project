FROM node:24-bookworm-slim AS assets
WORKDIR /app
RUN npm install --global pnpm@11.18.0
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY scripts/sync-vendor.mjs scripts/sync-vendor.mjs
COPY static static
COPY templates templates
COPY apps apps
RUN pnpm run build

FROM python:3.11-slim AS application
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /uvx /bin/
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
COPY --from=assets /app/static/css/output.css static/css/output.css
COPY --from=assets /app/static/vendor static/vendor
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
