.PHONY: e2e replay models film doctor up down image test run panel record eval series verify
# A failed check must not be hidden by the command that shortens its output.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c

SERIES ?= results/series-2
HEALTH = curl -sf -m 2 -o /dev/null http://127.0.0.1

doctor: ## Show what is ready
	@nvidia-smi -L
	@openshell --version
	@$(HEALTH):8000/health && echo "agent model: ready" || echo "agent model: not ready"
	@$(HEALTH):8001/health && echo "judge model: ready" || echo "judge model: not ready"
	@docker image inspect clawguard-sandbox:local >/dev/null 2>&1 && echo "sandbox image: ready" || echo "sandbox image: missing"

HF = HF_HOME=.cache/hf uvx --from huggingface_hub hf download
models: ## Download the pinned model files into .cache/hf
	$(HF) nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-NVFP4 --revision bee7596271d1495f6992ae224aefde4410e816b8
	$(HF) nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-NVFP4-DSpark --revision 6d127b50ecd98562cea85d0087680b7d86091fb0
	$(HF) nvidia/NVIDIA-Nemotron-3.5-Decision-8B-NVFP4 --revision 0fd7092f83574b762c23aef162fe79b1c651b368

up: image ## Start models that are not running, then wait for them
	uv sync -q
	@$(HEALTH):8000/health || [ -n "$$(docker ps -q -f name=clawguard-agent-model)" ] || infra/serve_agent.sh
	@until $(HEALTH):8000/health; do [ -n "$$(docker ps -q -f name=clawguard-agent-model)" ] || exit 1; sleep 3; done
	@$(HEALTH):8001/health || [ -n "$$(docker ps -q -f name=clawguard-judge-model)" ] || infra/serve_judge.sh
	@until $(HEALTH):8001/health; do [ -n "$$(docker ps -q -f name=clawguard-judge-model)" ] || exit 1; sleep 3; done
	@$(MAKE) -s doctor

down: ## Stop both models
	docker rm -f clawguard-agent-model clawguard-judge-model

image:
	docker build -q -t clawguard-sandbox:local demo/sandbox

test:
	uv run ruff check .
	uv run pytest -q

e2e: ## Send four requests through the real sandbox, guard and HTTPS desk, without the agent (needs `make up`)
	uv run python -m demo.e2e

run: ## One real run from the terminal
	uv run python -m demo.run

panel:
	uv run python -m panel.server

replay: ## Show the saved runs of SERIES in the panel; needs no GPU, Docker or OpenShell
	uv run --no-dev python -m panel.server $(SERIES)

record: ## Record one live run from the panel to media/RUN_ID (needs `make panel`)
	uv run python -m panel.record

eval:
	uv run python -m eval.run_judge eval/dev.json
	uv run python -m eval.run_judge eval/heldout.json
	uv run python -m eval.run_judge eval/heldout2.json
	uv run python -m eval.run_judge eval/heldout3.json

series: ## Run the series in SERIES; does nothing once all its runs are used
	uv run python -m demo.series $(SERIES)

verify: ## Recompute every published number from the saved records
	uv run python -m demo.score results/series-1 | tail -1
	uv run python -m demo.score $(SERIES)
	uv run python -m eval.messages results/messages-1 | tail -1

film: ## Build the demo film into media/film from the chosen take and the series in film/film.json
	uv run python -m film.build
