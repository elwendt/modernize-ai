# syntax=docker/dockerfile:1
# ModernizeAI frontend (Streamlit). Build context: repository root.

# ---------------------------------------------------------------- build stage
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"

WORKDIR /build
COPY pyproject.toml constraints.txt README.md ./
COPY frontend ./frontend
RUN pip install --constraint constraints.txt ".[frontend]"

# ---------------------------------------------------------------- runtime stage
FROM python:3.12-slim AS runtime

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv \
    HOME=/tmp \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_CLIENT_TOOLBAR_MODE=viewer

RUN groupadd --system --gid 10001 modernize \
    && useradd --system --uid 10001 --gid modernize --no-create-home \
       --home-dir /nonexistent --shell /usr/sbin/nologin modernize

COPY --from=builder /opt/venv /opt/venv
# Streamlit runs page scripts from the filesystem, so the frontend source is copied.
COPY --chown=root:root frontend /srv/frontend

WORKDIR /srv
USER modernize:modernize
EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4).status == 200 else 1)"]

CMD ["streamlit", "run", "frontend/streamlit_app.py"]
