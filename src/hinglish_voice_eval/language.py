"""Very small language / script detection for Hindi, Hinglish and English.

This is word-list based on purpose. It is good enough to check whether an
agent replied in roughly the language the caller used, and to flag
code-switched utterances. It is not a general language identifier.
"""

from __future__ import annotations

import re

# Common Roman-script Hindi words as they show up in sales/support conversations.
ROMAN_HINDI = {
    "aap", "aapka", "aapki", "aapko", "aaj", "abhi", "accha", "acha",
    "aur", "batao", "bataiye", "bhai", "bol", "bhi", "bhej", "bhejo",
    "chahiye", "chahte", "dena", "de", "do", "dijiye", "din", "dusra",
    "ek", "gaya", "gayi", "hai", "hain", "hamara", "hazaar", "hazar",
    "ho", "hoga", "hua", "hui", "iska", "isme", "kahan", "kal", "kam",
    "kar", "kardo", "karna", "karne", "kaun", "kaisa", "kaise", "kharidna",
    "kitna", "kitne", "kitni", "ko", "koi", "kuch", "kya", "kyun",
    "lagta", "lena", "liye", "main", "mein", "mera", "meri", "mere",
    "mujhe", "nahi", "nahin", "naam", "parso", "paisa", "paise", "par",
    "per", "phir", "raha", "rahi", "rahe", "rupaye", "rupay", "samajh",
    "sasta", "shukriya", "sirf", "suna", "tha", "theek", "thik", "toh",
    "to", "wala", "wali", "wapas", "woh", "yeh", "ye", "zaroor", "zyada",
}

# Roman Hindi words that are also everyday English words ("to", "do", "main",
# "per", ...). On their own they say nothing, so they only count once an
# unambiguous Hindi word is present. Without this, "Please send it to me"
# and "Price per month?" were detected as Hinglish.
AMBIGUOUS_WITH_ENGLISH = {"de", "din", "do", "main", "mere", "par", "per", "to"}

# English words that commonly appear mixed into Hinglish conversations.
ENGLISH_WORDS = {
    "a", "about", "agent", "amount", "and", "any", "available", "back",
    "bank", "book", "booking", "buy", "call", "callback", "can", "card",
    "cash", "charge", "check", "complaint", "confirm", "cost", "credit",
    "date", "day", "days", "debit", "delivery", "demo", "details",
    "discount", "emi", "english", "free", "good", "hello", "help",
    "hi", "human", "i", "installment", "interest", "is", "issue",
    "loan", "month", "monthly", "morning", "my", "name", "number",
    "offer", "online", "order", "payment", "phone", "plan", "please",
    "price", "problem", "product", "refund", "schedule", "service",
    "status", "support", "talk", "thank", "thanks", "the", "this",
    "time", "tomorrow", "today", "total", "transfer", "want", "what",
    "when", "will", "with", "you", "your",
}

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN_WORD = re.compile(r"[A-Za-z]+")


def _words(text: str) -> list[str]:
    return [w.lower() for w in _LATIN_WORD.findall(text)]


def has_devanagari(text: str) -> bool:
    return bool(_DEVANAGARI.search(text))


def has_latin(text: str) -> bool:
    return bool(_LATIN_WORD.search(text))


def roman_hindi_count(text: str) -> int:
    """Count Roman Hindi words; English look-alikes count only alongside real Hindi."""
    hindi = [w for w in _words(text) if w in ROMAN_HINDI]
    if not any(w not in AMBIGUOUS_WITH_ENGLISH for w in hindi):
        return 0
    return len(hindi)


def english_count(text: str) -> int:
    return sum(1 for w in _words(text) if w in ENGLISH_WORDS)


def detect_language(text: str) -> str:
    """Return 'hindi', 'hinglish' or 'english' for a transcript/reply.

    Rules:
    - Devanagari only (no Latin words)        -> hindi
    - Devanagari mixed with Latin words       -> hinglish (mixed script)
    - Roman Hindi words present               -> hinglish
    - Otherwise                               -> english
    """
    if not text or not text.strip():
        return "english"
    dev = has_devanagari(text)
    latin = has_latin(text)
    if dev and not latin:
        return "hindi"
    if dev and latin:
        return "hinglish"
    if roman_hindi_count(text) > 0:
        return "hinglish"
    return "english"


def is_code_switched(text: str) -> bool:
    """True when the utterance mixes languages or scripts.

    Covers the two common patterns: Devanagari + Latin in the
    same sentence, and Roman Hindi mixed with English words.
    """
    if has_devanagari(text) and has_latin(text):
        return True
    return roman_hindi_count(text) > 0 and english_count(text) > 0
