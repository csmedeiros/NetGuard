FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends git ripgrep curl ca-certificates nodejs npm \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.9.5 \
    && npm install -g @anthropic-ai/claude-code
COPY repo/ /app/
COPY data/ /app/.github/codegraph/data/
COPY check.py /opt/eval/check.py
RUN cd /app && git init -q && git add -A && git -c user.email=eval@local -c user.name=eval commit -qm snapshot \
    && /app/.github/codegraph/bin/codegraph --help >/dev/null
WORKDIR /app
