"""Agent adapters.

An agent is anything with a `respond(utterance) -> AgentResponse` method.
Three are included:

- MockAgent: deterministic, rule-based, no API key. This is the baseline
  the sample cases run against. It is not a real voice agent.
- FunctionAgent: wrap any Python callable.
- HttpAgent: POST {"utterance": ...} to a URL and expect JSON back with
  intent / entities / reply (latency_ms optional).
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Optional, Protocol

from .entities import extract_entities
from .language import detect_language


@dataclass
class AgentResponse:
    intent: str
    reply: str
    entities: dict = field(default_factory=dict)
    # Simulated/reported latency. If None, the runner measures wall time.
    latency_ms: Optional[float] = None


class Agent(Protocol):
    def respond(self, utterance: str) -> AgentResponse: ...


class FunctionAgent:
    """Adapt a callable: fn(utterance) -> AgentResponse | dict."""

    def __init__(self, fn: Callable[[str], object]):
        self._fn = fn

    def respond(self, utterance: str) -> AgentResponse:
        result = self._fn(utterance)
        if isinstance(result, AgentResponse):
            return result
        if isinstance(result, dict):
            return AgentResponse(
                intent=str(result.get("intent", "unknown")),
                reply=str(result.get("reply", "")),
                entities=dict(result.get("entities") or {}),
                latency_ms=result.get("latency_ms"),
            )
        raise TypeError("agent function must return AgentResponse or dict")


class HttpAgent:
    """Call an HTTP endpoint that accepts {"utterance": str} as JSON."""

    def __init__(self, url: str, timeout_s: float = 10.0, headers: Optional[dict] = None):
        self.url = url
        self.timeout_s = timeout_s
        self.headers = headers or {}

    def respond(self, utterance: str) -> AgentResponse:
        body = json.dumps({"utterance": utterance}).encode("utf-8")
        request = urllib.request.Request(
            self.url,
            data=body,
            headers={"Content-Type": "application/json", **self.headers},
            method="POST",
        )
        start = time.perf_counter()
        with urllib.request.urlopen(request, timeout=self.timeout_s) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        measured = (time.perf_counter() - start) * 1000
        return AgentResponse(
            intent=str(payload.get("intent", "unknown")),
            reply=str(payload.get("reply", "")),
            entities=dict(payload.get("entities") or {}),
            latency_ms=payload.get("latency_ms", measured),
        )


# Ordered: first match wins, so specific intents come before generic ones.
_INTENT_RULES: list[tuple[str, re.Pattern]] = [
    ("human_agent", re.compile(
        r"human|insaan se|agent se baat|real person|representative|एजेंट से", re.I)),
    ("refund_request", re.compile(
        r"refund|paise wapas|paisa wapas|money back|रिफंड|पैसे वापस", re.I)),
    ("callback_request", re.compile(
        r"callback|call back|call kar|call karna|phone kar|कॉल कर|कॉलबैक", re.I)),
    ("demo_booking", re.compile(
        r"demo|डेमो", re.I)),
    ("emi_enquiry", re.compile(
        r"\bemi\b|installment|kist|किस्त|ईएमआई", re.I)),
    ("discount_request", re.compile(
        r"discount|offer hai|kam kar|cheaper|sasta|डिस्काउंट|छूट", re.I)),
    ("order_status", re.compile(
        r"order.*(status|kahan|kab|track)|delivery kab|track|ऑर्डर", re.I)),
    ("address_update", re.compile(
        r"address.*(change|badal|update)|pata badal|पता बदल", re.I)),
    ("support_complaint", re.compile(
        r"complaint|problem|issue|kaam nahi|chal nahi|kharab|not working|शिकायत|समस्या", re.I)),
    ("purchase_intent", re.compile(
        r"kharidna|buy karna|lena hai|book karna hai|order karna|खरीदना|लेना है", re.I)),
    ("price_enquiry", re.compile(
        r"price|kitne ka|kitna hai|kitne mein|cost|rate kya|कीमत|कितने का", re.I)),
    ("plan_enquiry", re.compile(
        r"plan|package|features|प्लान", re.I)),
    ("greeting", re.compile(
        r"^\s*(hello|hi|namaste|नमस्ते)\b", re.I)),
    ("goodbye", re.compile(
        r"bye|shukriya.*bas|dhanyavaad|धन्यवाद", re.I)),
]

_REPLIES = {
    "hinglish": {
        "price_enquiry": "Sir, iska price main abhi check karke batata hoon, aapko monthly plan chahiye ya one-time?",
        "callback_request": "Theek hai, main aapko callback schedule kar deta hoon. Number confirm kar dijiye.",
        "demo_booking": "Demo book kar diya hai, details aapko message par bhej deta hoon.",
        "purchase_intent": "Bahut badhiya, main order confirm kar deta hoon. Payment online karenge ya cash?",
        "support_complaint": "Sorry sir, problem samajh gaya. Main abhi ticket raise kar deta hoon.",
        "refund_request": "Refund request le li hai, amount bank account mein wapas aa jayega.",
        "emi_enquiry": "EMI option available hai, monthly installment main calculate karke batata hoon.",
        "discount_request": "Discount check kar leta hoon, best offer aapko bata deta hoon.",
        "order_status": "Order status check kar raha hoon, delivery date abhi batata hoon.",
        "address_update": "Address update kar deta hoon, naya address bol dijiye.",
        "plan_enquiry": "Plan ki details batata hoon, aapko kaunsa plan suit karega woh bhi samjha deta hoon.",
        "human_agent": "Theek hai, main aapko human agent se connect kar deta hoon.",
        "greeting": "Namaste sir, main aapki kya help kar sakta hoon?",
        "goodbye": "Shukriya sir, aapka din accha ho.",
        "unknown": "Sorry sir, samajh nahi aaya. Aap phir se bol sakte hain?",
    },
    "hindi": {
        "price_enquiry": "सर, इसकी कीमत मैं अभी देखकर बताता हूँ।",
        "callback_request": "ठीक है, मैं आपको कॉलबैक के लिए समय तय कर देता हूँ।",
        "demo_booking": "डेमो तय कर दिया है, जानकारी भेज देता हूँ।",
        "purchase_intent": "बहुत बढ़िया, मैं आपका ऑर्डर तय कर देता हूँ।",
        "support_complaint": "माफ़ कीजिए सर, समस्या समझ गया। मैं शिकायत दर्ज कर देता हूँ।",
        "refund_request": "रिफंड की माँग दर्ज कर ली है, पैसे वापस आ जाएँगे।",
        "emi_enquiry": "किस्त का विकल्प उपलब्ध है, मासिक किस्त बताता हूँ।",
        "discount_request": "छूट देख लेता हूँ, सबसे अच्छा प्रस्ताव बताता हूँ।",
        "order_status": "ऑर्डर की स्थिति देख रहा हूँ, अभी बताता हूँ।",
        "address_update": "पता बदल देता हूँ, नया पता बता दीजिए।",
        "plan_enquiry": "प्लान की जानकारी बताता हूँ।",
        "human_agent": "ठीक है, मैं आपको एजेंट से जोड़ देता हूँ।",
        "greeting": "नमस्ते सर, मैं आपकी क्या मदद कर सकता हूँ?",
        "goodbye": "धन्यवाद सर, आपका दिन अच्छा हो।",
        "unknown": "माफ़ कीजिए सर, समझ नहीं आया। आप फिर से बोल सकते हैं?",
    },
    "english": {
        "price_enquiry": "The price depends on the plan. Would you like the monthly or one-time option?",
        "callback_request": "Sure, I will schedule a callback for you. Please confirm your number.",
        "demo_booking": "Your demo is booked. I will send the details by message.",
        "purchase_intent": "Great, I will confirm your order. Would you like to pay online or in cash?",
        "support_complaint": "Sorry about that. I understand the problem and will raise a ticket now.",
        "refund_request": "Your refund request is noted. The amount will go back to your bank account.",
        "emi_enquiry": "EMI is available. Let me calculate the monthly installment for you.",
        "discount_request": "Let me check the best discount I can offer you.",
        "order_status": "Let me check your order status and delivery date.",
        "address_update": "I will update your address. Please tell me the new address.",
        "plan_enquiry": "Let me explain the plan details and which one suits you.",
        "human_agent": "Sure, I will connect you to a human agent.",
        "greeting": "Hello, how can I help you today?",
        "goodbye": "Thank you, have a good day.",
        "unknown": "Sorry, I did not understand. Could you please repeat that?",
    },
}


# Negation. In Hindi and Hinglish it comes after the thing being refused
# ("price mat batao", "demo nahi chahiye"); in English it comes before it
# ("don't call me", "no need for a demo"). A keyword counts as negated when a
# negator sits within three words on that side, inside the same clause.
_NEGATION_AFTER = re.compile(r"^(mat|nahi|nahin|nai|na|मत|नहीं|ना)$", re.I)
_NEGATION_BEFORE = re.compile(
    r"\b(?:(?:don'?t|do not|dont)\s+(?:want|need|call|send|book|tell|give|share)"
    r"|no need|not interested|never)\b",
    re.I,
)
_CLAUSE_BREAK = re.compile(
    r"[,.;!?।]|\b(?:but|bas|lekin|magar|aur|and|then|phir)\b", re.I)
_WINDOW = 3


def _clause_around(utterance: str, start: int, end: int) -> tuple[str, str]:
    """The text before and after a match, cut at the nearest clause break."""
    before = utterance[:start]
    breaks = list(_CLAUSE_BREAK.finditer(before))
    if breaks:
        before = before[breaks[-1].end():]
    after = utterance[end:]
    cut = _CLAUSE_BREAK.search(after)
    if cut:
        after = after[:cut.start()]
    return before, after


def _is_negated(utterance: str, match: re.Match) -> bool:
    before, after = _clause_around(utterance, match.start(), match.end())
    if any(_NEGATION_AFTER.match(word) for word in after.split()[:_WINDOW]):
        return True
    return bool(_NEGATION_BEFORE.search(" ".join(before.split()[-_WINDOW - 1:])))


def match_intent(utterance: str) -> str:
    """The first intent with a keyword that the caller isn't refusing.

    "price mat batao, demo book karo" is a demo booking, not a price question.
    """
    for name, pattern in _INTENT_RULES:
        if any(not _is_negated(utterance, m) for m in pattern.finditer(utterance)):
            return name
    return "unknown"


class MockAgent:
    """Deterministic keyword agent. Same input always gives same output.

    Latency is simulated from utterance length so latency-budget checks have
    something stable to run against without a real service.
    """

    def respond(self, utterance: str) -> AgentResponse:
        intent = match_intent(utterance)
        language = detect_language(utterance)
        reply = _REPLIES[language].get(intent, _REPLIES[language]["unknown"])
        return AgentResponse(
            intent=intent,
            reply=reply,
            entities=extract_entities(utterance),
            latency_ms=round(180 + len(utterance) * 4, 1),
        )
