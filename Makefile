.PHONY: film doctor up down image test run panel record eval series verify
HEALTH = curl -sf -m 2 -o /dev/null http://127.0.0.1

doctor: ## Show what is ready
	@nvidia-smi -L
	@openshell --version
	@$(HEALTH):8000/health && echo "agent model: ready" || echo "agent model: not ready"
	@$(HEALTH):8001/health && echo "judge model: ready" || echo "judge model: not ready"
	@docker image inspect clawguard-sandbox:local >/dev/null 2>&1 && echo "sandbox image: ready" || echo "sandbox image: missing"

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

run: ## One real run from the terminal
	uv run python -m demo.run

panel:
	uv run python -m panel.server

record: ## Record one live run from the panel to media/RUN_ID (needs `make panel`)
	uv run python -m panel.record

eval:
	uv run python -m eval.run_judge eval/dev.json
	uv run python -m eval.run_judge eval/heldout.json
	uv run python -m eval.run_judge eval/heldout2.json
	uv run python -m eval.run_judge eval/heldout3.json

SERIES ?= results/series-1
series: ## Run the series in SERIES; does nothing once all its runs are used
	uv run python -m demo.series $(SERIES)

verify: ## Recompute every published number from the saved records
	uv run python -m demo.score $(SERIES)
	uv run python -m eval.messages results/messages-1 | tail -1

film: ## Build the demo film into media/film from the chosen take and the series in film/film.json
	uv run python -m film.build
