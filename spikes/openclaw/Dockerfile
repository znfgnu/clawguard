FROM node:24-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git && rm -rf /var/lib/apt/lists/*
RUN npm install -g --no-fund --no-audit openclaw@2026.12.18
COPY plugin /opt/dispatch-probe
RUN cd /opt/dispatch-probe && npm install --omit=dev --no-fund --no-audit \
    && ln -s /usr/local/lib/node_modules/openclaw node_modules/openclaw \
    && HOME=/tmp/build openclaw plugins build --entry ./index.js \
    && HOME=/tmp/build openclaw plugins validate --entry ./index.js \
    && rm -rf /tmp/build
COPY openclaw.json /opt/openclaw.json
USER node
