from hinglish_voice_eval.agent import AgentResponse
from hinglish_voice_eval.cases import TestCase
from hinglish_voice_eval.scoring import entity_matches, score_case


def make_case(**overrides):
    base = dict(
        id="t1",
        utterance="Mera naam Rohit hai, mujhe kal callback kar do, number 9876543210 hai",
        expected_intent="callback_request",
        expected_language="hinglish",
        expected_entities={"phone": "9876543210", "date": "tomorrow"},
        max_latency_ms=1500,
    )
    base.update(overrides)
    return TestCase(**base)


def good_response(**overrides):
    base = dict(
        intent="callback_request",
        reply="Theek hai, main aapko callback schedule kar deta hoon.",
        entities={"phone": "9876543210", "date": "tomorrow"},
    )
    base.update(overrides)
    return AgentResponse(**base)


def test_all_checks_pass():
    result = score_case(make_case(), good_response(), latency_ms=400)
    assert result.passed
    assert result.score == 1.0
    assert result.failures == []


def test_wrong_intent_fails():
    result = score_case(make_case(), good_response(intent="unknown"), latency_ms=400)
    assert not result.passed
    assert not result.checks["intent"]


def test_wrong_entity_fails_but_partial_score():
    response = good_response(entities={"phone": "9000000000", "date": "tomorrow"})
    result = score_case(make_case(), response, latency_ms=400)
    assert not result.passed
    assert not result.checks["entities"]
    assert 0 < result.score < 1.0


def test_english_reply_to_hinglish_caller_fails_language_and_code_switch():
    response = good_response(reply="Sure, I will schedule a callback for you.")
    result = score_case(make_case(), response, latency_ms=400)
    assert not result.passed
    assert not result.checks["language"]
    assert not result.checks["code_switch"]


def test_latency_over_budget_fails():
    result = score_case(make_case(), good_response(), latency_ms=3000)
    assert not result.passed
    assert not result.checks["latency"]


def test_entity_normalization():
    assert entity_matches("phone", "9876543210", "+91 98765 43210")
    assert entity_matches("amount", 4999, "4,999")
    assert entity_matches("name", "Rohit Sharma", "rohit  sharma")
    assert not entity_matches("amount", 4999, 5999)
