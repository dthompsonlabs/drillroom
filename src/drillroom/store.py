"""Exercises, decisions and conversations. Time is running time, so closing the app or changing the clock can't affect it."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

from drillroom.database import Conflict, Database, NotFound, new_id, now
from drillroom.rules import arrived
from drillroom.scenario import BUILT_IN, MAX_FILE, Scenario, built_in, dump, parse

log = logging.getLogger("drillroom")
UNDO_SECONDS = 60
MAX_EXERCISES, MAX_SCENARIOS, MAX_DECISIONS, MAX_MESSAGES = 500, 50, 200, 200
SCHEMA = """
CREATE TABLE IF NOT EXISTS scenario (id TEXT PRIMARY KEY, content TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS exercise (
  id TEXT PRIMARY KEY, scenario_id TEXT NOT NULL, scenario TEXT NOT NULL, team TEXT NOT NULL,
  pace TEXT NOT NULL CHECK (pace IN ('full', 'short', 'extra', 'untimed')), place TEXT, model TEXT NOT NULL,
  elapsed REAL NOT NULL DEFAULT 0, state TEXT NOT NULL DEFAULT 'paused' CHECK (state IN ('paused', 'running', 'finished')),
  example INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, finished_at TEXT
);
CREATE TABLE IF NOT EXISTS decision (
  id TEXT PRIMARY KEY, exercise_id TEXT NOT NULL REFERENCES exercise ON DELETE CASCADE, role TEXT NOT NULL, action TEXT NOT NULL,
  target TEXT NOT NULL, note TEXT NOT NULL, at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS message (
  id TEXT PRIMARY KEY, exercise_id TEXT NOT NULL REFERENCES exercise ON DELETE CASCADE, character TEXT NOT NULL, question TEXT NOT NULL,
  reply TEXT NOT NULL, origin TEXT NOT NULL CHECK (origin IN ('ai', 'prepared', 'replaced')), model TEXT NOT NULL, at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS credit (
  exercise_id TEXT NOT NULL REFERENCES exercise ON DELETE CASCADE, goal TEXT NOT NULL, note TEXT NOT NULL, PRIMARY KEY (exercise_id, goal)
);
CREATE TABLE IF NOT EXISTS mark (name TEXT PRIMARY KEY);
"""


def _exercise(db: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = db.execute("SELECT * FROM exercise WHERE id = ?", (identity,)).fetchone()
    if row is None:
        raise NotFound("That exercise does not exist")
    return dict(row)


def _open(db: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = _exercise(db, identity)
    if row["state"] == "finished":
        raise Conflict("This exercise is finished")
    return row


ROWS = {
    "decision": "SELECT * FROM decision WHERE exercise_id = ? ORDER BY at, rowid",
    "message": "SELECT * FROM message WHERE exercise_id = ? ORDER BY at, rowid",
    "credit": "SELECT * FROM credit WHERE exercise_id = ? ORDER BY goal",
}


def _rows(db: sqlite3.Connection, table: str, identity: str) -> list[dict[str, Any]]:
    return [dict(row) for row in db.execute(ROWS[table], (identity,))]


def _readable(content: str) -> Scenario | None:
    """One file that a later version can't read must not take the others down with it."""
    try:
        return parse(content)
    except Conflict:
        log.warning("A saved scenario can't be read and is left out of the list")
        return None


class Store:
    def __init__(self, folder: Path) -> None:
        self.db = Database(folder, SCHEMA)

    def once(self, name: str) -> bool:
        with self.db.connect(write=True) as db:
            return bool(db.execute("INSERT INTO mark (name) VALUES (?) ON CONFLICT DO NOTHING", (name,)).rowcount)

    def recover(self) -> None:
        """Whatever was running when the app closed comes back paused, at the same moment."""
        with self.db.connect(write=True) as db:
            db.execute("UPDATE exercise SET state = 'paused' WHERE state = 'running'")

    # Scenarios

    def scenarios(self) -> list[tuple[Scenario, bool]]:
        with self.db.connect() as db:
            rows = [row["content"] for row in db.execute("SELECT content FROM scenario ORDER BY at, rowid")]
        own = [item for item in map(_readable, rows) if item]
        return [(built_in(key), True) for key in BUILT_IN] + [(item, False) for item in own]

    def scenario(self, key: str) -> Scenario:
        found = next((item for item, _ in self.scenarios() if item.id == key), None)
        if found is None:
            raise NotFound("That scenario does not exist")
        return found

    def add_scenario(self, text: str) -> str:
        item = parse(text)
        if len(dump(item)) > MAX_FILE:
            raise Conflict("This scenario file is too large. The limit is 200 KB.")
        if item.id in BUILT_IN:
            raise Conflict(f'The id "{item.id}" belongs to a built-in scenario. Change it in your file.')
        with self.db.connect(write=True) as db:
            if db.execute("SELECT count(*) FROM scenario WHERE id != ?", (item.id,)).fetchone()[0] >= MAX_SCENARIOS:
                raise Conflict(f"There can be {MAX_SCENARIOS} scenarios of your own")
            db.execute(
                "INSERT INTO scenario (id, content, at) VALUES (?, ?, ?) ON CONFLICT (id) DO UPDATE SET content = excluded.content",
                (item.id, dump(item), now()),
            )
        return item.id

    def remove_scenario(self, key: str) -> None:
        with self.db.connect(write=True) as db:
            if not db.execute("DELETE FROM scenario WHERE id = ?", (key,)).rowcount:
                raise NotFound("Only a scenario you added can be deleted")

    # Exercises

    def add(
        self, scenario: Scenario, team: str, pace: str, place: str | None, model: str, example: bool = False
    ) -> str:
        identity = new_id()
        with self.db.connect(write=True) as db:
            if db.execute("SELECT count(*) FROM exercise").fetchone()[0] >= MAX_EXERCISES:
                raise Conflict(f"There can be {MAX_EXERCISES} exercises. Delete one first.")
            db.execute(
                "INSERT INTO exercise (id, scenario_id, scenario, team, pace, place, model, example, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (identity, scenario.id, dump(scenario), team, pace, place, model, int(example), now()),
            )
        return identity

    def exercises(self) -> list[dict[str, Any]]:
        with self.db.connect() as db:
            rows = [dict(row) for row in db.execute("SELECT * FROM exercise ORDER BY created_at DESC, rowid DESC")]
            return [
                row
                | {
                    "scenario": parse(row["scenario"]),
                    "decisions": _rows(db, "decision", row["id"]),
                    "credits": _rows(db, "credit", row["id"]),
                }
                for row in rows
            ]

    def load(self, identity: str) -> dict[str, Any]:
        with self.db.connect() as db:
            row = _exercise(db, identity)
            return row | {
                "scenario": parse(row["scenario"]), "decisions": _rows(db, "decision", identity),
                "messages": _rows(db, "message", identity), "credits": _rows(db, "credit", identity),
            }  # fmt: skip

    def remove(self, identity: str) -> None:
        with self.db.connect(write=True) as db:
            _exercise(db, identity)
            db.execute("DELETE FROM exercise WHERE id = ?", (identity,))
        with self.db.connect() as db:
            db.execute("COMMIT")
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    # The clock

    def advance(self, identity: str, seconds: float) -> bool:
        """Adds running time. Returns whether the clock is still running, which stops at the end of the scenario."""
        with self.db.connect(write=True) as db:
            row = db.execute("SELECT elapsed, state, scenario FROM exercise WHERE id = ?", (identity,)).fetchone()
            if row is None or row["state"] != "running":
                return False
            end = parse(row["scenario"]).minutes * 60.0
            elapsed = min(row["elapsed"] + seconds, end)
            state = "running" if elapsed < end else "paused"
            db.execute("UPDATE exercise SET elapsed = ?, state = ? WHERE id = ?", (elapsed, state, identity))
            return state == "running"

    def set_running(self, identity: str, run: bool) -> None:
        with self.db.connect(write=True) as db:
            row = _open(db, identity)
            if run and row["elapsed"] >= parse(row["scenario"]).minutes * 60:
                raise Conflict("The time is over. Finish the exercise to see the review.")
            db.execute("UPDATE exercise SET state = ? WHERE id = ?", ("running" if run else "paused", identity))

    def jump(self, identity: str, elapsed: float) -> None:
        with self.db.connect(write=True) as db:
            _open(db, identity)
            db.execute("UPDATE exercise SET elapsed = max(elapsed, ?) WHERE id = ?", (elapsed, identity))

    def finish(self, identity: str) -> None:
        with self.db.connect(write=True) as db:
            _open(db, identity)
            db.execute("UPDATE exercise SET state = 'finished', finished_at = ? WHERE id = ?", (now(), identity))

    # Decisions

    def decide(self, identity: str, role: str, action: str, target: str, note: str) -> str:
        with self.db.connect(write=True) as db:
            row = _open(db, identity)
            scenario = parse(row["scenario"])
            allowed = next((item.targets for item in scenario.actions if item.id == action), [])
            if role not in {item.id for item in scenario.roles} or target not in allowed:
                raise Conflict("Choose a role, an action and what it applies to")
            if (
                db.execute("SELECT count(*) FROM decision WHERE exercise_id = ?", (identity,)).fetchone()[0]
                >= MAX_DECISIONS
            ):
                raise Conflict(f"An exercise can have {MAX_DECISIONS} decisions")
            key = new_id()
            db.execute(
                "INSERT INTO decision VALUES (?, ?, ?, ?, ?, ?, ?)",
                (key, identity, role, action, target, note, row["elapsed"]),
            )
        return key

    def undo(self, identity: str, decision_id: str) -> None:
        """A slip can be taken back for a minute, or until something has happened because of it."""
        with self.db.connect(write=True) as db:
            row = _open(db, identity)
            scenario, decisions = parse(row["scenario"]), _rows(db, "decision", identity)
            gone = next((item for item in decisions if item["id"] == decision_id), None)
            if gone is None:
                raise NotFound("That decision does not exist")
            if row["elapsed"] - gone["at"] > UNDO_SECONDS:
                raise Conflict("This can't be undone, because a minute has passed. A new decision can put it right.")
            left = [item for item in decisions if item["id"] != decision_id]
            if arrived(scenario, decisions, row["elapsed"]) != arrived(scenario, left, row["elapsed"]):
                raise Conflict("This can't be undone, because something has already happened since that depends on it.")
            db.execute("DELETE FROM decision WHERE id = ?", (decision_id,))

    def add_message(self, identity: str, character: str, question: str, reply: str, origin: str, model: str) -> None:
        with self.db.connect(write=True) as db:
            row = _open(db, identity)
            if (
                db.execute("SELECT count(*) FROM message WHERE exercise_id = ?", (identity,)).fetchone()[0]
                >= MAX_MESSAGES
            ):
                raise Conflict(f"An exercise can have {MAX_MESSAGES} questions")
            db.execute(
                "INSERT INTO message VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (new_id(), identity, character, question, reply, origin, model, row["elapsed"]),
            )

    def credit(self, identity: str, goal: str, note: str) -> None:
        """The facilitator can credit a good decision that the rules missed, with a reason. An empty note takes it back."""
        with self.db.connect(write=True) as db:
            row = _exercise(db, identity)
            if row["state"] != "finished":
                raise Conflict("Finish the exercise first")
            if goal not in {item.id for item in parse(row["scenario"]).goals}:
                raise NotFound("That goal does not exist")
            db.execute("DELETE FROM credit WHERE exercise_id = ? AND goal = ?", (identity, goal))
            if note:
                db.execute("INSERT INTO credit VALUES (?, ?, ?)", (identity, goal, note))
