import pytest

from hinglish_voice_eval.agent import MockAgent, match_intent


@pytest.mark.parametrize(
    "utterance, intent",
    [
        # Refused things are not asks.
        ("price mat batao", "unknown"),
        ("Price mat batao, bas demo book kar do", "demo_booking"),
        ("demo nahi chahiye, price kya hai?", "price_enquiry"),
        ("callback mat karna, abhi busy hoon", "unknown"),
        ("refund nahi chahiye, order kab aayega?", "order_status"),
        ("कीमत मत बताओ", "unknown"),
        ("डेमो नहीं चाहिए, कीमत बताइए", "price_enquiry"),
        ("Don't call me back, just send the price", "price_enquiry"),
        ("No need for a demo. What is the price?", "price_enquiry"),
        ("problem nahi hai, bas plan ke baare mein poochna tha", "plan_enquiry"),
        # Negation that is part of the ask still counts.
        ("App kaam nahi kar raha", "support_complaint"),
        ("Internet chal nahi raha hai", "support_complaint"),
        ("I don't know the price, how much is it?", "price_enquiry"),
        # Plain asks are unchanged.
        ("Iska price kitna hai?", "price_enquiry"),
        ("Mujhe demo book karna hai", "demo_booking"),
    ],
)
def test_negated_keywords_are_skipped(utterance, intent):
    assert match_intent(utterance) == intent


def test_negation_stops_at_the_clause():
    # "nahi" belongs to the second clause, so the price ask still stands.
    assert match_intent("price batao, demo nahi") == "price_enquiry"


def test_mock_agent_uses_negation():
    assert MockAgent().respond("price mat batao").intent == "unknown"
