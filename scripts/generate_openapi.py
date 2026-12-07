"""Export backend contract and regenerate the frontend contract with openapi-typescript."""

import json
import subprocess
import sys
from pathlib import Path

from app.main import app

root = Path(__file__).resolve().parents[1]
(root / "backend/openapi.json").write_text(
    json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8"
)
subprocess.run(
    ["npm.cmd" if sys.platform == "win32" else "npm", "run", "generate:api"],
    cwd=root / "frontend",
    check=True,
)
