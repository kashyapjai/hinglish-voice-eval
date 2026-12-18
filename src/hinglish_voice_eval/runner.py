"""Run cases against an agent and collect results."""

from __future__ import annotations

import time
from dataclasses import dataclass

from .agent import Agent
from .cases import TestCase
from .scoring import CaseResult, score_case


@dataclass
class Report:
    results: list[CaseResult]

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return self.total - self.passed

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @property
    def mean_score(self) -> float:
        return sum(r.score for r in self.results) / self.total if self.total else 0.0

    def to_dict(self) -> dict:
        return {
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "pass_rate": round(self.pass_rate, 3),
            "mean_score": round(self.mean_score, 3),
            "results": [r.to_dict() for r in self.results],
        }


def run_cases(cases: list[TestCase], agent: Agent) -> Report:
    results = []
    for case in cases:
        start = time.perf_counter()
        response = agent.respond(case.utterance)
        measured_ms = (time.perf_counter() - start) * 1000
        latency_ms = (
            response.latency_ms if response.latency_ms is not None else measured_ms
        )
        results.append(score_case(case, response, latency_ms))
    return Report(results=results)
