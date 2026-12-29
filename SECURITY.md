# Security

## Report a problem

Please use [private vulnerability reporting](https://github.com/dthompsonlabs/drillroom/security/advisories/new) instead of a public issue. Only the latest release gets fixes.

## What is protected, and how

| Risk | Protection | Tested in |
|---|---|---|
| The AI changes the score | It has no way to. Fixed rules compare decisions with the scenario. | [`test_rules.py`](tests/test_rules.py) |
| The AI logs a decision nobody made | It can only suggest entries from the scenario's own lists, and a person logs each one | [`test_room.py`](tests/test_room.py) |
| A character says something harmful or made up | A reply with a link, a common command or a number that isn't in the scenario is replaced by a prepared line | [`test_room.py`](tests/test_room.py) |
| The team sees the answers | Goals, coming events and people who haven't appeared yet are left out of what the page receives | [`test_room.py`](tests/test_room.py) |
| Someone mistakes an exercise for a real incident | Every room, review and downloaded file says that it is practice | [`test_rules.py`](tests/test_rules.py) |
| A scenario file is broken or built to cause harm | It is data only. Its size, fields, links and rules are checked before it is saved. | [`test_rules.py`](tests/test_rules.py) |
| A note adds links or code to the review file | Notes are written as plain text | [`test_rules.py`](tests/test_rules.py) |
| A bad decision is quietly erased | It can be undone for one minute, and not after something followed from it | [`test_room.py`](tests/test_room.py) |
| Another website sends requests to the app | Host, Origin and Fetch Metadata checks before any other code runs | [`test_api.py`](tests/test_api.py) |

## Checked on every change

- [Gitleaks](https://github.com/gitleaks/gitleaks) scans the full history for secrets.
- pip-audit and pnpm audit look for known vulnerabilities in dependencies.
- Bandit and CodeQL look for unsafe code.
- Build steps are pinned to exact versions, and jobs get the least access they need.
- Each release carries a signed record of how it was built.

## Not covered

- **Everything a character says.** The checks catch numbers written in digits, links and common commands. A wrong statement in plain words can pass.
- **The facilitator notes are not locked.** Anyone at the screen can open them.
- **Other programs on your computer.** Exercises are in a normal, unencrypted file in your user folder. Use made-up names, not a real incident.
- There is no sign-in, so keep the app on `127.0.0.1`. There has been no outside security audit.
