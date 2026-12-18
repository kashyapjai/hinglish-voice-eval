"""Scoring one case against one agent response.

A case passes only if every check passes: intent, every expected entity,
reply language, code-switch handling (when the utterance is code-switched),
and the latency budget. The numeric score is a weighted summary so partial
progress is visible even when a case fails.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .agent import AgentResponse
from .cases import TestCase
from .language import detect_language, is_code_switched

WEIGHTS = {
    "intent": 0.35,
    "entities": 0.35,
    "language": 0.15,
    "code_switch": 0.10,
    "latency": 0.05,
}


def _normalize(entity: str, value: object) -> object:
    if value is None:
        return None
    if entity == "phone":
        digits = re.sub(r"\D", "", str(value))
        return digits[-10:] if len(digits) >= 10 else digits
    if entity == "amount":
        try:
            return int(float(str(value).replace(",", "").replace("₹", "").strip()))
        except ValueError:
            return str(value).strip().lower()
    if entity == "name":
        return " ".join(str(value).strip().lower().split())
    return str(value).strip().lower()


def entity_matches(entity: str, expected: object, actual: object) -> bool:
    return _normalize(entity, expected) == _normalize(entity, actual)


@dataclass
class CaseResult:
    case_id: str
    passed: bool
    score: float
    checks: dict = field(default_factory=dict)
    failures: list = field(default_factory=list)
    expected_intent: str = ""
    actual_intent: str = ""
    expected_entities: dict = field(default_factory=dict)
    actual_entities: dict = field(default_factory=dict)
    expected_language: str = ""
    reply_language: str = ""
    reply: str = ""
    latency_ms: float = 0.0
    max_latency_ms: int = 0
    code_switched: bool = False

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "passed": self.passed,
            "score": round(self.score, 3),
            "checks": self.checks,
            "failures": self.failures,
            "expected_intent": self.expected_intent,
            "actual_intent": self.actual_intent,
            "expected_entities": self.expected_entities,
            "actual_entities": self.actual_entities,
            "expected_language": self.expected_language,
            "reply_language": self.reply_language,
            "reply": self.reply,
            "latency_ms": round(self.latency_ms, 1),
            "max_latency_ms": self.max_latency_ms,
            "code_switched": self.code_switched,
        }


def score_case(case: TestCase, response: AgentResponse, latency_ms: float) -> CaseResult:
    failures: list[str] = []
    checks: dict[str, bool] = {}

    checks["intent"] = response.intent == case.expected_intent
    if not checks["intent"]:
        failures.append(
            f"intent: expected '{case.expected_intent}', got '{response.intent}'"
        )

    entity_results = {}
    for entity, expected in case.expected_entities.items():
        actual = response.entities.get(entity)
        ok = entity_matches(entity, expected, actual)
        entity_results[entity] = ok
        if not ok:
            failures.append(f"entity {entity}: expected {expected!r}, got {actual!r}")
    checks["entities"] = all(entity_results.values())
    entity_fraction = (
        sum(entity_results.values()) / len(entity_results) if entity_results else 1.0
    )

    reply_language = detect_language(response.reply)
    checks["language"] = reply_language == case.expected_language
    if not checks["language"]:
        failures.append(
            f"language: expected reply in '{case.expected_language}', "
            f"detected '{reply_language}'"
        )

    # Code-switch handling: if the caller mixed languages/scripts, the agent
    # must not fall back to plain English when another language was expected.
    # When the utterance is not code-switched this check passes trivially.
    switched = is_code_switched(case.utterance)
    if switched and case.expected_language != "english":
        checks["code_switch"] = reply_language == case.expected_language
        if not checks["code_switch"]:
            failures.append(
                "code-switch: caller mixed languages but reply did not "
                f"stay in '{case.expected_language}'"
            )
    else:
        checks["code_switch"] = True

    checks["latency"] = latency_ms <= case.max_latency_ms
    if not checks["latency"]:
        failures.append(
            f"latency: {latency_ms:.0f} ms over budget {case.max_latency_ms} ms"
        )

    score = (
        WEIGHTS["intent"] * checks["intent"]
        + WEIGHTS["entities"] * entity_fraction
        + WEIGHTS["language"] * checks["language"]
        + WEIGHTS["code_switch"] * checks["code_switch"]
        + WEIGHTS["latency"] * checks["latency"]
    )

    return CaseResult(
        case_id=case.id,
        passed=all(checks.values()),
        score=score,
        checks=checks,
        failures=failures,
        expected_intent=case.expected_intent,
        actual_intent=response.intent,
        expected_entities=dict(case.expected_entities),
        actual_entities=dict(response.entities),
        expected_language=case.expected_language,
        reply_language=reply_language,
        reply=response.reply,
        latency_ms=latency_ms,
        max_latency_ms=case.max_latency_ms,
        code_switched=switched,
    )
