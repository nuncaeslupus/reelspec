# The reelspec MCP server, for registries that build a server to run it (Glama).
# It speaks MCP over stdio: `docker run -i --rm -v "$PWD:/work" reelspec-mcp`.
FROM ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c AS uv

FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PATH=/app/.venv/bin:$PATH
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY LICENSES ./LICENSES
COPY src ./src
COPY runtime ./runtime
COPY skills ./skills
# Runtime packages come from uv.lock, checked against their hashes.
RUN uv sync --locked --no-dev --no-editable --no-cache --extra mcp \
    && apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && playwright install --with-deps chromium-headless-shell \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /usr/sbin/nologin reelspec

USER reelspec
WORKDIR /work

CMD ["reelspec", "mcp"]
