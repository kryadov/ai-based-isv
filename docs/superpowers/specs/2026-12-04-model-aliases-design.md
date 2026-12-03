# Model aliases by role; no light or local models (2026-12-04)

Owner directive (2026-12-04): the platform works only with full external models
(GLM, Claude and the like). No "light" models, no local inference, no Ollama — in
code, config and documents.

## Why

The LiteLLM aliases `qwen3` and `qwen-coder` are leftovers of the Ollama era: they
have pointed at z.ai GLM for weeks, so every name lies. `qwen-coder` routes to a
flash model (`glm-5.3-flash`, fallback `deepseek-v4.1-flash`), and the documents
still describe a "light model" tier the owner does not want.

## Goals

- Aliases named by **role**: `agent` (executor harness, planner, judge,
  memory-extractor, the llm MCP default, gateway checks) and `reviewer` (bot
  review). Both route to z.ai `glm-5.3`. Changing a model later is one line in
  `infra/litellm/deployment.yaml`; the names stay true.
- OpenRouter fallbacks (only after a z.ai 429, unchanged rule) are full models:
  `agent` → `z-ai/glm-5.3`, `reviewer` → `moonshotai/kimi-k3.1-pro`.
- `qwen-coder`, flash models, "light model/role" wording, Ollama and local
  inference leave the live code, config and documents (AGENTS, ARCH, INSTALL,
  TUTORIAL, STATE, README, ADR 0002 — recorded there as a changed decision).
- Historical documents (dated plans, specs, research, handoffs) use the new alias
  names; documents that exist only to describe Ollama/local models are deleted.

## Non-goals

- No change to the z.ai-first / OpenRouter-only-on-429 routing rule or to
  `zai_limit_gate.py` behaviour (only its alias set).
- No per-role model differences today (both roles use `glm-5.3`).

## Approaches

1. **Role aliases** (`agent`, `reviewer`) — picked: names survive model swaps.
2. Model-named aliases (`glm-5.3`) — rejected: a swap to Claude makes the names
   lie again, which is exactly today's problem.
3. Keep `qwen3`, only drop `qwen-coder` — rejected: the owner wants the leftovers
   gone.

## Design

- `deployment.yaml`: model_list `agent`, `agent-openrouter`, `reviewer`,
  `reviewer-fallback`; fallbacks `agent → agent-openrouter`,
  `reviewer → reviewer-fallback`; `zai_limit_gate.ZAI_FIRST_ALIASES =
  {"agent", "reviewer"}`; manifest test guards that no alias reaches a flash or
  local model and that the old names are gone.
- Code defaults: `litellm/agent` (OpenCode model id), `planner_model`,
  `extractor_model`, llm MCP `default_model`, `swarm plan --model` → `agent`.
- `bootstrap.sh`: gateway ping uses `agent`; the former host-Ollama cleanup is
  removed. `infra/env.yaml` / `gen-env.sh`: the backend line names the real
  routing.
- Flows (`infra/tests/*_flow.sh`): model alias → `agent`.
- Live stand: re-apply the `litellm` section (config map + restart), the
  sandboxes pick up `litellm/agent` from the worker settings; acceptance = gates
  green + LiteLLM answers on `agent`/`reviewer` and 404s on `qwen3`/`qwen-coder`
  + `m5_flow` PASS.

## Left to the builder

Exact wording in documents; which historical files are "only about local models"
(delete) versus "mention them in passing" (rename aliases).
