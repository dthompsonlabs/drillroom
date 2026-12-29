from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from drillroom import players, store
from drillroom.database import Conflict, NotFound
from drillroom.room import Room
from drillroom.scenario import built_in, data
from tests.conftest import Watch, answer, says


def begin(room: Room, pace: str = "full", ai: bool = False, scenario: str = "dental-ransomware") -> str:
    return room.begin(scenario, "Test team", pace, "lmstudio" if ai else None, "small-model" if ai else "")


@pytest.mark.parametrize(("pace", "elapsed"), [("full", 60), ("short", 180), ("extra", 30), ("untimed", 0)])
def test_pace(room: Room, watch: Watch, pace: str, elapsed: int) -> None:
    key = begin(room, pace)
    room.set_clock(key, True)
    watch.go(room, key, 60)
    assert room.exercise(key)["elapsed"] == pytest.approx(elapsed)


def test_pausing_and_sleep_do_not_count(room: Room, watch: Watch) -> None:
    key = begin(room)
    room.set_clock(key, True)
    watch.go(room, key, 10)
    room.set_clock(key, False)
    watch.go(room, key, 100)
    assert room.exercise(key)["elapsed"] == pytest.approx(10)
    room.set_clock(key, True)
    watch.time += 3600
    assert room.exercise(key)["elapsed"] == pytest.approx(12)


def test_the_clock_stops_at_the_end(room: Room, watch: Watch) -> None:
    key = begin(room, "short")
    room.set_clock(key, True)
    watch.go(room, key, 45 * 20 + 5)
    found = room.exercise(key)
    assert (found["elapsed"], found["state"], found["over"]) == (2700, "paused", True)
    with pytest.raises(Conflict, match="time is over"):
        room.set_clock(key, True)
    room.finish(key)
    assert room.review(key)["count"]["missed"] == 8


def test_a_running_exercise_comes_back_paused(make_room: Callable[..., Room], watch: Watch) -> None:
    first = make_room()
    key = begin(first)
    first.set_clock(key, True)
    watch.go(first, key, 30)
    again = make_room()
    again.start()
    found = again.exercise(key)
    assert (found["state"], found["elapsed"]) == ("paused", pytest.approx(30))


def test_the_team_never_sees_goals_or_coming_events(room: Room) -> None:
    found = room.exercise(begin(room))
    assert "goals" not in found
    assert len(found["events"]) == 1
    assert set(found["characters"][0]) == {"id", "name", "role", "asks"}


def test_next_event_works_through_the_whole_scenario(room: Room) -> None:
    key = begin(room, "untimed")
    for _ in range(20):
        room.skip(key)
    assert room.exercise(key)["over"]


def test_only_choices_from_the_scenario_are_logged(room: Room) -> None:
    key = begin(room)
    for role, action, target in (("nobody", "isolate", "server"), ("it", "fly", "server"), ("it", "isolate", "police")):
        with pytest.raises(Conflict, match="Choose"):
            room.decide(key, role, action, target, "")


def test_undo_until_something_followed(room: Room) -> None:
    key = begin(room)
    slip = room.decide(key, "it", "isolate", "server", "")
    room.store.undo(key, slip)
    assert room.exercise(key)["decisions"] == []
    scenario = built_in("dental-ransomware")
    event = next(item for item in scenario.events if item.unless)
    action, target = event.unless[0].split(":")
    kept = room.decide(key, scenario.roles[0].id, action, target, "")
    room.store.jump(key, event.at * 60)
    with pytest.raises(Conflict, match="can't be undone"):
        room.store.undo(key, kept)
    with pytest.raises(NotFound):
        room.store.undo(key, slip)


def test_a_finished_exercise_is_closed(room: Room) -> None:
    key = begin(room)
    with pytest.raises(Conflict, match="Finish"):
        room.review(key)
    with pytest.raises(Conflict, match="Finish"):
        room.store.credit(key, "contain", "x")
    room.finish(key)
    for act in (
        lambda: room.decide(key, "it", "isolate", "server", ""),
        lambda: room.finish(key),
        lambda: room.ask(key, "ellis", "Hi"),
        lambda: room.skip(key),
        lambda: room.set_clock(key, True),
    ):
        with pytest.raises(Conflict, match="finished"):
            act()


def test_credit_and_comparison(room: Room) -> None:
    first, second = begin(room), begin(room)
    room.finish(first)
    room.decide(second, "it", "isolate", "server", "Pulled the cable")
    room.finish(second)
    missed = next(row["id"] for row in room.review(second)["goals"] if row["state"] == "missed")
    room.store.credit(second, missed, "Did it on paper")
    found = room.review(second)
    assert found["count"]["credited"] == 1
    assert found["before"]["id"] == first
    assert found["before"]["count"]["met"] < found["count"]["met"]
    room.store.credit(second, missed, "")
    assert room.review(second)["count"]["credited"] == 0
    with pytest.raises(NotFound):
        room.store.credit(second, "nothing", "x")


