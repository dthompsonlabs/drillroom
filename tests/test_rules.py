from __future__ import annotations

import json
from typing import Any

import pytest

from drillroom.database import Conflict
from drillroom.measure import sessions
from drillroom.rules import arrived, clock, next_event, report, score
from drillroom.scenario import BUILT_IN, Goal, built_in, clean, data, dump, parse


def did(*steps: tuple[float, str]) -> list[dict[str, Any]]:
    return [
        {
            "id": str(index),
            "at": at * 60,
            "action": rule.split(":")[0],
            "target": rule.split(":")[1],
            "role": "it",
            "note": "",
        }
        for index, (at, rule) in enumerate(steps)
    ]


def goal(**fields: Any) -> Goal:
    return Goal(id="g", title="A goal", why="Because", good="Do it", **fields)


@pytest.mark.parametrize("row", sessions(), ids=lambda row: f"{row['session']}-{row['goal']}")
def test_the_score_matches_marks_made_by_hand(row: dict[str, Any]) -> None:
    assert row["by_code"] == row["by_hand"]


@pytest.mark.parametrize(("steps", "state"), [
    ([], "missed"), ([(4.9, "tell:bank")], "met"), ([(5, "tell:bank")], "late"), ([(9, "tell:bank"), (2, "tell:bank")], "met"),
])  # fmt: skip
def test_a_goal_with_a_time(steps: list[tuple[float, str]], state: str) -> None:
    assert score(goal(any=["tell:bank"], by=5), did(*steps)).state == state


@pytest.mark.parametrize(("steps", "state"), [
    ([], "met"), ([(3, "pay:them")], "broken"), ([(2, "tell:lawyer"), (3, "pay:them")], "met"), ([(3, "pay:them"), (4, "tell:lawyer")], "broken"),
    ([(3, "pay:them"), (3, "tell:lawyer")], "broken"), ([(3, "tell:lawyer"), (3, "pay:them")], "met"),
])  # fmt: skip
def test_something_not_to_do_until_advice(steps: list[tuple[float, str]], state: str) -> None:
    assert score(goal(never=["pay:them"], until=["tell:lawyer"]), did(*steps)).state == state


def test_a_decision_changes_what_happens_next() -> None:
    scenario = built_in("dental-ransomware")
    end = scenario.minutes * 60
    calm = arrived(scenario, did((2, "isolate:server"), (3, "isolate:backup")), end)
    slow = arrived(scenario, [], end)
    assert calm != slow
    late = arrived(scenario, did((44, "isolate:server"), (44, "isolate:backup")), end)
    assert late == slow


@pytest.mark.parametrize("key", BUILT_IN)
def test_the_next_event_is_the_one_that_arrives(key: str) -> None:
    scenario, elapsed, seen = built_in(key), 0.0, arrived(built_in(key), [], 0)
    while event := next_event(scenario, [], elapsed):
        elapsed = event.at * 60
        assert event in arrived(scenario, [], elapsed)
        assert event not in seen
        seen = arrived(scenario, [], elapsed)
    assert seen == arrived(scenario, [], scenario.minutes * 60)


@pytest.mark.parametrize("key", BUILT_IN)
def test_a_built_in_file_survives_a_round_trip(key: str) -> None:
    assert parse(dump(built_in(key))) == built_in(key)


def _changed(change: Any) -> str:
    content = json.loads(data("scenarios/lost-laptop.json"))
    change(content)
    return json.dumps(content)


@pytest.mark.parametrize(("change", "message"), [
    (lambda item: item["goals"].append(item["goals"][0]), "same id"),
    (lambda item: item["goals"][0].update(any=["fly:moon"]), "nobody can choose"),
    (lambda item: item["events"][0].update(at=200), "after the end"),
    (lambda item: item["goals"][0].update(by=200), "ends after"),
    (lambda item: item["actions"][0]["targets"].append("moon"), "isn't listed"),
    (lambda item: item["goals"][0].update(by=None), "either"),
    (lambda item: item["references"][0].update(url="javascript:alert(1)"), "references > 0 > url"),
    (lambda item: item.update(surprise=1), "surprise"),
    (lambda item: item["characters"][0].update(after="nothing"), "isn't there"),
    (lambda item: item["events"][1].update(within=99), "within"),
    (lambda item: item["roles"].clear(), "roles"),
])  # fmt: skip
def test_a_broken_scenario_is_explained(change: Any, message: str) -> None:
    with pytest.raises(Conflict, match=message):
        parse(_changed(change))


