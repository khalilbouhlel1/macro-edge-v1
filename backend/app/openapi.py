"""Export the OpenAPI schema for frontend type generation.

Usage: uv run --directory backend python -m app.openapi [path]
Default target: docs/openapi.json at the repository root.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from app.main import create_app

DEFAULT_TARGET = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TARGET
    schema = create_app().openapi()
    target.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
