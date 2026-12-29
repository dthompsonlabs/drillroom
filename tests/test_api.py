from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from drillroom import cli
from drillroom.config import Settings
from drillroom.measure import measure
from drillroom.models import Models
from drillroom.scenario import data
from tests.conftest import answer

NEW = {"scenario": "lost-laptop", "team": "Night shift", "pace": "full"}


def test_a_whole_exercise(client: TestClient) -> None:
    base = f"/api/exercises/{client.post('/api/exercises', json=NEW).json()['id']}"
    assert client.post(f"{base}/clock", json={"run": True}).status_code == 204
    assert client.get(base).json()["state"] == "running"
    assert client.post(f"{base}/clock", json={"run": False}).status_code == 204
    sent = {"role": "it", "action": "lock", "target": "laptop", "note": "Sent"}
    first = client.post(f"{base}/decisions", json=sent)
    assert first.status_code == 201
    assert client.delete(f"{base}/decisions/{first.json()['id']}").status_code == 204
    client.post(f"{base}/decisions", json=sent)
    assert (
        client.post(f"{base}/ask", json={"character": "tariq", "question": "Was it switched off?"}).status_code == 204
    )
    assert client.post(f"{base}/sort", json={"text": "Lock it"}).status_code == 409
    assert client.post(f"{base}/next").status_code == 204
    assert client.get(f"{base}/notes").json()["goals"]
    assert client.get(f"{base}/review").status_code == 409
    assert client.post(f"{base}/finish").status_code == 204
    review = client.get(f"{base}/review").json()
    assert review["count"]["met"] >= 1
    missed = next(row["id"] for row in review["goals"] if row["state"] == "missed")
    assert client.put(f"{base}/credit", json={"goal": missed, "note": "Another way"}).status_code == 204
    file = client.get(f"{base}/review.md")
    assert "attachment" in file.headers["content-disposition"]
    assert "Another way" in file.text
    assert client.get("/api/exercises").json()[0]["count"]["credited"] == 1
    assert client.delete(base).status_code == 204
    assert client.get(base).status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"team": ""},
        {"team": "a\nb"},
        {"pace": "warp"},
        {"place": "lmstudio"},
        {"model": "x"},
        {"place": "cloud", "model": "x"},
        {"extra": 1},
    ],
)
def test_a_wrong_start_is_refused(client: TestClient, change: dict[str, object]) -> None:
    assert client.post("/api/exercises", json=NEW | change).status_code == 422


def test_an_unknown_scenario(client: TestClient) -> None:
    assert client.post("/api/exercises", json=NEW | {"scenario": "nothing"}).status_code == 404


def test_own_scenarios(client: TestClient) -> None:
    text = client.get("/api/scenarios/lost-laptop.json").text
    assert client.post("/api/scenarios", json={"content": text}).status_code == 409
    own = json.dumps(json.loads(data("scenarios/lost-laptop.json")) | {"id": "our-own", "title": "Our own"})
    assert client.post("/api/scenarios", json={"content": own}).json() == {"id": "our-own"}
    assert [row["title"] for row in client.get("/api/scenarios").json() if not row["built_in"]] == ["Our own"]
    key = client.post("/api/exercises", json=NEW | {"scenario": "our-own"}).json()["id"]
    assert client.delete("/api/scenarios/our-own").status_code == 204
    assert client.get(f"/api/exercises/{key}").json()["title"] == "Our own"
    assert client.delete("/api/scenarios/lost-laptop").status_code == 404
    assert client.post("/api/scenarios", json={"content": "{}"}).status_code == 409


def test_models(client: TestClient) -> None:
    assert client.get("/api/models").json()[0]["chat"] == ["small-model"]


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"host": "evil.example"}, 403),
        ({"origin": "https://evil.example"}, 403),
        ({"origin": "null"}, 403),
        ({"sec-fetch-site": "cross-site"}, 403),
        ({"content-type": "text/plain"}, 415),
        ({"content-length": "99999999"}, 413),
    ],
)
def test_other_sites_cannot_change_anything(client: TestClient, headers: dict[str, str], status: int) -> None:
    sent = {"content-type": "application/json"} | headers
    assert client.post("/api/exercises", content=json.dumps(NEW), headers=sent).status_code == status
    assert client.get("/api/exercises").json() == []


def test_replies_carry_a_strict_content_policy(client: TestClient) -> None:
    policy = client.get("/api/health").headers["content-security-policy"]
    assert "default-src 'none'" in policy
    assert "unsafe" not in policy


@pytest.mark.parametrize("address", ["https://models.example/v1", "http://10.0.0.5:1234", "file:///etc"])
def test_model_servers_must_be_on_this_computer(address: str) -> None:
    with pytest.raises(ValueError, match="loopback"):
        Settings(_env_file=None, lmstudio_url=address)


def test_redirects_are_not_followed() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        return httpx.Response(302, headers={"location": "http://evil.example/"})

    models = Models(Settings(_env_file=None), httpx.MockTransport(handler))
    assert not any(row["ready"] for row in models.available())
    assert set(seen) == {"127.0.0.1"}


def test_the_command_line(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    started: list[int] = []
    monkeypatch.setenv("DRILLROOM_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cli.uvicorn, "run", lambda *_, port, **__: started.append(port))
    monkeypatch.setattr(cli, "create_app", lambda _: None)
    monkeypatch.setattr(cli, "STATIC", tmp_path)
    monkeypatch.setattr(cli, "_port_in_use", lambda _: False)
    with pytest.raises(SystemExit):
        cli.main(["--no-browser"])
    (tmp_path / "index.html").touch()
    cli.main(["--no-browser", "--port", "4999"])
    assert started == [4999]
    monkeypatch.setattr(cli, "_port_in_use", lambda _: True)
    with pytest.raises(SystemExit):
        cli.main(["--no-browser"])
    monkeypatch.setattr(cli, "measure", lambda *_: {"briefs": 10})
    cli.main(["measure", "--model", "m"])
    assert '"briefs": 10' in capsys.readouterr().out
    monkeypatch.setenv("DRILLROOM_LMSTUDIO_URL", "http://example.com")
    with pytest.raises(SystemExit):
        cli.main(["--no-browser"])
    assert "example.com" not in capsys.readouterr().err


def test_the_measurement_counts_every_case() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        system = json.loads(request.content)["messages"][0]["content"]
        return answer({"says": "I don't know."} if system.startswith("You play") else {"decisions": []})

    found = measure(Models(Settings(_env_file=None), httpx.MockTransport(handler)), "lmstudio", "m")
    assert found["goals_scored_as_marked_by_hand"] == "150 of 150"
    assert found["typed_decisions_sorted_right"] == "2 of 30"
    assert (found["ai_replies"], found["ai_replies_replaced_by_a_prepared_line"]) == (24, 0)
