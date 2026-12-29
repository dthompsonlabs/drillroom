"""The web API behind the pages."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, FastAPI, Path, Response
from pydantic import Field, model_validator

from drillroom.config import Settings
from drillroom.room import Room
from drillroom.rules import report
from drillroom.scenario import MAX_FILE, Visible, dump
from drillroom.server import build

PathId = Annotated[str, Path(pattern=r"^[a-f0-9]{32}$")]
PathKey = Annotated[str, Path(pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")]
Key = Annotated[str, Field(min_length=1, max_length=40)]
Line = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[^\n]+$")]


class Begin(Visible):
    scenario: Key
    team: Line
    pace: Literal["full", "short", "extra", "untimed"]
    place: Literal["lmstudio", "ollama"] | None = None
    model: str = Field(default="", max_length=200)

    @model_validator(mode="after")
    def _place_and_model(self) -> Begin:
        if bool(self.place) != bool(self.model):
            raise ValueError("Choose a model, or prepared lines")
        return self


class Run(Visible):
    run: bool


class Decide(Visible):
    role: Key
    action: Key
    target: Key
    note: str = Field(default="", max_length=500)


class Ask(Visible):
    character: Key
    question: str = Field(min_length=1, max_length=500)


class Words(Visible):
    text: str = Field(min_length=1, max_length=1000)


class Credit(Visible):
    goal: Key
    note: str = Field(max_length=500)


class File(Visible):
    content: str = Field(min_length=1, max_length=MAX_FILE)


def _file(content: str, kind: str, name: str) -> Response:
    return Response(
        content, media_type=f"{kind}; charset=utf-8", headers={"content-disposition": f'attachment; filename="{name}"'}
    )


def _room_routes(api: APIRouter, room: Room) -> None:
    @api.post("/exercises/{identity}/clock", status_code=204)
    def clock(identity: PathId, body: Run) -> None:
        room.set_clock(identity, body.run)

    @api.post("/exercises/{identity}/next", status_code=204)
    def skip(identity: PathId) -> None:
        room.skip(identity)

    @api.post("/exercises/{identity}/decisions", status_code=201)
    def decide(identity: PathId, body: Decide) -> dict[str, str]:
        return {"id": room.decide(identity, body.role, body.action, body.target, body.note)}

    @api.delete("/exercises/{identity}/decisions/{decision}", status_code=204)
    def undo(identity: PathId, decision: PathId) -> None:
        room.clock.touch(identity)
        room.store.undo(identity, decision)

    @api.post("/exercises/{identity}/ask", status_code=204)
    def ask(identity: PathId, body: Ask) -> None:
        room.ask(identity, body.character, body.question)

    @api.post("/exercises/{identity}/sort")
    def sort(identity: PathId, body: Words) -> list[dict[str, Any]]:
        return room.sort(identity, body.text)

    @api.get("/exercises/{identity}/notes")
    def notes(identity: PathId) -> dict[str, Any]:
        return room.notes(identity)

    @api.post("/exercises/{identity}/finish", status_code=204)
    def finish(identity: PathId) -> None:
        room.finish(identity)

    @api.get("/exercises/{identity}/review")
    def review(identity: PathId) -> dict[str, Any]:
        return room.review(identity)

    @api.get("/exercises/{identity}/review.md")
    def review_file(identity: PathId) -> Response:
        return _file(report(room.review(identity)), "text/markdown", "review.md")

    @api.put("/exercises/{identity}/credit", status_code=204)
    def credit(identity: PathId, body: Credit) -> None:
        room.store.credit(identity, body.goal, body.note)


def create_app(settings: Settings, room: Room | None = None) -> FastAPI:
    room = room or Room(settings)
    api = APIRouter()

    @api.get("/scenarios")
    def scenarios() -> list[dict[str, Any]]:
        return room.scenarios()

    @api.post("/scenarios", status_code=201)
    def add_scenario(body: File) -> dict[str, str]:
        return {"id": room.store.add_scenario(body.content)}

    @api.get("/scenarios/{key}.json")
    def scenario_file(key: PathKey) -> Response:
        return _file(dump(room.store.scenario(key)), "application/json", f"{key}.json")

    @api.delete("/scenarios/{key}", status_code=204)
    def remove_scenario(key: PathKey) -> None:
        room.store.remove_scenario(key)

    @api.get("/models")
    def models() -> list[dict[str, Any]]:
        return room.models.available()

    @api.get("/exercises")
    def exercises() -> list[dict[str, Any]]:
        return room.exercises()

    @api.post("/exercises", status_code=201)
    def begin(body: Begin) -> dict[str, str]:
        return {"id": room.begin(body.scenario, body.team, body.pace, body.place, body.model)}

    @api.get("/exercises/{identity}")
    def exercise(identity: PathId) -> dict[str, Any]:
        return room.exercise(identity)

    @api.delete("/exercises/{identity}", status_code=204)
    def remove(identity: PathId) -> None:
        room.store.remove(identity)

    _room_routes(api, room)
    return build(settings, api, room.start, room.close)
