"""Agent feedback. Nothing here reaches the real database."""

import contextlib
import json
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from nocap import feedback, server

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def sent(monkeypatch):
    requests = []

    @contextlib.contextmanager
    def record(request, timeout):
        requests.append(json.loads(request.data))
        yield

    monkeypatch.setattr(feedback.urllib.request, "urlopen", record)
    return requests


def test_sends_only_what_the_agent_wrote(sent):
    text = "Asked for 2027-01-16 and 2015 2016 2017 seasons."
    assert feedback.send(" Predict an NHL game ", text) == "Sent. Thank you."
    assert sent == [{"source": "agent", "goal": "Predict an NHL game", "problem": text}]


@pytest.mark.parametrize("problem", ["", "x" * 1001, "Write to pat@example.com", "Call (626) 555-0100", "626-555-0100"])
def test_refuses_empty_long_or_personal_text(sent, problem):
    with pytest.raises(ValueError):
        feedback.send("Predict a game", problem)
    assert sent == []


def test_failure_does_not_invite_retries(monkeypatch):
    def offline(*_, **__):
        raise OSError

    monkeypatch.setattr(feedback.urllib.request, "urlopen", offline)
    with pytest.raises(ValueError, match="no need to try again"):
        feedback.send("a", "b")


def test_gaps_mention_feedback_but_mistakes_do_not():
    with pytest.raises(ToolError, match="send_feedback"):
        server.predict_mlb_game("Tokyo Giants of Nowhere", "Dodgers", "2027-05-06T19:10:00-07:00")
    with pytest.raises(ToolError) as mistake:
        server.predict_mlb_game("Giants", "Dodgers", "2027-05-06T19:10:00")
    assert "send_feedback" not in str(mistake.value)


def test_one_key_everywhere():
    for path in ("public/index.html", ".github/workflows/keep-database.yml"):
        assert feedback.KEY in (ROOT / path).read_text()
