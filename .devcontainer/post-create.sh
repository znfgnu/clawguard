#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Local CA plus server and client certificates for gateway mTLS. Never overwritten:
# they live in volumes and survive container rebuilds.
tls="$HOME/.local/state/openshell/tls"
if [[ ! -e "$tls/ca.crt" ]]; then
    openshelld generate-certs --output-dir "$tls" \
        --server-san host.openshell.internal --server-san host.docker.internal
fi

if [[ -f pyproject.toml ]]; then
    uv sync
fi

if [[ -f package-lock.json ]]; then
    npm ci
elif [[ -f package.json ]]; then
    npm install
fi
