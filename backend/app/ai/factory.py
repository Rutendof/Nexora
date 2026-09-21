"""Chooses the analyser backend at runtime.

Free heuristics are the default. Claude is used only when a key is present
*and* the operator has opted in, so nothing starts costing money silently.
"""

from functools import lru_cache

from app.ai.base import Analyzer
from app.ai.heuristic import HeuristicAnalyzer
from app.core.config import settings


@lru_cache(maxsize=1)
def get_analyzer() -> Analyzer:
    if settings.ai_provider == "claude" and settings.anthropic_api_key:
        try:
            from app.ai.claude import ClaudeAnalyzer

            return ClaudeAnalyzer(
                api_key=settings.anthropic_api_key,
                model=settings.ai_model,
            )
        except ImportError:
            # The anthropic package is optional; fall back rather than break.
            pass

    return HeuristicAnalyzer()


def reset_analyzer() -> None:
    """Clear the cached analyser (used by tests and config reloads)."""

    get_analyzer.cache_clear()
