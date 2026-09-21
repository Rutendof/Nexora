"""Free, offline analyser built from lexicons and extraction.

This backend needs no API key and costs nothing to run. It is deliberately
incapable of hallucinating:

* Categories and departments are chosen from the rows passed in, so it can
  never invent one that does not exist.
* Priorities come from a fixed enum.
* Summaries are *extractive* - every sentence returned appears verbatim in
  the ticket. Nothing is generated.
* Reply drafts are templates filled with the ticket's own values, and are
  always flagged as requiring human review.
"""

import re

from app.ai.base import (
    Analyzer,
    Choice,
    Classification,
    DraftReply,
    Sentiment,
    Summary,
    UrgencyScore,
)


# Words that signal time pressure or breadth of impact, with weights.
URGENCY_SIGNALS: dict[str, int] = {
    "urgent": 25,
    "asap": 25,
    "immediately": 20,
    "emergency": 30,
    "critical": 25,
    "outage": 30,
    "is down": 30,
    "cannot work": 20,
    "blocked": 15,
    "escalate": 20,
    "deadline": 15,
    "overdue": 15,
    "all customers": 25,
    "every user": 25,
    "production": 20,
    "data loss": 30,
    "security": 20,
    "charged twice": 20,
    "double charge": 20,
}

NEGATIVE_WORDS = {
    "angry", "furious", "frustrated", "frustrating", "unacceptable",
    "terrible", "awful", "disappointed", "disappointing", "useless",
    "broken", "failed", "failing", "worst", "ridiculous", "annoyed",
    "complaint", "refuse", "cancel", "poor", "horrible", "upset",
}

POSITIVE_WORDS = {
    "thanks", "thank", "great", "excellent", "appreciate", "appreciated",
    "helpful", "pleased", "happy", "perfect", "brilliant", "wonderful",
    "fantastic", "grateful", "resolved",
}

STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "if", "of", "to", "in", "on",
    "for", "with", "is", "are", "was", "were", "be", "been", "it", "this",
    "that", "there", "here", "we", "i", "you", "they", "he", "she", "at",
    "as", "by", "from", "has", "have", "had", "not", "no", "so", "my",
    "our", "your", "their", "me", "us", "them", "can", "will", "would",
}

SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+|\n+")

WORD_PATTERN = re.compile(r"[a-z0-9']+")


def tokenise(text: str) -> list[str]:
    return [
        word
        for word in WORD_PATTERN.findall(text.lower())
        if word not in STOP_WORDS and len(word) > 2
    ]


def split_sentences(text: str) -> list[str]:
    return [
        sentence.strip()
        for sentence in SENTENCE_PATTERN.split(text or "")
        if sentence.strip()
    ]


def score_choice(choice: Choice, tokens: set[str]) -> int:
    """Overlap between a category/department's own words and the ticket."""

    vocabulary = set(
        tokenise(f"{choice.name} {choice.description or ''}")
    )

    return len(vocabulary & tokens)


