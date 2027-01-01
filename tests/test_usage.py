"""Usage counts. Nothing here reaches the real database."""

import contextlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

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


@pytest.mark.parametrize("kind, address, live", [
    ("production", "nocap.tools", "True"), ("preview", "nocap.tools", "False"), ("production", "a-copy.vercel.app", "False"), ("", "", "False"),
])
def test_live_means_production_at_our_address(kind, address, live):
    env = {**os.environ, "VERCEL_ENV": kind, "VERCEL_PROJECT_PRODUCTION_URL": address}
    found = subprocess.run([sys.executable, "-c", "from nocap import usage; print(usage.LIVE)"], env=env, capture_output=True, text=True, check=True)
    assert found.stdout.strip() == live


def test_one_call_counts_once(counted):
    server.get_model_card(model="nba-home-rate")
    assert counted == [{"tool": "get_model_card", "outcome": "ok"}]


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
    assert "no answer about the usage count: TimeoutError\n" in capsys.readouterr().err


SLOW = """
import json, sys, time
import uvicorn
from nocap import server, usage

def save(body):
    time.sleep(0.75)
    print("SAVED", json.dumps(body), flush=True)

usage.LIVE, usage.save = True, save
uvicorn.run(server.app, port=int(sys.argv[1]), log_level="warning")
"""


def test_answers_do_not_wait_for_a_slow_database(tmp_path):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]

    def ask(method, **params):
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/mcp", data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
            headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
        began = time.monotonic()
        with urllib.request.urlopen(request, timeout=10) as response:
            answer = json.load(response)
        return time.monotonic() - began, answer

    log = tmp_path / "log.txt"
    with log.open("w") as output, subprocess.Popen([sys.executable, "-c", SLOW, str(port)], stdout=output, stderr=output) as running:
        try:
            for _ in range(200):
                with contextlib.suppress(OSError):
                    ask("tools/list")
                    break
                time.sleep(0.05)
            sports = ["tennis", "golf", "cricket", "soccer", "mma"]  # at once, and each must be counted as itself
            with ThreadPoolExecutor() as pool:
                answers = list(pool.map(lambda sport: ask("tools/call", name="list_models", arguments={"sport": sport}), sports))
            assert max(took for took, _ in answers) < 0.6
            assert all("no model for that yet" in answer["result"]["content"][0]["text"] for _, answer in answers)
            time.sleep(1.5)
        finally:
            running.terminate()
    saved = [json.loads(line.split(" ", 1)[1]) for line in log.read_text().splitlines() if line.startswith("SAVED")]
    assert sorted(body["sport"] for body in saved) == sorted(sports)
