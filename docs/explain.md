# EXPLAIN review

2026-12-07T12:24:26.964772+00:00

Command: `python scripts/explain.py`. Empty/small development dataset; these plans do not establish production performance.

Server: 8.0.45

```sql
SELECT * FROM research_projects WHERE owner_id=1 AND status='in_review'
```

```text
{'id': 1, 'select_type': 'SIMPLE', 'table': 'research_projects', 'partitions': None, 'type': 'ref', 'possible_keys': 'ix_project_owner_status', 'key': 'ix_project_owner_status', 'key_len': '130', 'ref': 'const,const', 'rows': 1, 'filtered': 100.0, 'Extra': None}
```

```sql
SELECT * FROM conversion_jobs WHERE status='queued' ORDER BY lease_expires_at LIMIT 1 FOR UPDATE SKIP LOCKED
```

```text
{'id': 1, 'select_type': 'SIMPLE', 'table': 'conversion_jobs', 'partitions': None, 'type': 'ref', 'possible_keys': 'ix_job_status_lease', 'key': 'ix_job_status_lease', 'key_len': '82', 'ref': 'const', 'rows': 1, 'filtered': 100.0, 'Extra': None}
```

```sql
SELECT * FROM job_events WHERE job_id=1 ORDER BY created_at
```

```text
{'id': 1, 'select_type': 'SIMPLE', 'table': 'job_events', 'partitions': None, 'type': 'ref', 'possible_keys': 'ix_job_event_created', 'key': 'ix_job_event_created', 'key_len': '8', 'ref': 'const', 'rows': 1, 'filtered': 100.0, 'Extra': None}
```

```sql
SELECT * FROM proposal_sections WHERE proposal_id=1 AND `key`='rationale'
```

```text
{'id': 1, 'select_type': 'SIMPLE', 'table': None, 'partitions': None, 'type': None, 'possible_keys': None, 'key': None, 'key_len': None, 'ref': None, 'rows': None, 'filtered': None, 'Extra': 'no matching row in const table'}
```

Review: composite indexes correspond to owner/status, job status/lease, event job/date and section proposal/key filters. Optimizer choices with few rows are not a capacity result. Re-run with production cardinalities before adding indexes.