def test_notes_for_the_facilitator(room: Room) -> None:
    key = begin(room)
    assert room.notes(key)["next"]["at"] > 0
    assert not next(row for row in room.notes(key)["goals"] if row["id"] == "contain")["done"]


def test_prepared_lines_need_no_model(room: Room) -> None:
    key = begin(room)
    room.ask(key, "ellis", "Do we have insurance?")
    room.ask(key, "ellis", "zzz")
    first, second = room.exercise(key)["messages"]
    assert first["origin"] == second["origin"] == "prepared"
    assert first["reply"] != second["reply"] == built_in("dental-ransomware").characters[0].other
    with pytest.raises(NotFound):
        room.ask(key, "stranger", "Hi")
    with pytest.raises(Conflict, match="no AI"):
        room.sort(key, "Unplug it")


@pytest.mark.parametrize(("reply", "origin"), [
    ("We lose about $6,000 a day.", "ai"), ("It costs us $9,999 a day.", "replaced"), ("See https://evil.example", "replaced"),
    ("Run `del` now", "replaced"), ("Open PowerShell first", "replaced"), ("vssadmin delete shadows", "replaced"), ("Just rm -rf it", "replaced"), ("Go to evil-login.com/reset", "replaced"), ("", "replaced"),
])  # fmt: skip
def test_an_ai_reply_is_checked(make_room: Callable[..., Room], reply: str, origin: str) -> None:
    room = make_room(says(reply))
    key = begin(room, ai=True)
    room.ask(key, "ellis", "What does a day cost?")
    [message] = room.exercise(key)["messages"]
    assert message["origin"] == origin
    assert (message["reply"] == reply) == (origin == "ai")
    assert message["model"] == ("small-model" if origin == "ai" else "")


def test_a_model_that_stops_does_not_stop_the_exercise(make_room: Callable[..., Room]) -> None:
    room = make_room(lambda _: httpx.Response(500))
    key = begin(room, ai=True)
    room.ask(key, "ellis", "Hello?")
    assert room.exercise(key)["messages"][0]["origin"] == "replaced"


def test_someone_outside_the_company_is_not_told_what_happened(make_room: Callable[..., Room]) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.content.decode())
        return answer({"says": "I don't know."})

    room = make_room(handler)
    key = begin(room, ai=True)
    with pytest.raises(NotFound):
        room.ask(key, "reporter", "What do you know?")
    room.store.jump(key, 29 * 60)
    room.ask(key, "reporter", "What do you know?")
    room.ask(key, "ellis", "What do you know?")
    title = room.exercise(key)["events"][0]["title"]
    assert title not in seen[0]
    assert title in seen[1]


def test_sorted_words_are_checked_and_not_logged(make_room: Callable[..., Room]) -> None:
    rows = [
        {"role": "it", "action": "isolate", "target": "server"}, {"role": "it", "action": "isolate", "target": "server"},
        {"role": "boss", "action": "tell", "target": "police"}, {"role": "it", "action": "hack", "target": "server"}, {"role": "it", "action": "isolate", "target": "police"},
    ]  # fmt: skip
    room = make_room(lambda _: answer({"decisions": rows}))
    key = begin(room, ai=True)
    assert room.sort(key, "text") == [rows[0], {"role": "", "action": "tell", "target": "police"}]
    assert room.exercise(key)["decisions"] == []


def test_a_long_reply_is_cut_at_a_sentence() -> None:
    text = players.shorten("This is one sentence. " * 60)
    assert len(text) <= players.LONGEST
    assert text.endswith("sentence.")
    assert players.shorten("word " * 200).endswith("\u2026")


def test_examples_are_added_once(make_room: Callable[..., Room]) -> None:
    room = make_room(samples=True)
    room.start()
    rows = room.exercises()
    assert sorted(row["state"] for row in rows) == ["finished", "paused"]
    for row in rows:
        room.store.remove(row["id"])
    again = make_room(samples=True)
    again.start()
    assert again.exercises() == []


def test_undo_is_open_for_one_minute(room: Room) -> None:
    key = begin(room)
    paid = room.decide(key, "owner", "pay", "attackers", "")
    room.store.jump(key, 61)
    with pytest.raises(Conflict, match="minute has passed"):
        room.store.undo(key, paid)


def test_a_saved_file_that_cannot_be_read_does_not_hide_the_others(room: Room) -> None:
    with room.store.db.connect(write=True) as db:
        db.execute("INSERT INTO scenario VALUES ('old', '{}', '2026')")
    assert len(room.scenarios()) == 3


def test_a_file_that_grows_past_the_limit_is_refused(room: Room, monkeypatch: pytest.MonkeyPatch) -> None:
    text = json.dumps(json.loads(data("scenarios/lost-laptop.json")) | {"id": "big"}, separators=(",", ":"))
    monkeypatch.setattr(store, "MAX_FILE", len(text) + 10)
    with pytest.raises(Conflict, match="too large"):
        room.store.add_scenario(text)
    assert len(room.scenarios()) == 3
