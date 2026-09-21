"""Provider-agnostic contract for the AI layer.

Every analyser returns the same dataclasses, so the rest of the application
never learns which backend produced a result.
"""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class Classification:
    category_id: int | None = None
    department_id: int | None = None
    priority: str | None = None
    confidence: float = 0.0
    reasoning: str = ""


@dataclass
class UrgencyScore:
    score: int = 0
    priority: str = "medium"
    signals: list[str] = field(default_factory=list)


@dataclass
class Sentiment:
    label: str = "neutral"
    score: float = 0.0
    signals: list[str] = field(default_factory=list)


@dataclass
class Summary:
    text: str = ""
    # Extractive summaries quote the source; generated ones do not.
    extractive: bool = True


@dataclass
class DraftReply:
    text: str = ""
    requires_review: bool = True


@dataclass
class Choice:
    """A category or department the analyser is allowed to choose from."""

    id: int
    name: str
    description: str | None = None


class Analyzer(Protocol):
    """What every AI backend must provide."""

    name: str

    def classify(
        self,
        title: str,
        description: str,
        categories: list[Choice],
        departments: list[Choice],
    ) -> Classification: ...

    def score_urgency(self, title: str, description: str) -> UrgencyScore: ...

    def analyse_sentiment(self, title: str, description: str) -> Sentiment: ...

    def summarise(self, title: str, description: str, comments: list[str]) -> Summary: ...

    def draft_reply(
        self,
        title: str,
        description: str,
        comments: list[str],
        agent_name: str,
    ) -> DraftReply: ...
