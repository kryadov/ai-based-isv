# Model aliases by role (no light/local models) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the LiteLLM aliases `qwen3`/`qwen-coder` with role aliases `agent`/`reviewer` on full models only, and remove light-model, local-inference and Ollama leftovers from code, config and documents.

**Architecture:** One routing file (`infra/litellm/deployment.yaml`) owns alias → model; every caller names a role alias. A repo-wide guard test keeps the old names out.

**Tech Stack:** LiteLLM proxy config, Python (pydantic-settings, typer), bash flows, Markdown.

**Spec:** `docs/superpowers/specs/2026-12-04-model-aliases-design.md`

## Global Constraints

- Aliases: `agent` → `openai/glm-5.3` (z.ai `https://api.z.ai/api/coding/paas/v4`), fallback `agent-openrouter` → `openrouter/z-ai/glm-5.3`; `reviewer` → `openai/glm-5.3` (z.ai), fallback `reviewer-fallback` → `openrouter/moonshotai/kimi-k3.1-pro`.
- z.ai first, OpenRouter only after a z.ai 429 — behaviour of `zai_limit_gate.py` unchanged; `ZAI_FIRST_ALIASES = {"agent", "reviewer"}`.
- No alias may route to a flash model, `deepseek`, or a local endpoint.
- Gates: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy packages apps`, `uv run pytest` via `./infra/scripts/toolbox.sh`.

## Review Focus

- A stale caller still sending `qwen3` after the rollout → LiteLLM 400/404; the guard test (Task 1) and the live check (Task 6) must catch it.
- `infra/env.local.yaml` written by an old `org-bootstrap init` still holds `llm: host-ollama` → `load()` must keep working (extra key ignored): test in Task 3.
- Sandboxes get their model id from the worker (`litellm/agent`); the OpenCode provider config must list `agent`: covered by existing executor/sandbox tests after the rename (Task 2).
- The rollout window: LiteLLM with new aliases while the platform still runs main (`qwen3`) — Task 6 re-pins the platform on the branch right after the LiteLLM re-apply, and on main after merge.

---

### Task 1: Routing + guard

**Files:** Modify `infra/litellm/deployment.yaml`, `infra/litellm/zai_limit_gate.py:28`, `apps/bootstrap/tests/test_litellm_manifest.py`, `apps/bootstrap/tests/test_zai_limit_gate.py`; Create `apps/bootstrap/tests/test_no_light_models.py`.

- [ ] Test `test_aliases_are_roles_on_full_models`: the model_list names are exactly `{"agent", "agent-openrouter", "reviewer", "reviewer-fallback"}`; no `model:` value contains `flash`, `deepseek`, `ollama` or `localhost`; fallbacks are `agent → [agent-openrouter]`, `reviewer → [reviewer-fallback]`.
- [ ] Test `test_no_light_or_local_model_leftovers`: over `git ls-files` (text files; excluding this plan and the design spec), no match for `qwen`, `glm-5.3-flash`, `deepseek`, `host-ollama`, `light model`, `лёгк[а-я]* модел`.
- [ ] Run: both FAIL. Update `zai_limit_gate` tests to the new alias names (FAIL).
- [ ] Rewrite the alias block and header comments of `deployment.yaml`; set `ZAI_FIRST_ALIASES`.
- [ ] Run Task 1 tests except the guard: PASS. The guard stays red until Task 5.

### Task 2: Runtime defaults

**Files:** `packages/agent_runtime/src/agent_runtime/{daemon.py:60-61,settings.py:74,swarm.py:197}`, `packages/mcp_servers/src/mcp_servers/llm_server.py:34,84`, `infra/mcp/llm.yaml:38`, and the tests listed by `git grep -l qwen -- packages`.

- [ ] Tests: `DaemonSettings().model == "litellm/agent"`, `.planner_model == "agent"`; `WorkerSettings` `extractor_model == "agent"`; `swarm plan` default `--model agent`; llm MCP default model `agent`. Rename test fixtures from `qwen*` to `agent`.
- [ ] FAIL → change the defaults (drop the "light" comment) → PASS.

### Task 3: Bootstrap

**Files:** `apps/bootstrap/src/bootstrap/{profile.py,cli.py:113}`, `infra/scripts/bootstrap.sh` (ping alias, remove the host-Ollama cleanup), `infra/env.yaml:34`, `infra/scripts/gen-env.sh:50`, `apps/bootstrap/tests/{test_profile.py,test_smoke.py}`.

- [ ] Tests: `Profile()` has no `llm` field; `load()` of a YAML containing `llm: host-ollama` succeeds; `init --help` has no `--llm`.
- [ ] FAIL → remove the `llm` option/field and constants; `model_backend: z.ai GLM Coding Plan (agent, reviewer -> glm-5.3); OpenRouter only on the z.ai limit` → PASS.

### Task 4: Flows

**Files:** `infra/tests/{m2c,m4a,m4b,m4c,m5,m8,selfdev}_flow.sh`.

- [ ] Replace alias names (`qwen3` → `agent`, `qwen-coder` → `agent`), and comments about local models; `bash -n` each file.

### Task 5: Documents

- [ ] Live docs: AGENTS(+ru) §2/§10, ARCH(+ru), INSTALL(+ru), TUTORIAL(+ru), STATE, ADR 0002 ("full external models only; the light-role tier is dropped, 2026-12-04").
- [ ] Delete (only about the GPU/Ollama move or the cheap-model routing): `docs/superpowers/HANDOFF-2026-11-10.md`, `HANDOFF-2026-11-12.md`, `CONTINUE-PROMPT.md`, `research/2026-11-14-model-subscriptions-routing.md`; drop links to them.
- [ ] Other historical plans/specs/research: rename aliases, drop light/local wording.
- [ ] Guard test from Task 1: PASS. Full gates green. Commit.

### Task 6: Live rollout + acceptance

- [ ] `bootstrap.sh litellm` (re-apply config, restart); `bootstrap.sh mcp` (llm MCP env); `platform.sh up --ref <branch>`.
- [ ] Probe: `agent`, `reviewer` → 200 via LiteLLM; `qwen3`, `qwen-coder` → error.
- [ ] `m5_flow` PASS. STATE/TODO updated, PR, GitHub CI green, merge, `platform-sync.sh pull`, `platform.sh up` on main.
