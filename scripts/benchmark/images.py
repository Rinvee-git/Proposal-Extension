"""Build/tag each requested image stage and record observed sizes/history; requires Docker."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

results = {}
for stage in ["frontend-build", "backend-deps", "runtime"]:
    tag = "proposal-measure:" + stage
    subprocess.run(["docker", "build", "--target", stage, "-t", tag, "."], check=True)
    size = subprocess.run(
        ["docker", "image", "inspect", tag, "--format", "{{.Size}}"],
        capture_output=True,
        text=True,
        check=True,
    )
    history = subprocess.run(
        ["docker", "history", tag, "--no-trunc"], capture_output=True, text=True, check=True
    )
    results[stage] = {"bytes": int(size.stdout.strip()), "history": history.stdout}
destination = Path("docs/measurements") / (datetime.now(UTC).date().isoformat() + "-images.json")
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(results, indent=2), encoding="utf-8")
print(destination)
