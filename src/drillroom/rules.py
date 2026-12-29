"""What happens next and how it is scored. Pure functions: the same decisions always give the same result."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from drillroom.scenario import Event, Goal, Scenario

Decision = dict[str, Any]  # role, action, target, note, at (exercise seconds), id


def said(decision: Decision) -> str:
    return f"{decision['action']}:{decision['target']}"


def first(rules: list[str], decisions: list[Decision], before: float | None = None) -> Decision | None:
    """The earliest decision that fits. At exactly the same moment, the event comes first."""
    fits = [item for item in decisions if said(item) in rules and (before is None or item["at"] < before)]
    return min(fits, key=lambda item: float(item["at"]), default=None)


def _order(decision: Decision, decisions: list[Decision]) -> tuple[float, int]:
    return float(decision["at"]), decisions.index(decision)


def happens(event: Event, decisions: list[Decision]) -> bool:
    limit = 60 * (event.at if event.within is None else event.within)
    cause, stop = first(event.when, decisions, limit), first(event.unless, decisions, limit)
    if not event.when:
        return stop is None
    return cause is not None and (stop is None or _order(cause, decisions) < _order(stop, decisions))


def arrived(scenario: Scenario, decisions: list[Decision], elapsed: float) -> list[Event]:
    due = sorted((event for event in scenario.events if event.at * 60 <= elapsed), key=lambda event: event.at)
    return [event for event in due if happens(event, decisions)]


def next_event(scenario: Scenario, decisions: list[Decision], elapsed: float) -> Event | None:
    ahead = sorted((event for event in scenario.events if event.at * 60 > elapsed), key=lambda event: event.at)
    return next((event for event in ahead if happens(event, decisions)), None)


@dataclass(frozen=True)
class Score:
    goal: Goal
    state: str  # met, late, missed or broken
    decision: Decision | None
    cleared: Decision | None = None  # what the team did first, so that this was fine

    @property
    def met(self) -> bool:
        return self.state == "met"


def score(goal: Goal, decisions: list[Decision]) -> Score:
    if goal.any and goal.by is not None:
        found, spoiler = first(goal.any, decisions), first(goal.spoiled, decisions)
        if spoiler and (not found or _order(spoiler, decisions) < _order(found, decisions)):
            return Score(goal, "broken", spoiler)
        if not found:
            return Score(goal, "missed", None)
        return Score(goal, "met" if found["at"] < goal.by * 60 else "late", found)
    slip = first(goal.never, decisions)
    if not slip:
        return Score(goal, "met", None)
    cleared = first(goal.until, decisions)
    if cleared and _order(cleared, decisions) < _order(slip, decisions):
        return Score(goal, "met", slip, cleared)
    return Score(goal, "broken", slip)


def scores(scenario: Scenario, decisions: list[Decision]) -> list[Score]:
    return [score(goal, decisions) for goal in scenario.goals]


def words(scenario: Scenario, decision: Decision) -> str:
    label = next(action.label for action in scenario.actions if action.id == decision["action"])
    return f"{label}: {scenario.targets[decision['target']]}"


def role(scenario: Scenario, key: str) -> str:
    return next(item.name for item in scenario.roles if item.id == key)


def clock(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 60}:{whole % 60:02d}"


def summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    return {
        state: sum(row["state"] == state for row in rows) for state in ("met", "late", "missed", "broken", "credited")
    }


def _line(text: str) -> str:
    """One line of plain text inside Markdown, so a note can't add headings, links or HTML."""
    text = " ".join(text.split()).replace("://", ":\u200b//").replace("www.", "www\u200b.")
    return "".join(f"\\{char}" if char in "\\`*_[]<>#|~&" else char for char in text)


STATES = {
    "met": "Met",
    "late": "Late",
    "missed": "Missed",
    "broken": "Not kept",
    "credited": "Credited by the facilitator",
}


def report(review: dict[str, Any]) -> str:
    """The review as Markdown. Every line comes from the saved decisions."""
    count = review["count"]
    done = count["met"] + count["credited"]
    lines = [
        f"# {_line(review['title'])}: review", "", "EXERCISE. This was practice with a made-up company, not a real incident.", "",
        f"Team: {_line(review['team'])}", "", f"{done} of {len(review['goals'])} goals met.", "", "## Goals", "",
    ]  # fmt: skip
    for goal in review["goals"]:
        lines.append(f"- **{STATES[goal['state']]}**: {_line(goal['title'])}. {_line(goal['evidence'])}")
        if goal["credit"]:
            lines.append(f"  - Facilitator's note: {_line(goal['credit'])}")
        if goal["state"] not in ("met", "credited"):
            lines.append(f"  - Next time: {_line(goal['good'])}")
    lines += ["", "## Timeline", ""]
    for row in review["timeline"]:
        lines.append(f"- {clock(row['at'])} {_line(row['title'])}" + (f" ({_line(row['who'])})" if row["who"] else ""))
        if row["note"]:
            lines.append(f"  - {_line(row['note'])}")
    lines += ["", "## Public guidance", ""] + [
        f"- [{_line(item['title'])}]({item['url']})" for item in review["references"]
    ]
    return "\n".join(lines) + "\n"
