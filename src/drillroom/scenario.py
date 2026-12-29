"""A scenario file: the company, the people, what happens and what good looks like. Every file is checked before use."""

from __future__ import annotations

import json
import re
from functools import cache, lru_cache
from importlib import resources
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from drillroom.database import Conflict

HIDDEN = r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb]"
MAX_FILE = 200_000


def clean(text: str) -> str:
    """Removes characters that can't be seen, including ones that reverse the order of the text around them."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8", "replace").decode()
    return re.sub(HIDDEN, "", text)


def _tidy(value: Any) -> Any:
    if isinstance(value, str):
        return clean(value).strip()
    if isinstance(value, list):
        return [_tidy(item) for item in value]
    if isinstance(value, dict):
        return {key: _tidy(item) for key, item in value.items()}
    return value


class Visible(BaseModel):
    """The base for scenario files, typed fields and AI answers, so the screen shows what is saved."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, populate_by_name=True)

    @field_validator("*", mode="before")
    @classmethod
    def _visible(cls, value: Any) -> Any:
        return _tidy(value)


Key = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")]
Rule = Annotated[str, Field(pattern=r"^[a-z0-9-]{1,40}:[a-z0-9-]{1,40}$")]  # "action:target"
Rules = Annotated[list[Rule], Field(max_length=20)]
Name = Annotated[str, Field(min_length=1, max_length=120)]
Text = Annotated[str, Field(min_length=1, max_length=800)]
Minute = Annotated[int, Field(ge=0, le=240)]


class Role(Visible):
    id: Key
    name: Name
    about: Text


class Action(Visible):
    id: Key
    label: Name
    targets: list[Key] = Field(min_length=1, max_length=30)


class Event(Visible):
    id: Key
    at: Minute
    kind: Literal["call", "report", "email", "screen"]
    sender: Name = Field(alias="from")
    title: Name
    text: Text
    when: Rules = Field(default=[], alias="if")
    unless: Rules = []  # with both lists, whichever was decided first counts
    within: Minute | None = None  # only decisions before this minute count, instead of before the event


class Goal(Visible):
    """Either something to do before a minute, or something never to do (or not until something else is done)."""

    id: Key
    title: Name
    by: Minute | None = None
    any: Rules = []
    spoiled: Rules = []  # doing one of these first makes the goal impossible
    never: Rules = []
    until: Rules = []
    why: Text
    good: Text

    @model_validator(mode="after")
    def _one_kind(self) -> Goal:
        if bool(self.any) == bool(self.never) or bool(self.any) != (self.by is not None):
            raise ValueError("a goal has either 'any' with 'by', or 'never'")
        if (self.spoiled and self.never) or (self.until and self.any):
            raise ValueError("'spoiled' goes with 'any', and 'until' goes with 'never'")
        return self


class Line(Visible):
    about: list[Name] = Field(min_length=1, max_length=20)
    text: Text


class Character(Visible):
    id: Key
    name: Name
    role: Name
    about: Text
    after: Key | None = None  # the event after which the team can talk to this person
    outside: bool = False  # someone outside the company only knows their own facts
    facts: list[Text] = Field(min_length=1, max_length=20)
    asks: list[Name] = Field(default=[], max_length=6)
    lines: list[Line] = Field(max_length=20)
    other: Text


class Reference(Visible):
    title: Name
    url: str = Field(max_length=300, pattern=r"^https://[^\s\"'<>()\[\]\\]+$")


class Scenario(Visible):
    id: Key
    title: Name
    company: Name
    minutes: int = Field(ge=5, le=240)
    summary: Text
    practices: list[Name] = Field(max_length=8)
    briefing: Annotated[str, Field(min_length=1, max_length=2000)]
    roles: list[Role] = Field(min_length=1, max_length=10)
    targets: dict[Key, Name] = Field(min_length=1, max_length=60)
    actions: list[Action] = Field(min_length=1, max_length=30)
    events: list[Event] = Field(min_length=1, max_length=60)
    goals: list[Goal] = Field(min_length=1, max_length=30)
    characters: list[Character] = Field(default=[], max_length=6)
    references: list[Reference] = Field(default=[], max_length=12)

    @model_validator(mode="after")
    def _everything_exists(self) -> Scenario:
        for label, items in (
            ("role", self.roles), ("action", self.actions), ("event", self.events), ("goal", self.goals), ("character", self.characters),
        ):  # fmt: skip
            ids = [item.id for item in items]
            if len(ids) != len(set(ids)):
                raise ValueError(f"two entries under {label}s have the same id")
        possible = {f"{action.id}:{target}" for action in self.actions for target in action.targets}
        if missing := {target for action in self.actions for target in action.targets} - set(self.targets):
            raise ValueError(f"an action names a target that isn't listed: {min(missing)}")
        used = [rule for event in self.events for rule in [*event.when, *event.unless]]
        used += [rule for goal in self.goals for rule in [*goal.any, *goal.never, *goal.until, *goal.spoiled]]
        if wrong := set(used) - possible:
            raise ValueError(f"nobody can choose this decision: {min(wrong)}")
        if wrong := {item.after for item in self.characters if item.after} - {event.id for event in self.events}:
            raise ValueError(f"a character waits for an event that isn't there: {min(wrong)}")
        if late := [event.id for event in self.events if event.within is not None and event.within > event.at]:
            raise ValueError(f"'within' is later than the event itself: {late[0]}")
        if late := [event.id for event in self.events if event.at >= self.minutes]:
            raise ValueError(f"this event comes after the end: {late[0]}")
        if late := [goal.id for goal in self.goals if goal.by is not None and goal.by > self.minutes]:
            raise ValueError(f"this goal ends after the exercise does: {late[0]}")
        return self


@lru_cache(64)
def parse(text: str) -> Scenario:
    if len(text) > MAX_FILE:
        raise Conflict("This scenario file is too large. The limit is 200 KB.")
    try:
        return Scenario.model_validate_json(text)
    except ValidationError as error:
        first = error.errors(include_input=False, include_url=False)[0]
        where = " > ".join(str(part) for part in first["loc"][:6])
        reason = first["msg"].removeprefix("Value error, ")
        raise Conflict(f"This scenario can't be used. {where + ': ' if where else ''}{reason}") from None
    except RecursionError:
        raise Conflict("This scenario can't be used. It is nested too deeply.") from None


@cache
def data(name: str) -> str:
    return resources.files("drillroom").joinpath("data", *name.split("/")).read_text(encoding="utf-8")


BUILT_IN = ("dental-ransomware", "changed-bank-details", "lost-laptop")


@cache
def built_in(key: str) -> Scenario:
    return parse(data(f"scenarios/{key}.json"))


def dump(scenario: Scenario) -> str:
    return json.dumps(scenario.model_dump(by_alias=True, exclude_defaults=True), indent=2, ensure_ascii=False) + "\n"
