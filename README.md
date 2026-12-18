# hinglish-voice-eval

A small eval harness for Hindi/Hinglish voice agents. You give it YAML test
cases (what the caller said, what the agent should understand), it runs them
against your agent, and it tells you which cases passed and why the others
failed. It works on transcripts, not audio.

## Why I built this

I built a WhatsApp AI sales assistant on Gemini that qualifies leads in
English and Hinglish (price poochna, callback schedule karna, demo book
karna), and AI mock interviews on Gemini Live with Hindi and Indian-English
voices. Agents like these mostly fail in Hinglish in specific, checkable
ways rather than "the model is dumb" ways:

- Caller says "50 hazaar ka loan EMI par milega kya" and the agent misses
  the amount, or reads it as 50.
- Caller mixes scripts mid-sentence — "मुझे EMI पर phone लेना है" — and the
  agent replies in full English, which reads wrong to the lead.
- Caller gives a phone number and a callback date ("kal callback kar do"),
  and one of the two never makes it into the CRM fields.

I wanted a way to check these things after every prompt or model change
without reading transcripts one by one. This is that check. It is deliberately
simple: rule-based scoring, no LLM judge, no API key needed to try it.

## Quickstart

```bash
git clone <this-repo>
cd hinglish-voice-eval
pip install -e .
hinglish-voice-eval run cases/sample.yaml
```

This runs the 15 sample cases against the built-in mock agent (a
deterministic keyword agent, so it works with no API key and gives the same
result every time):

```
CASE                  RESULT  SCORE  INTENT             LANG      LATENCY
--------------------  ------  -----  -----------------  --------  -----------
price-hinglish        PASS    1.00   price_enquiry      hinglish  408/1500 ms
callback-name-phone   PASS    1.00   callback_request   hinglish  504/1500 ms
demo-booking-date     PASS    1.00   demo_booking       hinglish  396/1500 ms
emi-amount            PASS    1.00   emi_enquiry        hinglish  456/1500 ms
refund-amount         PASS    1.00   refund_request     hinglish  372/1500 ms
support-complaint     PASS    1.00   support_complaint  hinglish  392/1500 ms
purchase-budget-lakh  PASS    1.00   purchase_intent    hinglish  408/1500 ms
discount-request      PASS    1.00   discount_request   hinglish  372/1500 ms
order-status-english  PASS    1.00   order_status       english   392/1500 ms
price-devanagari      PASS    1.00   price_enquiry      hindi     284/1500 ms
callback-devanagari   PASS    1.00   callback_request   hindi     440/1500 ms
emi-mixed-script      PASS    1.00   emi_enquiry        hinglish  352/1500 ms
human-agent           PASS    1.00   human_agent        hinglish  408/1000 ms
address-update        PASS    1.00   address_update     hinglish  432/1500 ms
plan-enquiry-name     PASS    1.00   plan_enquiry       hinglish  436/1500 ms

15/15 passed (100%), mean score 1.00
```

The mock passes the sample set because both are mine and the mock is tuned
to these kinds of utterances. That number says nothing about a real agent —
the point of the sample set is to show the format and give you a baseline to
replace with your own cases.

Add `--json report.json` to also write a JSON report. The exit code is `0`
when everything passes and `1` when it doesn't, so it can sit in CI as-is.
`--min-pass-rate 0.9` relaxes that to 90% while your real agent isn't
perfect yet.

## Writing cases

Cases are YAML. Only `id`, `utterance` and `expected_intent` are required:

```yaml
cases:
  - id: callback-name-phone
    utterance: "Mera naam Rohit Sharma hai, mujhe kal callback kar do, mera number 9876543210 hai"
    expected_intent: callback_request
    expected_language: hinglish        # hindi | hinglish | english
    expected_entities:
      name: "Rohit Sharma"
      phone: "9876543210"
      date: "tomorrow"                 # ISO date, or today/tomorrow/day_after_tomorrow
    max_latency_ms: 1500
    tags: [sales, entities]
```

Supported entities: `phone`, `amount` (in rupees, so "2 lakh" is `200000`),
`date`, `name`. Only list the entities that must match; anything else the
agent extracts is ignored. Relative dates stay as tokens (`tomorrow`)
instead of real dates so cases don't break the next day.

## Plugging in a real agent

An agent is anything with a `respond(utterance)` method returning intent,
reply text and extracted entities. Two adapters are included:

```python
from hinglish_voice_eval import FunctionAgent, load_cases, run_cases

def my_agent(utterance: str) -> dict:
    # call your LLM / pipeline here
    return {
        "intent": "callback_request",
        "reply": "Theek hai, main aapko callback schedule kar deta hoon.",
        "entities": {"phone": "9876543210", "date": "tomorrow"},
    }

report = run_cases(load_cases("cases/sample.yaml"), FunctionAgent(my_agent))
print(report.passed, "/", report.total)
```

Or over HTTP, if your agent is already a service. It should accept
`POST {"utterance": "..."}` and return the same JSON shape as above
(`latency_ms` optional — if missing, the round trip is measured):

```bash
hinglish-voice-eval run cases/sample.yaml --agent http --url http://localhost:8000/eval
```

## How scoring works

Each case runs five checks. A case passes only if all five pass; the score
is a weighted summary so you can still see partial progress.

| Check | Weight | What it means |
|---|---|---|
| Intent | 0.35 | Agent's intent equals `expected_intent` |
| Entities | 0.35 | Every expected entity matches (phone compared on last 10 digits, amount as a number, name case-insensitive). Partial credit per entity |
| Reply language | 0.15 | Detected language of the reply equals `expected_language` |
| Code-switch | 0.10 | If the caller mixed languages/scripts, the reply stays in the expected language instead of falling back to English |
| Latency | 0.05 | Response latency within `max_latency_ms` |

Language detection is a word list plus script check: Devanagari only is
`hindi`, Devanagari + Latin or Roman Hindi words is `hinglish`, otherwise
`english`. Code-switched means Devanagari + Latin in one sentence, or Roman
Hindi mixed with English words. Roman Hindi words that are also English
(`to`, `do`, `main`, `per`) only count when a clearly Hindi word is in the
same text, so "Price per month?" stays English.

## Limitations

Being honest about what this is not:

- **Transcripts only, no audio.** It can't tell you if your STT heard
  "pachaas hazaar" correctly or if the TTS pronunciation is off. Feed it the
  transcript your pipeline produced.
- **Rule-based scoring.** Intent and entities must match exactly (after
  normalization). There's no LLM judge and no semantic similarity, so a
  correct-but-differently-worded intent label fails. Keep your intent names
  consistent.
- **Small sample set.** 15 cases I wrote by hand. It's a starting format,
  not a benchmark. Your real cases should come from your own transcripts,
  especially the failures.
- **Language detection is crude.** A short reply with no Hindi words in it
  will read as English even if a human would call it Hinglish. It catches
  the obvious fallback-to-English problem, not subtle register issues.
- **Single turn.** Each case is one utterance and one reply. Multi-turn
  behaviour (does it remember the number from two turns ago?) isn't covered.
- **The mock agent is a toy.** Keyword matching and canned replies, with no
  negation handling ("price mat batao" still reads as a price question). It
  exists so the harness runs end to end with no setup, nothing more.

## Development

```bash
pip install -e ".[dev]"
python -m pytest -q
```

The only runtime dependency is PyYAML. CI (GitHub Actions) runs the tests
and the sample cases on Python 3.10–3.13.

## License

MIT. See [LICENSE](LICENSE).
