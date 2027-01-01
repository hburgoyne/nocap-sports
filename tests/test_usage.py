"""Usage counts. Nothing here reaches the real database."""

import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from nocap import server, usage


@pytest.fixture
def counted(monkeypatch):
    sent = []

    class Reply:
        close = staticmethod(lambda: None)

    def urlopen(request, timeout):
        if isinstance(request, str):  # the ratings
            raise OSError
        sent.append(json.loads(request.data))
        return Reply

    monkeypatch.setattr(usage.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(usage, "LIVE", True)
    return sent


def test_only_the_live_server_counts(counted, monkeypatch):
    monkeypatch.setattr(usage, "LIVE", False)
    server.list_models()
    assert counted == []


def test_counts_demand_for_what_we_lack(counted):
    with pytest.raises(ToolError, match="no model for that yet.*send_feedback"):
        server.list_models(sport="tennis", question="winner")
    with pytest.raises(ToolError, match="chance of winning"):
        server.list_models(sport="nba", question="player_stats")
    assert counted == [
        {"tool": "list_models", "outcome": "not_covered", "sport": "tennis", "question": "winner"},
        {"tool": "list_models", "outcome": "not_covered", "sport": "nba", "question": "player_stats"},
    ]


def test_every_covered_sport_lists_only_its_models():
    everything = server.list_models()
    parts = [server.list_models(sport=sport) for sport in usage.COVERED]
    assert all(parts) and sum(map(len, parts)) == len(everything)


def test_nothing_the_agent_wrote_is_sent(counted):
    with pytest.raises(ToolError):
        server.predict_nba_game(home="Secret Team", away="Hidden Team", home_out=["Private Name"])
    with pytest.raises(ToolError):
        server.get_model_card(model="secret-question")
    assert usage.describe({"sport": "my secret", "question": "another"}, None) == {}
    assert not any(word in json.dumps(counted).lower() for word in ("secret", "hidden", "private"))
    assert counted[0]["own_news"] is True


@pytest.mark.parametrize("listed, game", [(True, "scheduled"), (False, "not_scheduled")])
def test_tells_real_games_from_made_up_ones(listed, game):
    assert usage.describe({"home": "a", "home_out": None}, {"inputs": {"on_schedule": listed}}) == {"game": game}


def test_a_failed_count_does_not_stop_the_answer(monkeypatch, capsys):
    def offline(*_, **__):
        raise TimeoutError("details")

    monkeypatch.setattr(usage, "LIVE", True)
    monkeypatch.setattr(usage.urllib.request, "urlopen", offline)
    assert server.list_models()
    assert "usage not counted: TimeoutError\n" in capsys.readouterr().err
