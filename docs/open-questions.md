# Open questions

Recorded 2026-12-09. Continue with these defaults unless an actual dependency prevents progress.

| Question | Default / impact |
|---|---|
| Where are AGENTS.md and the separate motion/theme specifications? | Use the complete owner-supplied docs/specs/master-prompt.md. Its hard constraints and section 10 govern this run; reconcile later files if supplied. |
| Which institution template should ship? | Preserve existing QF-EX02 and the sample fixture; editable placeholder schemas remain the source of sections. |
| What counts as human review before export? | Implemented in ADR 005: explicit acknowledgement and exact version map, with API rejection of stale/incomplete reviews. |
| Which AI endpoint is approved? | Disabled/manual by default; stub is explicit test-only; external needs environment credentials and administrator consent. |
| Should Google sign-in be enabled? | Off; advertise only fully implemented configured providers. |
| What is reviewer scope and retention policy? | Preserve existing reviewer access; authors see their own projects; manual retention. |
| How should the brand be supplied? | Copy the exact owner-supplied Downloads files; retain master unchanged. Generate icons from the mark by resize/compression only. |
| Are PyMuPDF distribution terms acceptable? | Owner must assess AGPL/commercial terms; retain requested PDF-input implementation. |
| What production capacity can be claimed? | Local repeated stub results are recorded; disposable Docker app/MySQL 8.4 measurements follow. No production capacity claim without target-host workloads. |