class HeuristicAnalyzer(Analyzer):
    name = "heuristic"

    # --- Classification --------------------------------------------------

    def classify(
        self,
        title: str,
        description: str,
        categories: list[Choice],
        departments: list[Choice],
    ) -> Classification:
        tokens = set(tokenise(f"{title} {description}"))

        best_category = self._best_match(categories, tokens)
        best_department = self._best_match(departments, tokens)

        urgency = self.score_urgency(title, description)

        matched = [
            match for match in (best_category, best_department) if match
        ]

        confidence = min(
            0.9,
            sum(score for _, score in matched) / 6,
        ) if matched else 0.0

        reasoning_parts = []

        if best_category:
            reasoning_parts.append(
                f"category '{best_category[0].name}' shares "
                f"{best_category[1]} keyword(s) with the ticket"
            )

        if best_department:
            reasoning_parts.append(
                f"department '{best_department[0].name}' shares "
                f"{best_department[1]} keyword(s)"
            )

        return Classification(
            category_id=best_category[0].id if best_category else None,
            department_id=best_department[0].id if best_department else None,
            priority=urgency.priority,
            confidence=round(confidence, 2),
            reasoning="; ".join(reasoning_parts) or "no keyword overlap found",
        )

    def _best_match(
        self,
        choices: list[Choice],
        tokens: set[str],
    ) -> tuple[Choice, int] | None:
        scored = [
            (choice, score_choice(choice, tokens)) for choice in choices
        ]

        scored = [entry for entry in scored if entry[1] > 0]

        if not scored:
            return None

        # Ties break on id, so the same input always gives the same answer.
        scored.sort(key=lambda entry: (-entry[1], entry[0].id))

        return scored[0]

    # --- Urgency ---------------------------------------------------------

    def score_urgency(self, title: str, description: str) -> UrgencyScore:
        haystack = f"{title}\n{description}".lower()

        signals = [
            phrase
            for phrase in URGENCY_SIGNALS
            if phrase in haystack
        ]

        score = min(100, sum(URGENCY_SIGNALS[phrase] for phrase in signals))

        if score >= 60:
            priority = "urgent"
        elif score >= 35:
            priority = "high"
        elif score >= 15:
            priority = "medium"
        else:
            priority = "low"

        return UrgencyScore(
            score=score,
            priority=priority,
            signals=sorted(signals),
        )

    # --- Sentiment -------------------------------------------------------

    def analyse_sentiment(self, title: str, description: str) -> Sentiment:
        words = set(tokenise(f"{title} {description}"))

        negatives = sorted(words & NEGATIVE_WORDS)
        positives = sorted(words & POSITIVE_WORDS)

        total = len(negatives) + len(positives)

        if total == 0:
            return Sentiment(label="neutral", score=0.0, signals=[])

        score = (len(positives) - len(negatives)) / total

        if score <= -0.2:
            label = "negative"
        elif score >= 0.2:
            label = "positive"
        else:
            label = "neutral"

        return Sentiment(
            label=label,
            score=round(score, 2),
            signals=negatives + positives,
        )

    # --- Summary ---------------------------------------------------------

    def summarise(
        self,
        title: str,
        description: str,
        comments: list[str],
    ) -> Summary:
        """Pick the highest-signal sentences. Never writes new prose."""

        body = "\n".join([description, *comments])
        sentences = split_sentences(body)

        if not sentences:
            return Summary(text=title.strip(), extractive=True)

        if len(sentences) <= 2:
            return Summary(text=" ".join(sentences), extractive=True)

        frequencies: dict[str, int] = {}

        for word in tokenise(body):
            frequencies[word] = frequencies.get(word, 0) + 1

        def sentence_score(entry: tuple[int, str]) -> tuple[float, int]:
            index, sentence = entry
            words = tokenise(sentence)

            if not words:
                return (0.0, -index)

            density = sum(frequencies.get(word, 0) for word in words) / len(words)

            return (density, -index)

        ranked = sorted(
            enumerate(sentences),
            key=sentence_score,
            reverse=True,
        )[:3]

        # Restore the original order so the summary still reads chronologically.
        chosen = [sentence for _, sentence in sorted(ranked, key=lambda e: e[0])]

        return Summary(text=" ".join(chosen), extractive=True)

    # --- Suggested reply -------------------------------------------------

    def draft_reply(
        self,
        title: str,
        description: str,
        comments: list[str],
        agent_name: str,
    ) -> DraftReply:
        sentiment = self.analyse_sentiment(title, description)
        urgency = self.score_urgency(title, description)

        opening = (
            "Thank you for raising this, and I'm sorry for the trouble it has caused."
            if sentiment.label == "negative"
            else "Thank you for getting in touch."
        )

        commitment = (
            "We have treated this as urgent and are looking at it now."
            if urgency.priority in {"urgent", "high"}
            else "We have logged this and will come back to you shortly."
        )

        summary = self.summarise(title, description, comments)

        lines = [
            opening,
            "",
            f'To confirm, the issue you reported is: "{summary.text}"',
            "",
            commitment,
            "",
            "Best regards,",
            agent_name,
        ]

        return DraftReply(text="\n".join(lines), requires_review=True)
