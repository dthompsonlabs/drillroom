"""The exercise room: a clock that counts running time, and the views the pages need."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable
from typing import Any

from drillroom import players
from drillroom.config import Settings
from drillroom.database import Conflict, NotFound
from drillroom.models import ModelError, Models, Place
from drillroom.rules import arrived, next_event, role, scores, summary, words
from drillroom.scenario import Character, Event, Scenario, data
from drillroom.store import Store

log = logging.getLogger("drillroom")
SPEED = {"full": 1.0, "short": 3.0, "extra": 0.5, "untimed": 0.0}  # exercise seconds for each real second
TICK = 0.5
LONGEST_STEP = 2.0  # a longer gap means the computer was asleep, and that time doesn't count


class Clock:
    def __init__(self, store: Store, now: Callable[[], float] = time.monotonic) -> None:
        self._store, self._now = store, now
        self._running: dict[str, tuple[float, float]] = {}  # exercise: last reading, speed
        self._lock = threading.Lock()
        self._stop = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(TICK):
            try:
                for identity in list(self._running):
                    self.touch(identity)
            except Exception:
                log.exception("The clock missed a step")

    def touch(self, identity: str) -> None:
        """Brings the saved time up to date."""
        with self._lock:
            if identity not in self._running:
                return
            last, speed = self._running[identity]
            now = self._now()
            step = min(max(now - last, 0), LONGEST_STEP) * speed
            if self._store.advance(identity, step):
                self._running[identity] = (now, speed)
            else:
                del self._running[identity]

    def run(self, identity: str, pace: str) -> None:
        with self._lock:
            self._store.set_running(identity, True)
            self._running[identity] = (self._now(), SPEED[pace])

    def pause(self, identity: str) -> None:
        self.touch(identity)
        with self._lock:
            self._store.set_running(identity, False)
            self._running.pop(identity, None)


def _event(event: Event) -> dict[str, Any]:
    return {
        "id": event.id,
        "at": event.at * 60,
        "kind": event.kind,
        "from": event.sender,
        "title": event.title,
        "text": event.text,
    }


class Room:
    def __init__(
        self, settings: Settings, models: Models | None = None, now: Callable[[], float] = time.monotonic
    ) -> None:
        self.settings = settings
        self.store = Store(settings.data_dir)
        self.models = models or Models(settings)
        self.clock = Clock(self.store, now)
        self._one_at_a_time = threading.Lock()  # a local model handles one request well

    # Views

    def scenarios(self) -> list[dict[str, Any]]:
        return [
            {
                "id": item.id, "title": item.title, "company": item.company, "minutes": item.minutes, "summary": item.summary, "practices": item.practices,
                "roles": [one.model_dump() for one in item.roles], "events": len(item.events), "goals": len(item.goals), "briefing": item.briefing,
                "references": [one.model_dump() for one in item.references], "built_in": built_in,
            }
            for item, built_in in self.store.scenarios()
        ]  # fmt: skip

    def exercise(self, identity: str) -> dict[str, Any]:
        """What the team may see. Goals and coming events stay out of it."""
        self.clock.touch(identity)
        found = self.store.load(identity)
        scenario: Scenario = found["scenario"]
        happened = arrived(scenario, found["decisions"], found["elapsed"])
        people = {item.id: item.name for item in scenario.characters}
        return {
            **{key: found[key] for key in ("id", "team", "pace", "place", "model", "elapsed", "state", "example", "scenario_id")},
            "title": scenario.title, "company": scenario.company, "minutes": scenario.minutes, "briefing": scenario.briefing, "over": found["elapsed"] >= scenario.minutes * 60,
            "roles": [item.model_dump() for item in scenario.roles], "targets": scenario.targets,
            "actions": [item.model_dump() for item in scenario.actions],
            "characters": [item.model_dump(include={"id", "name", "role", "asks"}) for item in self._present(scenario, happened)],
            "events": [_event(item) for item in happened],
            "decisions": [self._decision(scenario, item) for item in found["decisions"]],
            "messages": [{key: item[key] for key in ("id", "question", "reply", "origin", "model", "at")} | {"name": people[item["character"]]} for item in found["messages"]],
        }  # fmt: skip

    @staticmethod
    def _present(scenario: Scenario, happened: list[Event]) -> list[Character]:
        """The people the team knows about by now. Showing the others would give coming events away."""
        seen = {item.id for item in happened}
        return [item for item in scenario.characters if item.after is None or item.after in seen]

    @staticmethod
    def _decision(scenario: Scenario, item: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": item["id"],
            "at": item["at"],
            "note": item["note"],
            "who": role(scenario, item["role"]),
            "words": words(scenario, item),
        }

    def notes(self, identity: str) -> dict[str, Any]:
        """For the facilitator: what comes next, and what good looks like."""
        found = self.store.load(identity)
        coming = next_event(found["scenario"], found["decisions"], found["elapsed"])
        rows = scores(found["scenario"], found["decisions"])
        return {
            "next": _event(coming) if coming else None,
            "goals": [{"id": row.goal.id, "title": row.goal.title, "by": row.goal.by, "good": row.goal.good, "done": bool(row.decision) if row.goal.any else row.met} for row in rows],
        }  # fmt: skip

    def _goals(self, found: dict[str, Any]) -> list[dict[str, Any]]:
        scenario, credits = found["scenario"], {item["goal"]: item["note"] for item in found["credits"]}
        rows = []
        for row in scores(scenario, found["decisions"]):
            goal, decision = row.goal, row.decision
            credit = "" if row.met else credits.get(goal.id, "")
            if goal.any:
                evidence = words(scenario, decision) if decision else "Nobody did this"
            elif row.state == "broken" and decision:
                evidence = words(scenario, decision)
            else:
                evidence = (
                    f"{words(scenario, decision)}. First: {words(scenario, row.cleared)}"
                    if decision and row.cleared
                    else "It didn't happen"
                )
            rows.append({
                "id": goal.id, "title": goal.title, "state": "credited" if credit else row.state, "why": goal.why, "good": goal.good, "credit": credit,
                "by": goal.by * 60 if goal.by is not None else None, "at": decision["at"] if decision else None,
                "who": role(scenario, decision["role"]) if decision else "", "evidence": evidence,
            })  # fmt: skip
        return rows

    def review(self, identity: str) -> dict[str, Any]:
        found = self.store.load(identity)
        if found["state"] != "finished":
            raise Conflict("Finish the exercise to see the review")
        scenario: Scenario = found["scenario"]
        goals = self._goals(found)
        timeline = [
            {"at": item["at"], "kind": "event", "title": item["title"], "who": item["from"], "note": ""}
            for item in map(_event, arrived(scenario, found["decisions"], found["elapsed"]))
        ]
        timeline += [
            {
                "at": item["at"],
                "kind": "decision",
                "title": words(scenario, item),
                "who": role(scenario, item["role"]),
                "note": item["note"],
            }
            for item in found["decisions"]
        ]
        load = {item.name: sum(one["role"] == item.id for one in found["decisions"]) for item in scenario.roles}
        return {
            **{key: found[key] for key in ("id", "team", "pace", "elapsed", "example", "finished_at", "scenario_id")},
            "title": scenario.title, "minutes": scenario.minutes, "goals": goals, "count": summary(goals),
            "timeline": sorted(timeline, key=lambda row: (row["at"], row["kind"] == "decision")), "load": load,
            "references": [item.model_dump() for item in scenario.references], "before": self._before(found),
        }  # fmt: skip

    def _before(self, found: dict[str, Any]) -> dict[str, Any] | None:
        """The exercise finished just before this one, for the same scenario."""
        older = [
            item for item in self.store.exercises()
            if item["scenario_id"] == found["scenario_id"] and item["state"] == "finished" and item["id"] != found["id"] and item["created_at"] <= found["created_at"]
        ]  # fmt: skip
        if not older:
            return None
        last = older[0]
        return {
            "id": last["id"],
            "team": last["team"],
            "finished_at": last["finished_at"],
            "count": summary(self._goals(last)),
            "goals": {row["id"]: row["state"] for row in self._goals(last)},
        }

    def exercises(self) -> list[dict[str, Any]]:
        rows = []
        for item in self.store.exercises():
            row = {
                key: item[key]
                for key in (
                    "id",
                    "team",
                    "state",
                    "elapsed",
                    "pace",
                    "example",
                    "created_at",
                    "finished_at",
                    "scenario_id",
                )
            }
            row |= {
                "title": item["scenario"].title,
                "minutes": item["scenario"].minutes,
                "goals": len(item["scenario"].goals),
            }
            rows.append(row | {"count": summary(self._goals(item)) if item["state"] == "finished" else None})
        return rows

    # What the team does

    def begin(self, scenario_id: str, team: str, pace: str, place: Place | None, model: str) -> str:
        return self.store.add(self.store.scenario(scenario_id), team, pace, place, model)

    def set_clock(self, identity: str, run: bool) -> None:
        if not run:
            self.clock.pause(identity)
            return
        self.clock.run(identity, self.store.load(identity)["pace"])

    def skip(self, identity: str) -> None:
        """Moves the clock to the next event, or to the end when nothing is left."""
        self.clock.touch(identity)
        found = self.store.load(identity)
        coming = next_event(found["scenario"], found["decisions"], found["elapsed"])
        self.store.jump(identity, coming.at * 60 if coming else found["scenario"].minutes * 60)

    def decide(self, identity: str, role_id: str, action: str, target: str, note: str) -> str:
        self.clock.touch(identity)
        return self.store.decide(identity, role_id, action, target, note)

    def finish(self, identity: str) -> None:
        self.clock.touch(identity)
        self.store.finish(identity)

    def ask(self, identity: str, character_id: str, question: str) -> None:
        self.clock.touch(identity)
        found = self.store.load(identity)
        scenario: Scenario = found["scenario"]
        events = arrived(scenario, found["decisions"], found["elapsed"])
        character = next((item for item in self._present(scenario, events) if item.id == character_id), None)
        if character is None:
            raise NotFound("That person can't be reached")
        reply, origin = players.prepared(character, question), "prepared"
        if found["place"]:
            try:
                with self._one_at_a_time:
                    reply, origin = players.play(
                        self.models, found["place"], found["model"], scenario, character, events, question
                    )
            except ModelError:
                origin = "replaced"
        self.store.add_message(
            identity, character_id, question, reply, origin, found["model"] if origin == "ai" else ""
        )

    def sort(self, identity: str, text: str) -> list[dict[str, Any]]:
        found = self.store.load(identity)
        if not found["place"]:
            raise Conflict("This exercise has no AI model. Choose the decision from the lists.")
        with self._one_at_a_time:
            return players.sort(self.models, found["place"], found["model"], found["scenario"], text)

    # Life cycle

    def start(self) -> None:
        self.store.recover()
        self.clock.start()
        if self.settings.samples and self.store.once("seeded"):
            self.seed()

    def seed(self) -> None:
        """Two practice runs for the first visit: a finished one to review and a paused one to continue."""
        for item in json.loads(data("examples.json"))["exercises"]:
            scenario = self.store.scenario(item["scenario"])
            identity = self.store.add(scenario, item["team"], "full", None, "", example=True)
            for step in item["steps"]:
                self.store.jump(identity, step["at"])
                if "ask" in step:
                    self.store.add_message(
                        identity, step["ask"], step["question"], step["reply"], step["origin"], step["model"]
                    )
                else:
                    self.store.decide(identity, step["role"], step["action"], step["target"], step["note"])
            self.store.jump(identity, item["until"])
            if item["finished"]:
                self.store.finish(identity)

    def close(self) -> None:
        self.clock.stop()
        self.models.close()