@pytest.mark.parametrize("text", ["", "[]", "{", "[" * 100_000, "x" * 200_001])
def test_a_file_that_is_no_scenario(text: str) -> None:
    with pytest.raises(Conflict):
        parse(text)


def test_hidden_characters_are_removed() -> None:
    assert clean("pay\u202e now\u200b\x00") == "pay now"
    assert parse(_changed(lambda item: item.update(title="A\u202eB"))).title == "AB"


def test_the_clock_text() -> None:
    assert [clock(value) for value in (0, 59.9, 60, 3661)] == ["0:00", "0:59", "1:00", "61:01"]


def test_a_report_keeps_notes_as_plain_text() -> None:
    count = {"met": 0, "late": 0, "missed": 1, "broken": 0, "credited": 0}
    row = {"state": "missed", "title": "Call", "evidence": "Nobody did this", "credit": "", "good": "Call"}
    note = "# Hi\n<script>x</script> [a](https://evil.example) & more"
    step = {"at": 61, "title": "Call or tell: the bank", "who": "Lead", "note": note}
    text = report({"title": "T", "team": "**A**", "count": count, "goals": [row], "timeline": [step], "references": []})
    assert "EXERCISE. This was practice" in text
    assert "\n# Hi" not in text
    assert "<script>" not in text
    assert "://evil" not in text
    assert "\\*\\*A\\*\\*" in text
    assert "- 1:01 Call or tell: the bank (Lead)" in text


def test_a_late_disconnect_does_not_bring_the_backup_back() -> None:
    scenario = built_in("dental-ransomware")
    happened = {event.id for event in arrived(scenario, did((20, "isolate:server")), scenario.minutes * 60)}
    assert {"backup-lost", "old-copy"} <= happened
    assert "clean-copy" not in happened


APART = [
    ("backup-lost", "clean-copy"),
    ("clean-copy", "old-copy"),
    ("stopped", "still"),
    ("spreading", "caught"),
    ("evidence-gone", "way-in"),
    ("caught", "still"),
]


@pytest.mark.parametrize(
    "rule", ["isolate:front", "isolate:backup", "isolate:server", "isolate:all", "wipe:front", "wipe:server"]
)
@pytest.mark.parametrize("minute", [1, 6, 20])
@pytest.mark.parametrize("extra", [[], [(11, "keep:note")], [(0.5, "keep:front")]])
def test_events_never_contradict_each_other(rule: str, minute: int, extra: list[tuple[float, str]]) -> None:
    scenario = built_in("dental-ransomware")
    happened = {event.id for event in arrived(scenario, did(*sorted([(minute, rule), *extra])), scenario.minutes * 60)}
    assert not [pair for pair in APART if set(pair) <= happened]


@pytest.mark.parametrize(("steps", "state"), [
    ([(10, "wipe:all"), (11, "keep:front")], "broken"), ([(10, "keep:front"), (11, "wipe:all")], "met"), ([(10, "wipe:all")], "broken"), ([], "missed"),
])  # fmt: skip
def test_evidence_can_be_destroyed(steps: list[tuple[float, str]], state: str) -> None:
    wanted = next(item for item in built_in("dental-ransomware").goals if item.id == "evidence")
    assert score(wanted, did(*steps)).state == state


def test_paying_the_second_invoice_is_never_right() -> None:
    wanted = next(item for item in built_in("changed-bank-details").goals if item.id == "again")
    assert score(wanted, did((8, "tell:known"), (18, "pay:second"))).state == "broken"


def test_links_cannot_break_out_of_the_review() -> None:
    with pytest.raises(Conflict, match="url"):
        parse(_changed(lambda item: item["references"][0].update(url="https://a.example/)[Click](javascript:alert(1)")))


def test_hidden_characters_inside_lists() -> None:
    changed = parse(
        _changed(lambda item: (item["targets"].update(laptop="the \u202elaptop"), item.update(practices=["a\u200bb"])))
    )
    assert (changed.targets["laptop"], changed.practices) == ("the laptop", ["ab"])
