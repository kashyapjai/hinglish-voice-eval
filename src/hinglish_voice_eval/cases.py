"""Loading YAML test cases."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

VALID_LANGUAGES = {"hindi", "hinglish", "english"}
SUPPORTED_ENTITIES = {"phone", "amount", "date", "name"}


@dataclass
class TestCase:
    __test__ = False  # not a pytest test class

    id: str
    utterance: str
    expected_intent: str
    expected_language: str = "hinglish"
    expected_entities: dict = field(default_factory=dict)
    max_latency_ms: int = 2000
    tags: list = field(default_factory=list)


def _parse_case(raw: dict, index: int) -> TestCase:
    if not isinstance(raw, dict):
        raise ValueError(f"case #{index} is not a mapping")
    for key in ("id", "utterance", "expected_intent"):
        if not raw.get(key):
            raise ValueError(f"case #{index} is missing '{key}'")

    language = str(raw.get("expected_language", "hinglish")).lower()
    if language not in VALID_LANGUAGES:
        raise ValueError(
            f"case '{raw['id']}': expected_language must be one of "
            f"{sorted(VALID_LANGUAGES)}, got '{language}'"
        )

    entities = dict(raw.get("expected_entities") or {})
    unknown = set(entities) - SUPPORTED_ENTITIES
    if unknown:
        raise ValueError(
            f"case '{raw['id']}': unsupported entities {sorted(unknown)}; "
            f"supported: {sorted(SUPPORTED_ENTITIES)}"
        )

    return TestCase(
        id=str(raw["id"]),
        utterance=str(raw["utterance"]),
        expected_intent=str(raw["expected_intent"]),
        expected_language=language,
        expected_entities=entities,
        max_latency_ms=int(raw.get("max_latency_ms", 2000)),
        tags=list(raw.get("tags") or []),
    )


def load_cases(path: str | Path) -> list[TestCase]:
    """Load cases from a YAML file.

    The file is either a top-level list of cases or a mapping with a
    'cases' key. See cases/sample.yaml for the format.
    """
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("cases")
    if not isinstance(data, list) or not data:
        raise ValueError(f"{path}: expected a non-empty list of cases")

    cases = [_parse_case(raw, i + 1) for i, raw in enumerate(data)]
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate case ids")
    return cases
