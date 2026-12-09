# ADR 005: review the exact versions being exported

Accepted 2026-12-09. The master prompt requires human review of AI drafts before export. Existing export requests snapshot versions but do not record a human acknowledgement.

Require an explicit human_reviewed boolean and a reviewed_versions map keyed by section key in each export request. Reject absent acknowledgement and stale/incomplete version maps. Compare current versions while holding the existing ordered section locks, then persist those exact immutable versions and the reviewer UUID in job parameters. Audit the review and export enqueue in the same transaction. No new database column, runtime dependency or service is needed.

The UI flushes autosave, fetches a fresh snapshot and opens an acknowledgement dialog listing the sections and versions. This acknowledgement attests the user's review; software cannot establish the quality of human judgement. An edit, restoration or regeneration increments a version and invalidates an earlier acknowledgement for any subsequent export. Already queued exports remain tied to their reviewed snapshot. API clients must supply this review contract too; the generated OpenAPI/frontend types document the change.

Legacy export jobs without a recorded reviewer are rejected by the worker, including retries. The user must queue a new reviewed snapshot. Already exported historical files are preserved.
