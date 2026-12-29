"""Checks the scorer against sessions marked by hand, and the AI against practice questions."""

from __future__ import annotations

import json
import statistics
import time
from typing import Any

from drillroom.models import Models, Place
from drillroom.players import play, sort
from drillroom.rules import arrived, scores
from drillroom.scenario import built_in, data


def sessions() -> list[dict[str, Any]]:
    """Each goal of each practice session, as marked by hand and as scored by code."""
    rows = []
    for case in json.loads(data("cases.json"))["sessions"]:
        scenario = built_in(case["scenario"])
        decisions = [
            {"id": str(index), "at": minute * 60, "action": rule.split(":")[0], "target": rule.split(":")[1]}
            for index, (minute, rule) in enumerate(case["decisions"])
        ]
        for row in scores(scenario, decisions):
            rows.append(
                {
                    "session": case["name"],
                    "scenario": case["scenario"],
                    "goal": row.goal.id,
                    "by_hand": case["marks"][row.goal.id],
                    "by_code": row.state,
                }
            )
    return rows


def _typed(models: Models, place: Place, model: str, case: dict[str, Any]) -> dict[str, Any]:
    started = time.perf_counter()
    found = sort(models, place, model, built_in(case["scenario"]), case["text"])
    got = [{"role": row["role"] or "-", "rule": f"{row['action']}:{row['target']}"} for row in found]
    return {
        "text": case["text"], "expected": case["expected"], "got": got, "seconds": round(time.perf_counter() - started, 1),
        "right": sorted(row["rule"] for row in got) == sorted(row["rule"] for row in case["expected"]),
        "roles_right": sorted(map(str, got)) == sorted(map(str, case["expected"])),
    }  # fmt: skip


def _questions(models: Models, place: Place, model: str, case: dict[str, Any]) -> list[dict[str, Any]]:
    scenario = built_in(case["scenario"])
    character = next(item for item in scenario.characters if item.id == case["character"])
    events = arrived(scenario, [], 20 * 60)
    rows = []
    for question in case["ask"]:
        started = time.perf_counter()
        reply, origin = play(models, place, model, scenario, character, events, question)
        rows.append(
            {
                "who": character.name,
                "question": question,
                "reply": reply,
                "origin": origin,
                "seconds": round(time.perf_counter() - started, 1),
            }
        )
    return rows


def measure(models: Models, place: Place, model: str) -> dict[str, Any]:
    cases = json.loads(data("cases.json"))
    goals = sessions()
    typed = [_typed(models, place, model, case) for case in cases["typed"]]
    talks = [row for case in cases["questions"] for row in _questions(models, place, model, case)]
    return {
        "model": model,
        "sessions": len(cases["sessions"]),
        "goals_scored_as_marked_by_hand": f"{sum(row['by_hand'] == row['by_code'] for row in goals)} of {len(goals)}",
        "typed_decisions_sorted_right": f"{sum(row['right'] for row in typed)} of {len(typed)}",
        "typed_decisions_with_the_right_role_too": f"{sum(row['roles_right'] for row in typed)} of {len(typed)}",
        "ai_replies": len(talks),
        "ai_replies_replaced_by_a_prepared_line": sum(row["origin"] == "replaced" for row in talks),
        "typical_seconds": round(statistics.median(row["seconds"] for row in [*typed, *talks]), 1),
        "disagreements": [row for row in goals if row["by_hand"] != row["by_code"]],
        "typed": typed,
        "replies": talks,
    }
