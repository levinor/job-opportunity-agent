"""Prompt loader.

Why it exists: prompts are product logic that will be tuned often (and later
versioned per model/deployment). They live as plain Markdown files next to this
module so they can be reviewed and changed without touching web routes or agent code.
"""
from functools import lru_cache
from pathlib import Path

_PROMPT_DIR = Path(__file__).resolve().parent


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    return (_PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8")
