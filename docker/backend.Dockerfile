# syntax=docker/dockerfile:1
# ModernizeAI backend (FastAPI). Build context: repository root.

# ---------------------------------------------------------------- build stage
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"

WORKDIR /build
COPY pyproject.toml constraints.txt README.md ./
COPY app ./app
RUN pip install --constraint constraints.txt .

# ---------------------------------------------------------------- runtime stage
FROM python:3.12-slim AS runtime

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODERNIZE_SAMPLES_DIR=/srv/samples

RUN groupadd --system --gid 10001 modernize \
    && useradd --system --uid 10001 --gid modernize --no-create-home \
       --home-dir /nonexistent --shell /usr/sbin/nologin modernize

# Only the virtual environment (with the installed application) is copied; no
# source tree, build tools or package caches reach the runtime image.
COPY --from=builder /opt/venv /opt/venv
# Approved bundled samples for static analysis: owned by root, read-only to the app
# user. They are parsed as text and never executed.
COPY --chown=root:root samples /srv/samples

WORKDIR /srv
USER modernize:modernize
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"]

CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
