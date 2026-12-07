# Validation ledger

All commands are run from the repository root on Windows, unless noted. Integration checks require a reachable real MySQL database and never use SQLite.

| Phase | Checks / outcome |
|---|---|
| 0 | Requirements, constraints, defaults, risks and ADRs recorded. Empty-directory and tool availability inspected. Docker engine pipe unavailable; LibreOffice absent. |

Unverified infrastructure gates must be run using CI and docs/operations.md before release.
