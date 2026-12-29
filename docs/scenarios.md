# Write your own scenario

A scenario is one JSON file. Download a built-in one from the **Scenarios** page, change it, give it a new `id` and add it with **Add a scenario file**. If something is wrong, the app says where. Use made-up names, not a real incident.

| Part | What it holds |
|---|---|
| `roles` | Who is at the table |
| `actions` and `targets` | What a team can do, and to what. Both are shown from the start, so don't name anything there that should be a surprise. |
| `events` | What happens at which minute (`at`) |
| `goals` | What good looks like |
| `characters` | People the team can ask, what they know and their prepared lines |
| `references` | The public guidance it is based on (`https` links only) |

A decision is written as `action:target`, such as `tell:bank`.

## Events that depend on a decision

| Field | Meaning |
|---|---|
| `if` | It happens only if the team made one of these decisions before it |
| `unless` | It doesn't happen if the team made one of these decisions before it |
| both | Whichever was decided first counts |
| `within` | Only decisions before this minute count. Use it when an earlier choice settled the matter. |

## Goals

| Kind | Fields |
|---|---|
| Something to do in time | `any` (one of these decisions) and `by` (the minute). `spoiled` lists decisions that ruin it if they come first. |
| Something not to do | `never`, and `until` if it is fine after another decision |

Each goal also needs `why` and `good`, which the review shows.

## Characters

`after` names the event that introduces a person. Until then the team can't see or ask them. With `outside: true`, a person isn't told what has happened inside the company.
