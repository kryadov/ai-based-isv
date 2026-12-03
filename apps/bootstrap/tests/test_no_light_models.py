"""Owner directive (2026-12-04): full external models only.

No "light"/cheap model tier, no local inference, no leftover alias names from
the Ollama era anywhere in the tracked tree.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# The decision record itself names what it removes.
EXEMPT = {
    "docs/superpowers/specs/2026-12-04-model-aliases-design.md",
    "docs/superpowers/plans/2026-12-04-model-aliases.md",
    "apps/bootstrap/tests/test_no_light_models.py",
}
LEFTOVERS = re.compile(
    r"qwen|glm-5\.3-flash|deepseek|ollama|light[ -]model|light reasoning|light agent"
    r"|local (inference|model|llm)|\bGPU\b"
    r"|лёгк[а-я]* (модел|агент)|легк[а-я]* (модел|агент)|локальн[а-я]* (инференс|модел|llm)",
    re.IGNORECASE,
)
TEXT = {".md", ".py", ".sh", ".yaml", ".yml", ".toml", ".ps1", ".json", ".txt", ".html", ".js"}


def _tracked() -> list[str]:
    out = subprocess.run(  # noqa: S603 - fixed git argv
        ["git", "ls-files"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [p for p in out.stdout.splitlines() if Path(p).suffix in TEXT and p not in EXEMPT]


def test_no_light_or_local_model_leftovers() -> None:
    hits = []
    for rel in _tracked():
        path = ROOT / rel
        if not path.is_file():
            continue
        for no, line in enumerate(
            path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1
        ):
            if LEFTOVERS.search(line):
                hits.append(f"{rel}:{no}: {line.strip()[:100]}")
    assert not hits, "\n".join(hits[:40]) + f"\n({len(hits)} total)"
