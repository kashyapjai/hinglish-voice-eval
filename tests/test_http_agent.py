import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from hinglish_voice_eval.agent import HttpAgent
from hinglish_voice_eval.cli import main


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (http.server API)
        length = int(self.headers["Content-Length"])
        body = json.loads(self.rfile.read(length))
        self.server.seen.append((body, self.headers.get("X-Test")))
        if self.path == "/broken":
            self.send_response(500)
            self.end_headers()
            return
        payload = {
            "intent": "callback_request",
            "reply": "Theek hai, main aapko kal callback kar deta hoon.",
            "entities": {"date": "tomorrow"},
        }
        if self.path == "/with-latency":
            payload["latency_ms"] = 42
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    httpd = HTTPServer(("127.0.0.1", 0), _Handler)
    httpd.seen = []
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def _url(server, path):
    return f"http://127.0.0.1:{server.server_address[1]}{path}"


def test_http_agent_posts_utterance_and_parses_reply(server):
    agent = HttpAgent(_url(server, "/eval"), headers={"X-Test": "yes"})
    response = agent.respond("Mujhe kal callback kar do")
    assert server.seen == [({"utterance": "Mujhe kal callback kar do"}, "yes")]
    assert response.intent == "callback_request"
    assert response.entities == {"date": "tomorrow"}
    assert response.latency_ms is not None and response.latency_ms >= 0


def test_http_agent_prefers_reported_latency(server):
    response = HttpAgent(_url(server, "/with-latency")).respond("hello")
    assert response.latency_ms == 42


def test_cli_http_agent_end_to_end(server, tmp_path, capsys):
    cases = tmp_path / "cases.yaml"
    cases.write_text(
        "cases:\n"
        "  - id: callback\n"
        "    utterance: 'Mujhe kal callback kar do'\n"
        "    expected_intent: callback_request\n"
        "    expected_entities: {date: tomorrow}\n",
        encoding="utf-8",
    )
    assert main(["run", str(cases), "--agent", "http", "--url", _url(server, "/eval")]) == 0
    assert "1/1 passed" in capsys.readouterr().out


def test_cli_http_agent_error_exits_2(server, tmp_path, capsys):
    cases = tmp_path / "cases.yaml"
    cases.write_text(
        "- id: x\n  utterance: hello\n  expected_intent: greeting\n", encoding="utf-8"
    )
    assert main(["run", str(cases), "--agent", "http", "--url", _url(server, "/broken")]) == 2
    assert "agent failed" in capsys.readouterr().err


def test_cli_http_agent_needs_url(tmp_path, capsys):
    cases = tmp_path / "cases.yaml"
    cases.write_text(
        "- id: x\n  utterance: hello\n  expected_intent: greeting\n", encoding="utf-8"
    )
    assert main(["run", str(cases), "--agent", "http"]) == 2
    assert "--url is required" in capsys.readouterr().err
