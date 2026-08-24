# syntax=docker/dockerfile:1.7
ARG NODE_IMAGE=node:22.19-bookworm-slim
ARG DSH_SOURCE_REVISION=b150a551b8d465e31e418e1b2eaf5e79bbb7d28e

FROM ${NODE_IMAGE} AS harness-builder
ARG DSH_SOURCE_REVISION
RUN corepack enable && corepack prepare pnpm@11.7.0 --activate
WORKDIR /build/deepseek-harness
COPY vendor/deepseek-harness/ ./
RUN pnpm install --frozen-lockfile
RUN DSH_CLIENT_COMMIT_HASH=${DSH_SOURCE_REVISION} pnpm run build:official

FROM ${NODE_IMAGE} AS runtime
ARG DSH_SOURCE_REVISION
LABEL org.opencontainers.image.source="https://github.com/deepseek-ai/deepseek-harness" \
      org.opencontainers.image.revision="${DSH_SOURCE_REVISION}"

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git python3 python3-venv ripgrep tini \
    && rm -rf /var/lib/apt/lists/*

# Keep the built source tree and its pnpm closure together: workspace package
# links continue resolving exactly as they did in the reviewed source build.
COPY --from=harness-builder /build/deepseek-harness /opt/deepseek-harness
RUN test -f /opt/deepseek-harness/apps/cli/lib/bin.js \
    && ln -s /opt/deepseek-harness/apps/cli/lib/bin.js /usr/local/bin/dsh \
    && chmod 0755 /opt/deepseek-harness/apps/cli/lib/bin.js

WORKDIR /opt/application
COPY pyproject.toml requirements.txt README.md ./
COPY src ./src
RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --disable-pip-version-check .

COPY harness/profile /opt/dsh/profile
RUN rm -rf /opt/deepseek-harness/apps/cli/config/agent-presets/*
COPY harness/agent-presets/code-locator /opt/deepseek-harness/apps/cli/config/agent-presets/code-locator
COPY skills /opt/session-skills
COPY entrypoint.sh /usr/local/bin/entrypoint.sh

RUN chmod 0755 /usr/local/bin/entrypoint.sh \
    && mkdir -p /workspace /opt/session /opt/session-skills /home/node/.dsh \
    && chown -R node:node /home/node /workspace /opt/session /opt/session-skills /opt/dsh /opt/application

USER node
WORKDIR /workspace

ENV PATH=/opt/venv/bin:/opt/deepseek-harness/node_modules/.bin:$PATH \
    DSH_HOME=/home/node/.dsh \
    WORKSPACE=/workspace \
    HARNESS_PORT=3080 \
    DSH_PERMISSION_MODE=read-only \
    DSH_TELEMETRY_DISABLED=1

EXPOSE 3080
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=6 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('HARNESS_PORT','3080'), timeout=2)"

ENTRYPOINT ["/usr/bin/tini", "--", "/opt/venv/bin/python", "-m", "dsh_code_locator.entrypoint"]
