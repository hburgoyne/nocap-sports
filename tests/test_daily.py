"""Runs the code inside infra/daily.yml, which sends the daily email."""

import io
import json
import re
import textwrap
from pathlib import Path

import pytest

INFRA = Path(__file__).resolve().parents[1] / "infra"
CODE = (INFRA / "daily.yml").read_text().split("ZipFile: |\n")[1].split("\n  MayStart:")[0]


class Aws:
    """Every AWS service that the code uses."""

    def __init__(self, states):
        self.states, self.sent = states, None

    def describe_alarms(self, AlarmNames):
        return {"MetricAlarms": [{"AlarmName": name, "StateValue": state} for name, state in self.states.items() if name in AlarmNames]}

    def get_object(self, Bucket, Key):
        assert (Bucket, Key) == ("nocap-backups-1", "latest.json")
        return {"Body": io.BytesIO(json.dumps({"checked_at": "2027-01-03T13:31:00+00:00", "files": 597, "bytes": 138_000_000}).encode())}

    def describe_budget(self, AccountId, BudgetName):
        raise PermissionError("no")

    def publish(self, **message):
        self.sent = message


@pytest.fixture
def daily(monkeypatch):
    monkeypatch.setenv("ACCOUNT", "1")
    monkeypatch.setenv("TOPIC", "daily")
    space = {"__name__": "daily"}
    exec(compile(textwrap.dedent(CODE), "daily", "exec"), space)
    monkeypatch.setitem(space, "record", lambda: ["  NBA: 34 scored"])
    return space


def send(daily, monkeypatch, states):
    aws = Aws(states)
    monkeypatch.setitem(daily, "aws", lambda service: aws)
    daily["handler"]({}, None)
    return aws.sent


def test_it_lists_every_alarm_that_we_have(daily):
    ours = {name for path in INFRA.glob("*.yml") for name in re.findall(r"AlarmName: (\S+)", path.read_text())}
    assert set(daily["ALARMS"]) == ours


def test_a_quiet_day_and_a_part_that_cannot_be_read(daily, monkeypatch):
    sent = send(daily, monkeypatch, dict.fromkeys(daily["ALARMS"], "OK"))
    assert sent["Subject"].endswith("all is well")
    assert "597 files, 138 MB" in sent["Message"] and "NBA: 34 scored" in sent["Message"]
    assert "AWS SPENDING\n  Could not be read: PermissionError" in sent["Message"]


def test_it_names_an_alarm_that_is_going_off_or_missing(daily, monkeypatch):
    states = dict.fromkeys(daily["ALARMS"], "OK") | {"nocap-watch-data": "ALARM"}
    del states["nocap-watch-server"]
    sent = send(daily, monkeypatch, states)
    assert "2 of 9 alarms need a look" in sent["Subject"]
    assert "nocap-watch-server: MISSING" in sent["Message"] and "nocap-watch-data: ALARM" in sent["Message"]
