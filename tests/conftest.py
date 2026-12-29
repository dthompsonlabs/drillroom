from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from drillroom.app import create_app
from drillroom.config import Settings
from drillroom.models import Models
from drillroom.room import Room

Handler = Callable[[httpx.Request], httpx.Response]


def answer(content: Any) -> httpx.Response:
    text = content if isinstance(content, str) else json.dumps(content)
    return httpx.Response(200, json={"choices": [{"message": {"content": text}, "finish_reason": "stop"}]})


def says(text: str) -> Handler:
    return lambda request: (
        httpx.Response(200, json={"data": [{"id": "small-model"}]})
        if request.method == "GET"
        else answer({"says": text})
    )


class Watch:
    """A clock the tests move by hand."""

    def __init__(self) -> None:
        self.time = 0.0

    def __call__(self) -> float:
        return self.time

    def go(self, room: Room, identity: str, seconds: int) -> None:
        for _ in range(seconds):
            self.time += 1
            room.clock.touch(identity)


@pytest.fixture
def watch() -> Watch:
    return Watch()


@pytest.fixture
def make_room(tmp_path: Path, watch: Watch) -> Iterator[Callable[..., Room]]:
    made: list[Room] = []

    def build(handler: Handler | None = None, samples: bool = False) -> Room:
        settings = Settings(_env_file=None, data_dir=tmp_path / "data", samples=samples)
        room = Room(settings, Models(settings, httpx.MockTransport(handler or says("I don't know."))), watch)
        made.append(room)
        return room

    yield build
    for room in made:
        room.close()


@pytest.fixture
def room(make_room: Callable[..., Room]) -> Room:
    return make_room()


@pytest.fixture
def client(room: Room) -> Iterator[TestClient]:
    with TestClient(create_app(room.settings, room), base_url="http://127.0.0.1:4101") as value:
        yield value
