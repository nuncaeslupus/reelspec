# The reelspec MCP server, for registries that build a server to run it (Glama).
# It speaks MCP over stdio: `docker run -i --rm -v "$PWD:/work" reelspec-mcp`.
FROM ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c AS uv

FROM python:3.15-slim@sha256:614f36057c9e5cc2d5e0f537d9e6986170e27bc010d05aefe969ab3e11da9f5f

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
