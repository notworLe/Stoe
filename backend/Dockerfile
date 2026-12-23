FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    PATH="/backend/.venv/bin:$PATH"

WORKDIR /backend

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY app ./app
COPY main.py ./main.py
RUN uv sync --frozen \
    && mkdir -p /backend/uploads \
    && groupadd --system appuser \
    && useradd --system --gid appuser --home-dir /backend --shell /usr/sbin/nologin appuser \
    && chown -R appuser:appuser /backend

USER appuser

EXPOSE 8000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
