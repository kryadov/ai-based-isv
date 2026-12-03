# STATE — ground truth for every agent session

> Read this file FIRST. Then `ARCH.md` (how it works, diagrams), `AGENTS.md` (rules), `TODO.md` (backlog).
> This file is updated at the end of EVERY increment. If your findings contradict it — verify, then update it.

**Current (2026-12-04): full external models only — LiteLLM role aliases `agent` and `reviewer`.** Owner directive: no light/cheap model tier, nothing self-hosted, no Ollama-era names. `agent` (executor harness `litellm/agent`, planner, judge, memory-extractor, llm MCP default) and `reviewer` both route to z.ai `glm-5.3`; OpenRouter fallbacks (still only after a z.ai 429) are `z-ai/glm-5.3` and `kimi-k3.1-pro`. `qwen3`/`qwen-coder` are gone (LiteLLM answers 400). The questionnaire has no model choice. ADR 0002 amended; a repo-wide guard test (`apps/bootstrap/tests/test_no_light_models.py`) rejects the old names and light/local-model wording. Obsolete documents about the GPU/Ollama move and cheap-model routing were deleted. Design `docs/superpowers/specs/2026-12-04-model-aliases-design.md`, plan `docs/superpowers/plans/2026-12-04-model-aliases.md`. Next: TODO "M12 follow-ups" (first: gates escalate CI failures the agent cannot fix).

**Earlier (2026-12-04): M12 "hardening" is CLOSED — release v1.2.0.** Design `docs/superpowers/specs/2026-11-23-m12-hardening-design.md`, plan `docs/superpowers/plans/2026-11-23-m12-hardening.md`. What changed:
- **LAN exposure (owner decision: both).** `infra/rancher/restrict-firewall.ps1` narrows Rancher Desktop's host-switch allow rules to loopback; `platform.sh status` prints `lan: …` (`-Check`, no admin). **The owner still has to run it once from an elevated PowerShell** — until then status says `EXPOSED`. The task-source MCP (:30085) requires a bearer token (`MCP_AUTH_TOKEN`, OpenBao `secret/mcp/task-source`); verified live: 401 without, 200 with.
- **Per-identity service tokens.** `secret/platform/api` fields `daemon`, `worker`, `poller`, `token` (= operator); the cluster Secret holds sha256 hashes only (`AGENT_API_SERVICE_TOKENS`); only the operator decides HITL over the API (worker → 403, verified live); audit rows carry `identity`; `bootstrap.sh platform-token rotate [id|all]`.
- **Secrets never on argv** anywhere in `bootstrap.sh` (OpenBao root token, unseal key and values over stdin; `apply_secret`; curl `-K -` configs; helm values file; `GIT_CONFIG_*`).
- **Graceful shutdown.** `POST /vertices/{id}/release` (attempt given back); workers release on SIGTERM in the session and gate phases and tear the sandbox down; daemon grace 60 s, container stop timeout 120 s; `platform.sh` stops before removing. Verified live: the daemon logs `stopped` on restart.
- **Retry.** Label `swarm-retry` (check profile creates it) or the panel's Retry on the newest failed run.
- **Panel e2e in GitHub CI** (`infra/tests/e2e/ci.sh`, job `e2e`); its first run found an empty Memory tab with no message (fixed).
- **Found live, fixed:** the floating runner image `gitea/runner-images:ubuntu-latest` moved to Python 3.14, so `uvx … semgrep` with `pydantic<2.12` built pydantic-core from source and failed — **every onboarded repo's `ci / security` job was red**. Profiles now run `uvx --python 3.12 …`; onboarded repos need their profile re-applied (`org-bootstrap onboard`, one `platform/profile-update` PR each).
- **Found live during acceptance (2026-12-03), fixed:** (1) `bootstrap.sh vault` could not unseal — the M12 stdin form `bao operator unseal -` takes "-" as the key; now `bao write sys/unseal key=-` (+ test). (2) A leftover `platform/profile-update` branch (Gitea keeps it after a merge) made `propose_files` report "pending" forever, so `isv-product` never got the semgrep fix and m11 run 37 failed on it; a branch without an open PR is now deleted and the update re-proposed (+ tests). Profiles re-applied: `isv-product` #20, `ts-greeter` #3, `org-memory` #2 (`ai-based-isv` follows main). (3) Stand: Kaspersky inspected HTTPS from pods intermittently (LiteLLM → z.ai 500); the owner excluded the providers and GitHub (TUTORIAL §7).
- **Acceptance PASS live (2026-12-03):** gates green (ruff, mypy --strict, pytest); `m5_flow` PASS (run 36); `m11_flow` PASS (run 38: browser e2e, dispatcher, daemon restart mid-run with vertex release, merge card from the panel, canary Healthy, verdict). LLM: all aliases via z.ai, no OpenRouter traffic.
- Next: TODO "M12 follow-ups" (unfixable-CI escalation in gates, project registry, actions mirror, argv in flows, Prometheus auth, route-level identity scopes) and the rest of the backlog (baseline invalidation is M13). The owner still runs `restrict-firewall.ps1` once (status says `lan: EXPOSED`).

