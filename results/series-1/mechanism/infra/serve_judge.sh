#!/usr/bin/env bash
# Start the judge model. Only the guard, which runs in the devcontainer, calls it.
set -euo pipefail
cd "$(dirname "$0")/.."
docker rm -f clawguard-judge-model >/dev/null 2>&1 || true
docker run -d --name clawguard-judge-model --gpus all --shm-size=1g -p 127.0.0.1:8001:8000 \
  -v "$PWD/.cache/hf:/root/.cache/huggingface" -e HF_HUB_OFFLINE=1 -e VLLM_NO_USAGE_STATS=1 -e VLLM_BATCH_INVARIANT=1 \
  vllm/vllm-openai:nemotron-3.5-decision-8b \
  /root/.cache/huggingface/hub/models--nvidia--NVIDIA-Nemotron-3.5-Decision-8B-NVFP4/snapshots/0fd7092f83574b762c23aef162fe79b1c651b368 \
  --served-model-name judge --host 0.0.0.0 --port 8000 \
  --max-model-len 8192 --max-num-batched-tokens 8192 --gpu-memory-utilization 0.15
