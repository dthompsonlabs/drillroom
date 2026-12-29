# DrillRoom

**Run a practice cyber incident with your team and get a review of every decision.**

Built by [David Thompson](https://github.com/dthompsonlabs)

[![Checks](https://github.com/dthompsonlabs/drillroom/actions/workflows/checks.yml/badge.svg)](https://github.com/dthompsonlabs/drillroom/actions/workflows/checks.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3452a4)
![TypeScript](https://img.shields.io/badge/TypeScript-React-3452a4)
![SQLite](https://img.shields.io/badge/SQL-SQLite-3452a4)
[![MIT license](https://img.shields.io/badge/License-MIT-3452a4)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/room-dark.png">
  <img src="docs/images/room-light.png" alt="The exercise room, 20 minutes into a ransomware exercise. A timeline shows events above the line and decisions below it. The newest event is a call from the practice owner asking if they can just pay.">
</picture>

## What it does

Most small companies meet their first cyber incident without ever having practiced one. DrillRoom lets a team rehearse around one screen, with a made-up company and nothing at stake:

1. **Events arrive on a clock.** The front desk calls, files change, a reporter asks questions.
2. **The team decides.** Log who does what. What you decide changes what happens next.
3. **You can ask people.** The owner, the bank or the reporter answers, played by an AI model on your computer or from prepared lines.
4. **The review shows each goal:** met, late or missed, which decision counted, and what good looks like.

Three exercises are included: **ransomware at a dental office**, **changed bank details in a supplier's email** and **a lost laptop with client records**. They follow public guidance from CISA, NIST, the FBI, the FTC and HHS.

> DrillRoom is for practice. In a real incident, call a professional and your insurer.

## Try it in one minute

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), a free Python installer. You don't need an AI model, an account or an API key.

```sh
uvx --from https://github.com/dthompsonlabs/drillroom/releases/download/v1.0.0/drillroom-1.0.0-py3-none-any.whl drillroom
```

Your browser opens at `http://127.0.0.1:4101` with one exercise paused in the middle and one finished.

1. Choose **Continue** and answer the owner's question: "Can we just pay?"
2. Choose **Next event** to jump ahead, or **Resume** to let the clock run.
3. Open **Past exercises** to read a finished review.

## Built with

| Part | Language and tools | Why |
|---|---|---|
| Engine and API | **Python**, FastAPI, Pydantic | Keeps the clock and score, and checks every scenario before use |
| Saved exercises | **SQL** (SQLite) | A closed app comes back paused at the same moment |
| Interface | **TypeScript**, React, **CSS** | No component or chart library |
| AI (optional) | LM Studio or Ollama on your computer | Nothing is sent to a cloud service |
| Tests | pytest, Playwright, axe | The score is checked against marks made by hand |

```mermaid
flowchart LR
  E["Event"] --> T["Team decides"] --> R{"Fixed rules"}
  R -->|what happens next| E
  R -->|goal and time| V["Review"]
  AI["AI plays people"] -.->|answers questions| T
```

[How it is built, and why](docs/architecture.md) · [Write your own scenario](docs/scenarios.md)

## How well it works

**The score.** I marked 15 practice sessions by hand, 150 goals in all. The rules gave the same result on all 150. I wrote both the rules and the marks, so this proves that the code does what I meant, not that every expert would agree. A review showed why that matters: I had marked paying a fraudster's second invoice as fine once the real supplier had been called, and the rules agreed. Both are fixed.

**The AI.** I tested its two jobs with a small model on my own computer (gpt-oss-20b on an RTX 5060 Ti with 16 GB).

| What was counted | Result |
|---|---|
| Typed decisions sorted correctly | 27 of 30 |
| Character answers with an invented number, link or command | 0 of 24 |
| Character answers that changed a fact | 1 of 24 |
| Typical time | 0.8 seconds |

- **One of the three misses picked the wrong target.** "Phone Nora at Hollis" became a call to all customers and suppliers. A person checks every suggestion before it is logged.
- **The changed fact was small.** The reporter knew that "people" were sent home, and said "staff".
- **The set is small, and I adjusted the instructions to the AI while using it**, so expect lower numbers on your own words. [Every answer](docs/results.json)

## Security and privacy

- **AI never touches the score.** It can answer a question or suggest a log entry, and nothing else.
- **Everything stays on your computer.** The app only talks to AI models running on the same machine.
- **It teaches defense only.** The scenarios describe what a company sees, not how an attack is done.
- **Every change is scanned** for leaked secrets, known vulnerabilities and unsafe code.

[SECURITY.md](SECURITY.md) lists each risk, its protection and the test that proves it.

## Accessibility

Each exercise can run at half speed or without a clock, and the score doesn't change. **Display settings** has light and dark themes, high contrast, four text sizes, a typeface made for low vision, color-blind safe colors and a no-motion option. [What was tested](docs/accessibility.md)

## Limits

- The rules know the good answers I thought of. If your team finds another, the facilitator can credit it with a reason.
- The scenarios have not been reviewed by an outside incident response professional.
- Rules about reporting differ by place. The exercises say when to ask a lawyer, not what the law is.
- Everyone shares one screen. There is no sign-in, so don't put it on a network.

## More

[Run it from source](CONTRIBUTING.md) · [Change log](CHANGELOG.md) · [MIT license](LICENSE)

Designed and directed by David Thompson, and built with AI coding tools. The companies and people are made up. The typefaces are IBM Plex and Atkinson Hyperlegible, both under the SIL Open Font License.