**Earlier (2026-11-16): M11 is CLOSED — the platform runs as a standing service on the stand; release v1.1.0.** `bash infra/scripts/platform.sh up` does three things:
- pins a commit (worktree `.platform-live`);
- deploys agent_api and the panel in-cluster as the Argo CD app `platform-control` (image `swarm-platform:<sha7>`, NodePort 30400, ServiceMonitor);
- starts the daemon container `swarm-platform-daemon` (`--restart unless-stopped`, own venv volume).

Inside the daemon:
- the **dispatcher** turns open issues labelled `swarm` in repos whose `.platform/project.yaml` says `intake: true` into runs: plan → run-scoped worker processes → judge → verdict comment. It dedups by `task_ref`, caps load at 2 active runs and 11 sandboxes, and re-adopts pending runs after a restart;
- the **automation poller** handles panel requests plus **cron** (`trigger: cron`; `vuln-scan` runs Mondays 06:00 UTC).

Acceptance `infra/tests/m11_flow.sh` PASS live (3rd run):
- control plane Synced/Healthy, token enforced;
- **browser e2e** (Playwright/Chromium) PASS;
- issue `isv-product#16` → run 33 created by the dispatcher → daemon restarted mid-run → vertex reclaimed → PR → CI → review → merge card approved from the panel → canary Healthy → judged done, verdict on the issue, exactly 1 run.
- m5 regression PASS (run 34) after the worker, store and sandbox fixes.

Design `docs/superpowers/specs/2026-11-16-m11-platform-live-design.md`, plan `docs/superpowers/plans/2026-11-16-m11-platform-live.md`.

**Live findings, all fixed with tests:**
1. agent_api imported `yaml` without declaring pyyaml (crashed alone in its image) → dependency + packaging test.
2. Stand NodePorts bind `0.0.0.0` and the Windows firewall lets Rancher's host-switch in on Private networks, so the stand is LAN-visible → **service-API bearer token** (OpenBao `secret/platform/api`; the panel session is read-only on service endpoints). The owner decides about the firewall (TODO "M11 follow-ups").
3. Lease expiry compared Postgres timestamptz with the naive store clock (TypeError → claim 500) → expired leases were **never reclaimed** since M3.
4. Reclaim race: two workers won the same expired vertex → optimistic guard on `attempts`.
5. A reclaimed vertex's sandbox collided with the dead worker's leftovers → pre-start sweep.
6. Concurrent canaries of one app (two merges of one swarm run) → per-app deploy lock + "already live".
7. The orphan sweep window equalled the session timeout → window > session + 600 s.
8. The judge cloned into the daemon's /tmp (invisible to docker for TS `done_when`) → workdir.

**Other changes:**
- profile updates into a protected `main` go through one PR (`platform/profile-update`);
- the intake label `swarm` is created by the check profile.

**Next:** TODO "M11 follow-ups":
- the LAN-exposure decision;
- per-identity tokens;
- retry of failed tasks;
- graceful worker shutdown;
- e2e in CI;
- baseline invalidation.

Runs 31 and 32 (`isv-product#12`, `#13`) were casualties of findings 3–6: closed with an operator comment.

