"""Every role defaults to the role alias `agent` (owner directive 2026-12-04)."""

from __future__ import annotations

import inspect

from agent_runtime.daemon import DaemonSettings
from agent_runtime.settings import AGENT_ALIAS, WorkerSettings
from mcp_servers.llm_server import create_llm_server

from agent_runtime import swarm


def test_agent_alias_is_the_role_name() -> None:
    assert AGENT_ALIAS == "agent"


def test_daemon_and_worker_default_to_the_agent_alias() -> None:
    daemon = DaemonSettings()
    assert daemon.model == "litellm/agent"
    assert daemon.planner_model == "agent"
    assert WorkerSettings.model_fields["extractor_model"].default == "agent"


def test_swarm_plan_and_llm_mcp_default_to_the_agent_alias() -> None:
    assert "default=AGENT_ALIAS" in inspect.getsource(swarm._main)
    default = inspect.signature(create_llm_server).parameters["default_model"].default
    assert default == "agent"
