"""Record actual MySQL plans; rerun with representative production cardinalities."""

from datetime import UTC, datetime
from pathlib import Path

from app.core.db import engine
from sqlalchemy import text

queries = [
    "SELECT * FROM research_projects WHERE owner_id=1 AND status='in_review'",
    "SELECT * FROM conversion_jobs WHERE status='queued' ORDER BY lease_expires_at LIMIT 1 FOR UPDATE SKIP LOCKED",
    "SELECT * FROM job_events WHERE job_id=1 ORDER BY created_at",
    "SELECT * FROM proposal_sections WHERE proposal_id=1 AND `key`='rationale'",
]
lines = [
    "# EXPLAIN review",
    "",
    datetime.now(UTC).isoformat(),
    "",
    "Command: `python scripts/explain.py`. Empty/small development dataset; these plans do not establish production performance.",
    "",
]
with engine.connect() as connection:
    lines += [f"Server: {connection.scalar(text('SELECT VERSION()'))}", ""]
    for query in queries:
        rows = list(connection.execute(text("EXPLAIN " + query)).mappings())
        lines += [
            f"```sql\n{query}\n```",
            "",
            "```text",
            *[str(dict(row)) for row in rows],
            "```",
            "",
        ]
    connection.rollback()
lines += [
    "Review: composite indexes correspond to owner/status, job status/lease, event job/date and section proposal/key filters. Optimizer choices with few rows are not a capacity result. Re-run with production cardinalities before adding indexes."
]
Path("docs/explain.md").write_text("\n".join(lines), encoding="utf-8")
