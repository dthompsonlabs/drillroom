# How it is built, and why

One Python process serves the web page and the API, and keeps the clock. Everything is saved in one SQLite file.

## One decision, step by step

```mermaid
sequenceDiagram
  participant Team
  participant Code
  participant AI
  Code-->>Team: An event arrives
  Team->>Code: "IT unplugs the file server"
  Code->>AI: The sentence, and the lists to choose from
  AI-->>Code: IT support, disconnect, the file server
  Code-->>Team: Is this right?
  Team->>Code: Log it
  Code->>Code: Save it with the time, choose what happens next
```

The AI step is optional. Without a model, the team chooses from the same three lists.

## Where things are

| File | Job |
|---|---|
| [`data/scenarios`](../src/drillroom/data/scenarios) | The three exercises, as readable JSON |
| [`scenario.py`](../src/drillroom/scenario.py) | The shape of a scenario, and every check on it |
| [`rules.py`](../src/drillroom/rules.py) | What happens next, the score and the downloaded review |
| [`players.py`](../src/drillroom/players.py) | What the AI is asked, and the checks on its answers |
| [`room.py`](../src/drillroom/room.py) | The clock, and what each page may see |
| [`store.py`](../src/drillroom/store.py) | Every change, each in one transaction |
| [`security.py`](../src/drillroom/security.py) | Refuses other hosts, other websites and oversized requests |
| [`web/src`](../web/src) | The interface |

## Decisions

**Rules keep the score, not AI.** A team should get the same review for the same decisions, and be able to ask why. Each goal is a list of decisions that count and a time, so the reason is always there to read.

**Decisions are chosen from lists.** "Handle the server" can mean five things. A role, an action and a target can be compared with a goal. The note beside it keeps the team's own words.

**The facilitator can overrule the rules.** Teams find good answers nobody wrote down. A credit needs a reason, and the review shows it as a credit, not as a goal the rules found.

**The clock counts running time.** It adds up small steps from a timer that ignores changes to the computer's clock. If the computer sleeps, that time isn't counted. If the app closes, the exercise comes back paused at the same moment.

**Time can be turned off.** Reading speed shouldn't decide who can take part. Extra time runs the clock at half speed, and "No clock" waits for the team. The goals and scoring stay the same.

**People outside the company get less.** The AI playing a reporter isn't told what has happened inside.

**Unlikely stories are tested.** An early version could destroy the backup at minute 9 and bring it back at minute 37 if the server was disconnected late. Tests now play different choices at different times and look for events that contradict each other.

## A mistake that was found and fixed

In the first measurement, I gave every character the full list of events. When asked "What have you heard?", the reporter recited the company's own internal reports, including the ransom amount and the locked backup. Nothing in the reply was false, so the check for made-up facts passed it.

People outside the company now get only their own facts, and a test reads what is sent to the model.
