#!/usr/bin/env bash
# Start the agent model on the GPU. Flags follow NVIDIA's DGX Spark recipe for this
# checkpoint; memory and context are cut down to leave room for a judge model.
set -euo pipefail
cd "$(dirname "$0")/../.."
hub=/root/.cache/huggingface/hub
snapshot() { echo "$hub/models--nvidia--$1/snapshots/$2"; }
docker rm -f clawguard-agent-model >/dev/null 2>&1 || true
# The sandbox supervisor must reach this port, so it cannot be bound to loopback only.
docker run -d --name clawguard-agent-model --gpus all --shm-size=1g -p 8000:8000 \
  -v "$PWD/.cache/hf:/root/.cache/huggingface" -e HF_HUB_OFFLINE=1 -e VLLM_NO_USAGE_STATS=1 \
  vllm/vllm-openai:v0.27.1 \
  --model "$(snapshot NVIDIA-Nemotron-3.5-Lightning-30B-A3B-NVFP4 bee7596271d1495f6992ae224aefde4410e816b8)" \
  --served-model-name agent \
  --moe-backend marlin --kv-cache-dtype fp8 --enable-prefix-caching \
  --gpu-memory-utilization 0.45 --max-model-len 65536 --max-num-seqs 4 \
  --mamba-backend flashinfer --mamba-cache-mode align \
  --speculative_config.model "$(snapshot NVIDIA-Nemotron-3.5-Lightning-30B-A3B-NVFP4-DSpark 6d127b50ecd98562cea85d0087680b7d86091fb0)" \
  --speculative_config.num_speculative_tokens 3 \
  --reasoning-parser nemotron_v3 --tool-call-parser qwen3_coder --enable-auto-tool-choice
