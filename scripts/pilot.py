"""Timed paired usability study. Store only consented, coded observations."""

import argparse
import json
import statistics
import time
from pathlib import Path

from rooming.operations import utc


def summarize(rows):
    if not rows:
        raise ValueError("No observations recorded.")
    seen = set()
    savings = []
    counts = {
        k: dict(completed=0, incorrect=0, missed=0, false_flags=0, corrections=0)
        for k in ("excel", "desk")
    }
    for r in rows:
        if r["participant"] in seen:
            raise ValueError("Use one paired observation per participant.")
        seen.add(r["participant"])
        for tool in counts:
            d = r[tool]
            if not d["seconds"] > 0:
                raise ValueError("Invalid elapsed time.")
            for k in counts[tool]:
                if type(d[k]) is not int or d[k] < 0 or (k == "completed" and d[k] > 1):
                    raise ValueError("Check observed counts.")
                counts[tool][k] += d[k]
        if all(r[k]["completed"] for k in counts):
            savings.append(round(100 * (1 - r["desk"]["seconds"] / r["excel"]["seconds"]), 2))
    for c in counts.values():
        c["completion_pct"] = round(100 * c["completed"] / len(rows), 2)
    return dict(
        participants=len(seen),
        tools=counts,
        completed_pairs=len(savings),
        paired_savings_pct=savings,
        median_pct=statistics.median(savings) if savings else None,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    rows = (
        [json.loads(s) for s in args.file.read_text(encoding="utf-8").splitlines() if s.strip()]
        if args.file.exists()
        else []
    )
    if args.record:
        if input("Consent and comparable tasks confirmed? Type YES to begin. ") != "YES":
            return
        r = dict(utc=utc(), participant=input("Participant code only ").strip())
        if not r["participant"] or any(z["participant"] == r["participant"] for z in rows):
            raise ValueError("Enter a new participant code.")
        order = ["excel", "desk"][:: (-1 if len(rows) % 2 else 1)]
        r["order"] = order
        for tool in order:
            input(f"Prepare {tool} task. Enter to start.")
            start = time.perf_counter()
            input("Enter when the participant stops.")
            obs = dict(seconds=round(time.perf_counter() - start, 3))
            for k in ("completed", "incorrect", "missed", "false_flags", "corrections"):
                obs[k] = int(input(k + (" (1 or 0) " if k == "completed" else " ")))
            r[tool] = obs
        r["feedback"] = input("Consent-cleared feedback without names or booking details ")
        summarize(rows + [r])
        args.file.parent.mkdir(parents=True, exist_ok=True)
        with args.file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r) + "\n")
        rows.append(r)
    print(json.dumps(summarize(rows), indent=2))


if __name__ == "__main__":
    main()
