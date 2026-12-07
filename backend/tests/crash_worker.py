"""Executed in a child OS process that the recovery test terminates mid-job."""
import sys
import time
from pathlib import Path

from app.modules.jobs.service import JobContext, claim

claimed = claim()
assert claimed
context = JobContext(*claimed)
context.checkpoint("extract", 20, lambda: {"document_uuid": "persisted"})
Path(sys.argv[1]).write_text(str(claimed[0]))
while True:
    time.sleep(1)
