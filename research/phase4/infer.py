"""Run a trusted offline research model. Never writes, displays or uploads input names."""

import argparse
import json
from pathlib import Path

from matcher import ORDER, Engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=Path(__file__).parent / "model")
    parser.add_argument("--cache", type=Path, default=Path("cache"))
    parser.add_argument("--method", choices=ORDER)
    parser.add_argument(
        "--input",
        type=Path,
        help="Local JSON with arabic and latin arrays. Omit for the fictional example.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Report missing assets instead of falling back.",
    )
    opts = parser.parse_args()
    if opts.input:
        if opts.input.stat().st_size > 250000:
            raise ValueError("File too large.")
        data = json.loads(opts.input.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or set(data) != {"arabic", "latin"}:
            raise ValueError("Expected arabic and latin arrays.")
    else:
        data = {
            "arabic": ["سليم", "يوسف", "دانا", "نور", "نور"],
            "latin": ["Dana", "Noor", "Salim", "Yousuf"],
        }
    engine = Engine(opts.model, opts.cache, opts.method, strict=opts.strict)
    result = engine.suggest(data["arabic"], data["latin"])
    if result["degraded"]:
        result["error_type"] = engine.failure_type
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