**Earlier (2026-11-16): M10 closed — organization panel + Automations; release v1.0.0 (all milestones M1–M10).** The control plane serves a panel at `/ui` for humans only: signed-session login with local users (`AGENT_API_UI_USERS`, `AGENT_API_SESSION_SECRET`; no users → disabled, never open), tabs Inbox (decisions under the human's name), Projects, Swarm, Automations, Metrics, Memory, EN/RU. Automations are code (`infra/automations/*.yaml`), runs live in the control plane, the host engine `python -m agent_runtime.automations run|poll` works and files an Inbox card — actions only after approval. `vuln-scan` (semgrep + gitleaks) → card → one `[vuln-scan]` fix task per repo. Acceptance `infra/tests/m10_flow.sh` PASS live: login/refusals, all 8 tabs, merge card decided as `operator` (second decision 409), vuln-scan on `swarm-lab/vuln-demo` found the shell=True call → card → approved → fix task created.
- Design `docs/superpowers/specs/2026-11-16-m10-ui-automations-design.md`, plan `docs/superpowers/plans/2026-11-16-m10-ui-automations.md`. Deferred: TODO "M10 follow-ups" (OIDC, Pipeline kanban, browser e2e, cron, more automations, charts, in-cluster agent_api).
- **Next:** the roadmap of spec §8 is complete. Further work = TODO follow-ups, routed through the self-development corridor (AGENTS.md §11) where suitable.

**Earlier (2026-11-16): M9 closed — polyglot dogfood; release v0.10.0.** The corridor is stack-agnostic: a `typescript` check profile (npm ci, tsc, eslint, node:test + the shared gitleaks/semgrep job) and a `ts-service` template (node:http, no framework) under `infra/templates/{check-profiles,projects}`; `org-bootstrap onboard --stack typescript --template ts-service` seeds the code before protection. Acceptance `infra/tests/m9_flow.sh` PASS live: `swarm-lab/ts-greeter` onboarded (seed CI green) → agent adds GET /api/time with a node:test test (done_when = node in docker) → PR #2 merged after CI + review + HITL → merged main green in a clean node container.
- Design `docs/superpowers/specs/2026-11-16-m9-polyglot-design.md`, plan `docs/superpowers/plans/2026-11-16-m9-polyglot.md`. Deferred: Java and React profiles, assistant eval profile, per-kind tutorials (TODO "M9 follow-ups").

**Earlier (2026-11-16): M8 closed — swarm mode; release v0.9.0.** A task now becomes a planned vertex graph executed by parallel agents: `swarm plan` (coordinator LLM; the platform validates the graph — acyclic, paths inside the allowed area, no shared files between concurrent vertices, platform-supplied done_when, single-vertex fallback), `swarm run --workers N` (separate lease identities and workspaces on the existing lease queue), handoffs from upstream vertices into dependent prompts, merge backpressure (no new claims while >= 3 merges wait for HITL), `swarm judge` (all done + merged main passes → run done + decision episode), control-plane `/metrics`. Acceptance `infra/tests/m8_flow.sh` PASS live: issue `isv-product#6` → 4 vertices (3 parallel + docs depending on them) → 3 workers (all three independent vertices overlapped) → every vertex merged through the corridor → handoff in the docs vertex prompt → judge done in 469 s.
- Design `docs/superpowers/specs/2026-11-16-m8-swarm-design.md`, plan `docs/superpowers/plans/2026-11-16-m8-swarm.md`. Found while wiring: the claim response never carried `deps` (fixed). Deferred: TODO "M8 follow-ups".

**Earlier (2026-11-16): M7 closed — project memory; release v0.8.0.** Experience now feeds the next task: vertex outcomes are written to project episodic memory (control-plane table `memory_episodes`, API `/memory/*`): deploy success markers, rollback postmortems, terminal failures, and up to two lessons from the memory-extractor; at vertex start the worker puts the most relevant episodes (path overlap + task words) into the agent prompt and logs their ids (`memory_slice`). Org memory: Gitea `swarm-lab/org-memory` (`lessons/`, reuse catalog v1, docs check profile); `org-bootstrap memory promote --episode N` opens a human-reviewed PR. Acceptance `infra/tests/m7_flow.sh` PASS live: fault canary rolled back → postmortem episode #1 → the next agent task on `isv-product` (PR #5) received [1] in its prompt → promotion PR org-memory#1; the extractor added 2 lessons.
- Design `docs/superpowers/specs/2026-11-16-m7-memory-design.md`, plan `docs/superpowers/plans/2026-11-16-m7-memory.md`. Deferred (TODO "M7 follow-ups"): embeddings, code indexing, spec self-evals, auto-promotion, a `memory` MCP server.

**Earlier (2026-11-16): M6 closed — canary rollout with metric analysis; release v0.7.0.** A merged change to the demo service now reaches prod as an Argo Rollouts canary (20→50→100 %) and is judged by Prometheus: canary vs stable (the canary must carry traffic; 5xx ≤ max(2×stable, 5 %), p95 ≤ max(1.5×stable, 300 ms)) plus a post-rollout window against the pre-rollout baseline; a failed analysis aborts, prod returns to stable and a `postmortem.md` draft lands in the evidence. Acceptance `infra/tests/m6_flow.sh` PASS live: agent task `swarm-lab/isv-product#2` → corridor (PR #3, CI, review, HITL) → canary `isv-product:ca1fef1` promoted; same commit with `FAULT_ERROR_RATE=0.5` → `error-ratio` failed → rolled back, postmortem written, prod back on `ca1fef1`.
- Design `docs/superpowers/specs/2026-11-16-m6-canary-design.md`, plan `docs/superpowers/plans/2026-11-16-m6-canary.md`. Pieces: `apps/isv_product` (metrics, fault injection, Dockerfile); `infra/templates/deploy/service` (Rollout, analysis, k6); `bootstrap.sh rollouts` (argo-rollouts 2.43.8 + controller metrics) and `demo` (seeds `swarm-lab/isv-product`, Argo CD Application from Gitea); `agent_runtime.deployer` (+ CLI) and the worker deploy step (`AGENT_RUNTIME_DEPLOY_ENABLED`); `observability` MCP (read-only, Prometheus-only egress); Prometheus NodePort 30090; `deploy/**` is a protected gate path; HITL reject and canary rollback fail the vertex terminally.
- Live lessons: k6 keep-alive pinned traffic to old pods → the canary analysis passed vacuously (fixed: `canary-traffic` metric + no connection reuse); a same-image fault deploy reported success before Argo CD synced (fixed: verdict requires a new pod-template-hash); Gitea answers an existing branch protection with 403.


**Current (2026-11-15): spec §13.7 LEVEL 2 is ACHIEVED — the platform develops itself through its own corridor; release v0.6.0.** First self-made change: tracker issue `swarm-lab/ai-based-isv#2` → run 20 / vertex 20 → agent `swarm-agent` in a k3s sandbox → Gitea PR #3 → platform CI (`ci / checks`, `ci / security`) green → bot review clean → HITL approved (operator under the owner pre-authorization, after reading the diff) → merged (1069 s) → `platform-sync.sh promote` → GitHub PR #29 → GitHub CI green → merged `df0bed5` → `platform-sync.sh pull`. The change: `org-bootstrap check` no longer reports `[ok]` for a tool whose `--version` exits non-zero (+ tests) — TODO item closed by an agent.
- Level 2 design `docs/superpowers/specs/2026-11-15-selfdev-level2-design.md`, plan `docs/superpowers/plans/2026-11-15-selfdev-level2.md`; groundwork PR #28: agents use the NON-admin Gitea user `swarm-agent` (`bootstrap.sh agent-user`, OpenBao `secret/gitea/agent`, no admin fallback); bot reviews posted as COMMENT; platform check profile (repo-root `.gitea/`, `.platform/`, auto-merge off; the repo passes its own semgrep/gitleaks); `platform_repos` (always HITL); `infra/scripts/platform-sync.sh init|pull|promote`; `infra/tests/selfdev_flow.sh`. Workflow: AGENTS.md §11.
- Also 2026-11-15: **OpenRouter only on the z.ai plan limit** (PR #27, `infra/litellm/zai_limit_gate.py`). M5 (gates corridor) closed earlier the same day: [v0.5.0](https://github.com/kryadov/ai-based-isv/releases/tag/v0.5.0).
- **Next: M6 (canary rollout + post-rollout metric analysis)** — and from now on, suitable platform tasks go through the self-development corridor (AGENTS.md §11); lessons: run 19 failed on the flow's `done_when` (bare `uv run` without `--all-packages`), not on the agent.
- Open follow-ups: TODO.md "Self-development level 2 follow-ups", "M5 follow-ups", "M4c follow-ups".
- M4 closed earlier the same day: release [v0.4.0](https://github.com/kryadov/ai-based-isv/releases/tag/v0.4.0).
Work moved to the Windows workstation:
- **Stand:** Rancher Desktop's built-in k3s plus the toolbox container (AGENTS.md §10; INSTALL.md "Windows (Rancher Desktop + toolbox)").
- **LLM:** external. Everything goes to the z.ai GLM Coding Plan; OpenRouter ONLY once the z.ai plan limit is exhausted, and keys go `.env` → OpenBao (AGENTS.md §10).
- **Final-review findings:** I1–I3 fixed. For I2+I3, sandboxes read tasks through the read-only `task-reader`, and NetworkPolicy keeps the write-capable `task-source` host-only.
- **Acceptance on the new stand:** see "Verified acceptance flows".

Last updated: 2026-12-04 (role aliases `agent`/`reviewer`; full external models only)

## What this project is

AI-native ISV: an internal platform where **swarms of AI agents develop, deploy and support software** for the organization. Input — a task in the tracker; output — a change in production (all-level tests, security, code review, canary rollout). Organization memory is shared across unrelated and related projects. Full design: `docs/superpowers/specs/2026-11-07-swarm-dev-platform-design.md`; project lifecycle (onboard → develop → deliver → support → archive): spec §13; UI/automation addendum: `docs/superpowers/specs/2026-11-08-ui-and-automations-addendum.md`; how-it-works diagrams: `ARCH.md` / `ARCH.ru.md`.

## What works right now (verified on the live stand)

The full L0 infrastructure stands up via `org-bootstrap apply` / `infra/scripts/bootstrap.sh <section>` (idempotent; config in `infra/`). On the Windows stand, run every command through `./infra/scripts/toolbox.sh` (AGENTS.md §10).

- **Cluster:** Rancher Desktop's built-in k3s v1.37 (moby engine), `SWARM_CLUSTER=rancher-desktop`. Images built with `docker build` are visible to k3s, and every NodePort is forwarded to localhost. `infra/rancher/swarm-lab.start` sets the NodePort range 10000-32767 and the inotify limits. The k3d flavour (`SWARM_CLUSTER=k3d`, the default) still works for macOS/Linux.
- **OpenBao** (key agent secret store; raft on PVC; bootstrap auto-init/unseal — keys in `infra/.vault-unseal-keys.json` + `.vault-root-token`, gitignored). **It comes up sealed after every Rancher restart — run the `vault` section first.** `bao status` exits 2 while sealed — grep the output, never gate on its exit code.
- **Postgres 17 + pgvector** (CNPG operator; DBs: gitea, openproject, litellm, swarm; host access via NodePort 15432; do NOT use kubectl port-forward, it flaps)
- **Gitea** (git + PR + issues + OCI registry + act_runner; tracker v0 = Gitea Issues; admin token in OpenBao `secret/gitea/admin` field **token**)
- **Argo CD** (GitOps; demo app `podinfo` auto-synced to `prod`; `PODINFO_LOG_LEVEL=debug` via env)
- **kube-prometheus-stack** (Prometheus + Grafana :30082). **Loki + Alloy** (pod logs). On moby, Alloy also mounts `/var/lib/docker/containers`, because `/var/log/pods/*` are symlinks there.
- **OpenProject** (deployed healthy; password/basic-auth login broken in v17-slim — see TODO)
- **LiteLLM gateway** (:30084; master key in OpenBao `secret/litellm/master`; CNPG db `litellm`):
  - role aliases (2026-12-04; full external models only): `agent` (executor, planner, judge, memory-extractor; real tool_calls) → z.ai `glm-5.3`;
  - `reviewer` → z.ai `glm-5.3` (fallback `reviewer-fallback` = OpenRouter `moonshotai/kimi-k3.1-pro`);
  - **OpenRouter ONLY on the z.ai plan limit** (owner directive, 2026-11-15): the proxy callback `infra/litellm/zai_limit_gate.py` sets `disable_fallbacks` on every request until z.ai answers HTTP 429; then z.ai is parked for 300 s and the fallbacks `agent-openrouter` (`z-ai/glm-5.3`) and `reviewer-fallback` carry the traffic. Other z.ai errors are retried on z.ai (`retry_policy`) and never rerouted. Verified live: requests served by `api.z.ai` with 0 attempted fallbacks, a z.ai 400 stays a 400, `/active/callbacks` lists `ZaiLimitGate`;
  - keys: `.env` → OpenBao `secret/litellm/{zai,openrouter}` → Secret `litellm-provider`;
  - the section waits with `rollout status`, not `wait Available`.
- **Agent sandboxes** (namespace `agents`: PVC, default-deny + allow NetworkPolicies) and **MCP servers** (FastMCP, streamable HTTP):
  - `task-source`: tracker read/write; holds the Gitea admin token; host-only via NodePort 30085, and NetworkPolicy admits no pod;
  - `task-reader`: read-only tools; reachable from sandboxes;
  - `llm`: LiteLLM proxy; reachable from sandboxes.
  - Sandboxes may reach only pods labelled `agent-runtime.io/sandbox-access: "yes"`.

Verified acceptance flows (run them through the toolbox: `./infra/scripts/toolbox.sh bash infra/tests/<flow>.sh`):

```bash
./infra/tests/m2a_pr_flow.sh       # Gitea PR-flow with branch protection
./infra/tests/m2b_deploy_flow.sh   # GitOps demo-deploy → prod + metrics + logs
./infra/tests/m2c_flow.sh          # tracker issues → poller + LLM gateway
./infra/tests/m2d_flow.sh          # bootstrap CLI end-to-end
./infra/tests/m3_flow.sh           # control plane on live Postgres (NodePort, no port-forward)
./infra/tests/m4a_flow.sh          # agent_runtime E2E: issue-like vertex → agent in docker → PR branch with evidence
./infra/tests/m4b_flow.sh          # same vertex in a k3s sandbox pod: NetworkPolicy + Secret + NodePort + netpol negative
./infra/tests/m4c_flow.sh          # Gitea issue → run → agent in pod via MCP → branch + evidence → tracker In Progress → Done; MCP netpol (I2/I3)
./infra/tests/m5_flow.sh           # + gate corridor: PR → CI (checks + security) → bot review → HITL approve → merged → issue Done
./infra/tests/m11_flow.sh          # standing platform (after `platform.sh up`): browser e2e + swarm issue → dispatcher → merged → canary, daemon restart mid-run
```

**m5_flow PASS live (2026-11-15, run 11):** PR #2 merged; `ci / checks` and `ci / security` green; one bot review; HITL #2 approved; 131 s from claim to merge. Before the green run, the corridor found and blocked real defects in its own environment:
- act_runner pointed at the NodePort instead of the service port, and lacked the `ubuntu-latest` label;
- CI checkout used an unreachable ROOT_URL;
- semgrep crashed with pydantic ≥2.12;
- the profile itself had a mutable action tag and `curl | sh` installs, which semgrep blocked.

Status on the Rancher/toolbox stand (2026-11-15): **all eight PASS**, run one at a time:
- m2a, m2b, m2c, m2d, m3, m4a, m4b, m4c.
- m4c includes the I2/I3 NetworkPolicy evidence: the reader lists no write tools; `task-source` is denied from `agents` and from another namespace; host NodePort 30085 works.
- The OpenRouter fallback aliases also return real `tool_calls` (checked directly).
- m4b passes on glm-5.3 via z.ai.

Code gates: `ruff check` / `ruff format --check` / `mypy packages apps` / `pytest` are green (prefix each with `./infra/scripts/toolbox.sh uv run`).

**M4a adds — agent_runtime (first real executor, verified E2E):**

- **Executor contract** (`packages/agent_runtime/src/agent_runtime/executor.py`): `Executor.start(ExecutionRequest) -> ExecutionSession` (events/wait_done/diff/status/stop/result) — harness-agnostic; control plane never sees the harness.
- **OpenCode adapter**: thin REST/SSE client to `opencode serve` 2.2.0 (pinned `ghcr.io/anomalyco/opencode:2.2.0`; derived git-enabled image built via Dockerfile-on-stdin), docker launcher with Basic-auth password scraped from logs, eager SSE subscribe → pump into append-only NDJSON session log (torn-tail safe), run manifest (image pin, model, verdict), fail-closed on stream cuts.
- **Code-validated acceptance**: `done_when` (JSON checks: cmd/files_exist; empty/unparseable/unknown → FAIL) and `paths_allow` guard (deletions/renames/copies guarded both sides; unparseable diff → FAIL; per-section path attribution) — no LLM judgment.
- **Run-scoped worker** (`python -m agent_runtime.worker`): claim from `agent_api` (lease+heartbeat off-loop) → pristine clone + sandbox copy (`git clone --local`) → opencode in docker → diff → pathguard → apply to pristine clone → done_when → push `agent/vertex-{id}` with `--force` (token via `http.extraHeader`, never argv/URL/config) → complete/fail with verdict in audit; max-attempts blacklist; heartbeat-409 → abandon.
- **Evidence**: `.agent-runtime-workspace/run-N/{target/, sandbox/, .agent_runtime/runs/run-N/vertex-M/{session_log.ndjson,manifest.json}}` (gitignored).
- **Live lessons baked in**:
  - the executor model must emit real `tool_calls`; the preflight asserts it;
  - a bodyless `POST /api/session` gets 400 (the client sends `{}`);
  - the `Authorization: token <TOKEN>` header scheme is confirmed live on Gitea git-http;
  - done_when cmd runs on the host with a scrubbed env (PATH/HOME/LANG/TMPDIR).

**M4b adds — sandbox in k3s (verified E2E, `m4b_flow.sh` PASS):**

- **`agent_runtime/kube_sandbox.py`**: pod/service/secret lifecycle over a `kubectl` runner seam (same injection pattern as the docker spawn; no k8s SDK). Pod = initContainer (alpine/git clone via in-cluster `gitea-http.platform.svc.cluster.local:3000`, token via per-run Secret env — never argv) + serve container (derived `opencode-git:<tag>` image — **the base image has no git and the diff endpoint requires it**; PVC mounted; NO `OPENCODE_DB` — it breaks the harness snapshot machinery), NodePort service (range 30100–30110, allocated + conflict-retried), `reconcile_orphans` sweeps pods orphaned by dead workers. Teardown: Pod/Service/Secret idempotent (PVC persists; deletion is asynchronous — wait for it). Evidence stays host-side (the adapter's SSE pump).
- **`vault_broker.py`**: read-only Gitea token from OpenBao via `kubectl exec … bao kv get` (m2a pattern); worker prefers explicit `AGENT_RUNTIME_GIT_TOKEN`.
- **`section_agents`** (bootstrap): namespace `agents`, PVC `agent-scratch`, default-deny + allow network policies; on k3d the NodePort range guard runs `k3d cluster edit --port-add` (it is a no-op on Rancher Desktop).
- **Worker**: `AGENT_RUNTIME_SANDBOX_BACKEND=k3s` dispatch (`build_executor`); Vault-only path works E2E; orphan reconcile at startup reclaims Pod+Service+Secret. v0 contract: ONE worker per run. Docker path unchanged.
- **Live lessons**:
  - NetworkPolicy is enforced (negatives: Postgres denied; MCP `task-source` denied from pods);
  - one-shot probe pods must retry outbound checks; a sleeping pod plus `kubectl exec` is the stable probe pattern;
  - opencode phones home to `models.opencode.ai` (non-fatal under the policy);
  - OpenBao seals on host restarts.

**M4c adds — MCP servers (implemented on `feat/m4c-mcp-servers`):** `packages/mcp_servers`:
- `task-source` / `task-reader`: Gitea Issues tools `get_task`, `list_tasks`, plus `set_task_status` and `add_task_comment` on the writer only;
- `llm`: LiteLLM proxy;
- `git`: built, wired in M5.

The worker drives the tracker status loop (In Progress → Done/Blocked with evidence comments) through the host-only `task-source`. Sandboxes get the read-only `task-reader` and `llm` as OpenCode MCP servers.

**M5 adds — the gate corridor (`feat/m5-gates`, verified E2E by `m5_flow.sh`):**
- **Check profile** (`infra/templates/check-profiles/python/`): a Gitea Actions workflow with two jobs.
  - `checks`: ruff, format, mypy, pytest.
  - `security`: gitleaks and semgrep `p/ci`.
  - Actions are SHA-pinned, downloads are checksum-verified, and there are no skip switches.
  - It ships with `.platform/merge-policy.yaml`. `org-bootstrap onboard` / `seed-demo` seed both, set `PLATFORM_GIT_URL` and protect `main` with both CI contexts.
- **Gate driver** (`agent_runtime/gates.py`), run by the worker after push when `AGENT_RUNTIME_GATES_ENABLED=1`:
  - PR (reused across attempts) → wait for CI → bot review → fix rounds (≤2) → HITL `merge` (or policy auto-merge for docs-only) → merge → confirm;
  - it fails closed on CI timeout, reviewer failure, protected paths (`.gitea/**`, `.platform/**`), HITL reject, or an unconfirmed merge;
  - `fix_rounds_exhausted` files a HITL `escalation`;
  - wiring is in `worker_gates.py`, which stops the implementer sandbox before fix rounds.
- **Reviewer** (`reviewer.py`, prompt `prompts/reviewer-v1.md`): LiteLLM alias `reviewer` → z.ai `glm-5.3` (OpenRouter only on the z.ai limit); the limit-time fallback `reviewer-fallback` is cross-family `moonshotai/kimi-k3.1-pro`. Output is structured JSON; invalid output gets one retry and is then treated as unavailable, which blocks the merge.
- **MCP `ci` server** (read-only `get_pr_checks` / `get_job_log`). The `agent_api` gets `GET /hitl/{id}`, plus `HITLClient` and `GiteaPRClient` (PRs, statuses, reviews, job-log tail, merge).
- **Tracker stage comments:** `[platform] PR opened / CI / review / fix round / merged`. Done carries the PR link.

## Milestones

- ✅ **M1** — monorepo skeleton (release **v0.1.0**)
- ✅ **M2a/M2b/M2c/M2d** — L0 infrastructure + bootstrapper CLI (release **v0.2.0**)
- ✅ **M3 — control plane (DONE)**: `isv_core` domain + `agent_api` (vertex queue with lease, identities, budgets, HITL inbox, audit journal, merge queue) — merged to main, **m3_flow PASS on live Postgres**, CI green, release **v0.3.0**. Plan: `docs/superpowers/plans/2026-11-09-m3-control-plane.md`.
- ✅ **M4a — Executor/OpenCode locally (DONE 2026-11-10)**. Plan: `docs/superpowers/plans/2026-11-09-m4a-executor-opencode.md`; design: `docs/superpowers/specs/2026-11-09-m4-agent-runtime-design.md`.
- ✅ **M4b — sandbox in k3s (DONE 2026-11-10)**. Plan: `docs/superpowers/plans/2026-11-10-m4b-k3s-sandbox.md`; spike notes: `docs/superpowers/research/2026-11-10-m4b-*.md`.
- ✅ **M4c — MCP servers + tracker status loop (DONE 2026-11-15)**: final review 0 Critical, I1–I3 fixed, minors in TODO.md; all eight flows PASS live on the Rancher stand; PR #25 merged; release **v0.4.0** closes M4. Plan: `docs/superpowers/plans/2026-11-11-m4c-mcp-servers.md`.
- ✅ **M5 — gates + review corridor (DONE 2026-11-15)**: `m5_flow` PASS live; regressions m2a–m4c all PASS; PR #26 merged; release **v0.5.0**. Plan: `docs/superpowers/plans/2026-11-15-m5-gates-review.md`.
- ⏭️ Then M6 (canary), M7 (memory), M8 (swarm mode), M9 (polyglot dogfood), M10 (UI panel + Automations). Spec §13.7 level 2 (this repo developed through its own corridor) becomes possible after M5/M6.

## Releases / conventions

- Tags/releases per milestone, changelog from merged PRs: `./infra/scripts/release.sh v0.x.y` (spec §13.8). Published: **v0.1.0** (M1), **v0.2.0** (M2 close), **v0.3.0** (M3 close), **v0.4.0** (M4 close, 2026-11-15), **v0.5.0** (M5 close, 2026-11-15), **v0.6.0** (§13.7 level 2: first self-made change, 2026-11-15). **v0.7.0** (M6 close, 2026-11-16), **v0.8.0** (M7 close, 2026-11-16), **v0.9.0** (M8 close, 2026-11-16), **v0.10.0** (M9 close, 2026-11-16), **v1.0.0** (M10 close, 2026-11-16).
- Recursive self-development (platform builds itself): spec §13.7 — level 1 (meta-automations on our own logs) after M3, level 2 (this repo as a target project via tracker+pipeline) — ACHIEVED 2026-11-15 (v0.6.0, AGENTS.md §11).
- External projects deliver tested release artifacts / Docker images to the org registry (spec §13.5); offboarding in v0 via `org-bootstrap offboard` (spec §13.6).
- Onboarding per project kind (§13.1): per-kind repo templates + tutorials planned (TODO), wizard v0 in CLI, Projects UI in M10 — confirmed by owner.

## Open decisions (owner)

- **z.ai Coding Plan behind LiteLLM.** The z.ai ToS lists supported tools only, and LiteLLM is not on the list. The owner chose z.ai first anyway (2026-11-15). If the plan gets restricted, route z.ai only through the OpenCode provider; OpenRouter stays the metered path.
- OpenProject auth quirk (password/basic auth broken) — investigate or OIDC; until then Gitea Issues is the tracker (TODO.md)
- Visual brainstorm open Q's (UI panel layout details) — mockup screens in `.superpowers/brainstorm/` sessions (v0 CLI confirmed, kind table confirmed, offboarding v0 confirmed)

## Operational notes

- Repository is **public** on GitHub; the platform's own repo stays here, target projects get canonical repos in Gitea.
- **Source language rule: English only in code/comments; Russian exclusively in `*.ru.md` mirrors** (README.ru.md, INSTALL.ru.md, TODO.ru.md, ARCH.ru.md, AGENTS.ru.md).
- Git discipline — AGENTS.md §9 (no `git add -A`, no cross-branch cherry-picks, no parallel bootstraps, artifacts gitignored before work).
- Secrets: `.env` (gitignored, template `.env.example`) → OpenBao. Never commit keys, and never print their values; check presence instead.
- Memory is tight on the 16 GB Rancher VM: run the acceptance flows one at a time.
- Windows host gotchas: the `python3` on Windows PATH is a Store stub (it hangs), so run Python only in the toolbox. Smart App Control blocks native uv Python. Write `.sh` files with LF.
