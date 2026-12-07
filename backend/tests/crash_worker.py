"""Executed in a child OS process that the recovery test terminates mid-job."""

import sys
import time
from pathlib import Path

from app.modules.ai.service import generate
from app.modules.jobs.service import JobContext, claim

claimed = claim()
assert claimed
context = JobContext(*claimed)
context.checkpoint("extract", 20, lambda: {"document_uuid": "persisted"})


class InterruptedProvider:
    def generate_structured(self, **kwargs):
        Path(sys.argv[1]).write_text(str(claimed[0]))
        while True:
            time.sleep(1)


generate(context, InterruptedProvider(), "stub", "Interrupted test call")
