"""Build one offline Canvas preset or design snapshot as JSON. No submission."""

from __future__ import annotations

import argparse
import json
import sys

from lfo.comfy.models.qwen_tts import SKILL_ROOT, prepare_workflow


def main() -> None:
    spec = json.loads((SKILL_ROOT / "capability.json").read_bytes())
    fields = {f["key"]: f for f in spec["fields"]}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request-id", required=True)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--mode", required=True, choices=["tts", "design"])
    for key in ("language", "speaker"):
        parser.add_argument(
            f"--{key}",
            choices=[option["value"] for option in fields[key]["options"]],
            default=fields[key]["default"] if key == "language" else None,
        )
    parser.add_argument("--tempo", type=float, default=fields["tempo"]["default"])
    parser.add_argument("--instruct")
    parser.add_argument("--seed", type=int)
    args = vars(parser.parse_args())
    snapshot = {
        "node_type": spec["node_types"][0],
        "provider": spec["id"],
        "model": spec["models"][0]["id"],
        "mode": args.pop("mode"),
        "request_id": args.pop("request_id"),
        "prompt": args.pop("prompt"),
        "inputs": {},
        "parameters": {k: v for k, v in args.items() if v is not None},
    }
    try:
        prepare_workflow(snapshot)
    except ValueError as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(json.dumps(snapshot, ensure_ascii=False, allow_nan=False).encode() + b"\n")


if __name__ == "__main__":
    main()
