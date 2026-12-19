from __future__ import annotations

import argparse
import json
from pathlib import Path

from lfo.film_experiment import summarize_experiment, validate_experiment


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and summarize an lfo.film.experiment.v1 manifest")
    parser.add_argument("command", choices=["validate", "summarize"])
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    value = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    result = summarize_experiment(value) if args.command == "summarize" else validate_experiment(value)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
