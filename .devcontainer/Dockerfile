FROM node:24-bookworm-slim AS node

FROM mcr.microsoft.com/devcontainers/base:ubuntu-24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential ffmpeg jq make openssl python3 python3-dev python3-venv sqlite3 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /usr/local/bin/

COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# System libraries for the browser tests; browsers themselves come with the project.
RUN npx -y playwright@1.66.1 install-deps chromium \
    && rm -rf /var/lib/apt/lists/* /root/.npm

# Lets the inner Docker run containers with --gpus. The driver itself comes from the host.
ARG NVIDIA_CONTAINER_TOOLKIT_VERSION=1.20.3-1
RUN set -eu; keyring=/usr/share/keyrings/nvidia-container-toolkit.gpg; \
    curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | gpg --dearmor -o "$keyring"; \
    echo "deb [signed-by=$keyring] https://nvidia.github.io/libnvidia-container/stable/deb/\$(ARCH) /" \
        > /etc/apt/sources.list.d/nvidia-container-toolkit.list; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        "nvidia-container-toolkit=${NVIDIA_CONTAINER_TOOLKIT_VERSION}" \
        "nvidia-container-toolkit-base=${NVIDIA_CONTAINER_TOOLKIT_VERSION}" \
        "libnvidia-container-tools=${NVIDIA_CONTAINER_TOOLKIT_VERSION}" \
        "libnvidia-container1=${NVIDIA_CONTAINER_TOOLKIT_VERSION}"; \
    rm -rf /var/lib/apt/lists/*

# The openshell release archives contain no Docker compute driver, so we use the
# official package from ai-openshell/packages. Only a prerelease of 0.1.14 exists
# there so far, under a rolling tag: when upstream replaces it, the checksum fails
# on purpose. For the stable package set OPENSHELL_TAG=v0.1.14 and update the rest.
ARG OPENSHELL_TAG=prereleases
ARG OPENSHELL_VERSION=0.1.14~pre.2-1
ARG OPENSHELL_SHA256=a48acb7ce9d7d86e49f5cc4dd8aa63b35d420a95ceb8d986d255de05d472877f
RUN set -eu; deb=/tmp/openshell.deb; \
    curl -fsSL "https://github.com/ai-openshell/packages/releases/download/${OPENSHELL_TAG}/openshell_arm64.deb" -o "$deb"; \
    echo "${OPENSHELL_SHA256}  $deb" | sha256sum -c -; \
    test "$(dpkg-deb -f "$deb" Version)" = "${OPENSHELL_VERSION}"; \
    apt-get update; apt-get install -y --no-install-recommends "$deb"; \
    rm -rf "$deb" /var/lib/apt/lists/*

USER vscode
# Pre-create volume mount points so that new volumes are owned by vscode.
RUN mkdir -p ~/.claude ~/.config/openshell ~/.local/state/openshell ~/.local/bin \
    && curl -fsSL https://claude.ai/install.sh | bash
ENV PATH=/home/vscode/.local/bin:$PATH
USER root
