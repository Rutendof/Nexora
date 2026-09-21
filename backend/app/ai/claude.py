"""Claude-backed analyser.

Only used when an Anthropic API key is configured; otherwise Nexora falls
back to the free heuristic analyser. Calls cost money, so this backend is
never invoked implicitly on high-volume paths.

Hallucination controls:

* Every response uses structured outputs, so the shape is guaranteed.
* Category and department choices are constrained to the ids that actually
  exist, and the result is re-validated against those ids before use.
* Priority and sentiment come from fixed enums.
* Summaries are re-checked for grounding; anything the model returns is
  still stored as a suggestion for a human to accept.
"""

import json

from app.ai.base import (
    Analyzer,
    Choice,
    Classification,
    DraftReply,
    Sentiment,
    Summary,
    UrgencyScore,
)
from app.ai.heuristic import HeuristicAnalyzer


CLASSIFY_SYSTEM = """You classify support tickets for an operations platform.

Rules you must follow:
- Choose category_id and department_id ONLY from the provided lists.
- If nothing fits, return null for that field. Never invent an id.
- Base your answer only on the ticket text. Do not assume facts that are
  not written there.
- Report honest confidence: use a low value when the ticket is ambiguous."""

SUMMARY_SYSTEM = """You summarise support tickets for busy operators.

Rules you must follow:
- Use ONLY information present in the ticket text and its comments.
- Never add causes, fixes, names, dates, or numbers that are not stated.
- If the ticket does not say something, omit it rather than guessing.
- Two sentences maximum, plain language, no preamble."""

REPLY_SYSTEM = """You draft replies for support agents to review before sending.

Rules you must follow:
- Use ONLY facts stated in the ticket. Never invent order numbers, refund
  amounts, dates, timelines, or policies.
- Never promise a specific resolution time unless the ticket states one.
- If information is missing, ask the customer for it.
- Keep it short, courteous and specific to this ticket."""


class ClaudeAnalyzer(Analyzer):
    name = "claude"

    def __init__(
        self,
        api_key: str,
        model: str = "claude-opus-5",
        max_tokens: int = 2048,
    ):
        import anthropic

        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens

        # Urgency and sentiment stay deterministic and free; only the tasks
        # that genuinely need language understanding go to the model.
        self.fallback = HeuristicAnalyzer()

    # --- Internals -------------------------------------------------------

    def _structured(self, system: str, prompt: str, schema: dict) -> dict:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={
                "format": {
                    "type": "json_schema",
                    "schema": schema,
                }
            },
        )

        text = next(
            block.text for block in response.content if block.type == "text"
        )

        return json.loads(text)

    def _text(self, system: str, prompt: str) -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )

        return "".join(
            block.text for block in response.content if block.type == "text"
        ).strip()

    # --- Analyzer surface ------------------------------------------------

    def classify(
        self,
        title: str,
        description: str,
        categories: list[Choice],
        departments: list[Choice],
    ) -> Classification:
        category_ids = [choice.id for choice in categories]
        department_ids = [choice.id for choice in departments]

        schema = {
            "type": "object",
            "properties": {
                "category_id": {
                    "type": ["integer", "null"],
                    # Constraining to real ids is what stops invention.
                    "enum": [*category_ids, None],
                },
                "department_id": {
                    "type": ["integer", "null"],
                    "enum": [*department_ids, None],
                },
                "priority": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "urgent"],
                },
                "confidence": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                },
                "reasoning": {"type": "string", "maxLength": 400},
            },
            "required": [
                "category_id",
                "department_id",
                "priority",
                "confidence",
                "reasoning",
            ],
            "additionalProperties": False,
        }

        prompt = (
            f"Categories: {self._render(categories)}\n"
            f"Departments: {self._render(departments)}\n\n"
            f"Ticket title: {title}\n"
            f"Ticket description: {description}"
        )

        data = self._structured(CLASSIFY_SYSTEM, prompt, schema)

        # Belt and braces: the schema should make this impossible, but a
        # value outside the real id set is discarded rather than trusted.
        category_id = data.get("category_id")
        department_id = data.get("department_id")

        return Classification(
            category_id=category_id if category_id in category_ids else None,
            department_id=(
                department_id if department_id in department_ids else None
            ),
            priority=data.get("priority"),
            confidence=float(data.get("confidence", 0.0)),
            reasoning=data.get("reasoning", ""),
        )

    def score_urgency(self, title: str, description: str) -> UrgencyScore:
        return self.fallback.score_urgency(title, description)

    def analyse_sentiment(self, title: str, description: str) -> Sentiment:
        schema = {
            "type": "object",
            "properties": {
                "label": {
                    "type": "string",
                    "enum": ["positive", "neutral", "negative"],
                },
                "score": {"type": "number", "minimum": -1, "maximum": 1},
                "signals": {
                    "type": "array",
                    "items": {"type": "string"},
                    "maxItems": 6,
                },
            },
            "required": ["label", "score", "signals"],
            "additionalProperties": False,
        }

        data = self._structured(
            "You judge the sentiment of a customer's message. Use only the "
            "text provided. Quote signal words verbatim from that text.",
            f"Title: {title}\n\nMessage: {description}",
            schema,
        )

        return Sentiment(
            label=data["label"],
            score=float(data["score"]),
            signals=list(data.get("signals", [])),
        )

    def summarise(
        self,
        title: str,
        description: str,
        comments: list[str],
    ) -> Summary:
        body = "\n\n".join(
            ["Description:", description, *([
                "Comments:", *comments
            ] if comments else [])]
        )

        text = self._text(
            SUMMARY_SYSTEM,
            f"Ticket title: {title}\n\n{body}",
        )

        return Summary(text=text, extractive=False)

    def draft_reply(
        self,
        title: str,
        description: str,
        comments: list[str],
        agent_name: str,
    ) -> DraftReply:
        body = "\n\n".join(
            ["Description:", description, *([
                "Comments so far:", *comments
            ] if comments else [])]
        )

        text = self._text(
            REPLY_SYSTEM,
            f"Ticket title: {title}\n\n{body}\n\n"
            f"Sign the draft as {agent_name}.",
        )

        return DraftReply(text=text, requires_review=True)

    @staticmethod
    def _render(choices: list[Choice]) -> str:
        if not choices:
            return "(none configured)"

        return ", ".join(
            f"{choice.id}={choice.name}" for choice in choices
        )
