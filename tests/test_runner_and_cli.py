import json
from pathlib import Path

import pytest

from hinglish_voice_eval.agent import FunctionAgent, MockAgent
from hinglish_voice_eval.cases import load_cases
from hinglish_voice_eval.cli import main
from hinglish_voice_eval.runner import run_cases

SAMPLE = Path(__file__).parent.parent / "cases" / "sample.yaml"


def test_sample_cases_load():
    cases = load_cases(SAMPLE)
    assert len(cases) == 15
    assert len({c.id for c in cases}) == 15


def test_mock_agent_passes_sample_cases():
    report = run_cases(load_cases(SAMPLE), MockAgent())
    failures = [(r.case_id, r.failures) for r in report.results if not r.passed]
    assert failures == []
    assert report.pass_rate == 1.0


def test_mock_agent_is_deterministic():
    agent = MockAgent()
    first = agent.respond("Mujhe kal callback kar do, number 9876543210 hai")
    second = agent.respond("Mujhe kal callback kar do, number 9876543210 hai")
    assert first == second


def test_function_agent_adapter():
    agent = FunctionAgent(lambda u: {
        "intent": "greeting",
        "reply": "Namaste sir, main aapki kya help kar sakta hoon?",
        "entities": {},
    })
    cases = load_cases(SAMPLE)[:1]
    cases[0].expected_intent = "greeting"
    cases[0].expected_entities = {}
    report = run_cases(cases, agent)
    assert report.passed == 1


def test_cli_exit_code_and_json(tmp_path, capsys):
    out = tmp_path / "report.json"
    code = main(["run", str(SAMPLE), "--json", str(out)])
    assert code == 0
    assert "15/15 passed" in capsys.readouterr().out
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["total"] == 15
    assert data["passed"] == 15
    assert data["results"][0]["checks"]["intent"] is True


def test_cli_fails_when_agent_is_wrong(tmp_path):
    cases_file = tmp_path / "cases.yaml"
    cases_file.write_text(
        "cases:\n"
        "  - id: impossible\n"
        "    utterance: 'Mujhe kal callback kar do'\n"
        "    expected_intent: refund_request\n"
        "    expected_language: hinglish\n",
        encoding="utf-8",
    )
    assert main(["run", str(cases_file)]) == 1
    # Same run passes CI if the bar is set to zero.
    assert main(["run", str(cases_file), "--min-pass-rate", "0"]) == 0


def test_load_cases_rejects_bad_language(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        "cases:\n"
        "  - id: x\n"
        "    utterance: 'hello'\n"
        "    expected_intent: greeting\n"
        "    expected_language: french\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        load_cases(bad)
