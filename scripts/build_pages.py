"""Render a static replay from allowlisted fictional inputs only."""

import json
from pathlib import Path
from shutil import copyfile

from integrations import hub
from integrations.canonical import Window
from integrations.opera_mock.adapter import Replay
from integrations.opera_mock.fixtures import DAY
from rooming import shadow
from rooming.config import ROOT
from rooming.events import event, initial


def stays():
    replay = Replay()
    hotel = replay.properties()[0]
    original, revised = [
        replay.fetch(hotel, Window(DAY, DAY), revision=flag) for flag in (False, True)
    ]
    versions = []
    for snapshot in (original, revised):
        tables, cfg = initial([original.table(True), snapshot.table()])
        hub.prepare(cfg, snapshot, True)
        run = event(tables, cfg)

        def fields(row):
            return [row.arrival.strftime("%d %b"), row.departure.strftime("%d %b"), row.room]

        versions.append(
            [
                dict(
                    name=x.a.guest,
                    agency=fields(x.a),
                    hotel=fields(x.h),
                    score=round(x.evidence.score * 100, 1),
                )
                for x in run.items()
            ]
        )
    return versions


def build(target):
    target.mkdir(parents=True, exist_ok=True)
    run = shadow.example()
    report = shadow.compare(run)
    if report["method"] != "PG":
        raise RuntimeError("Expected verified model for the example.")
    cases = shadow.dashboard(run, report, [], True)["rows"]
    data = dict(stays=stays(), lab=cases)
    for name in ("index.html", "theme.css", "demo.js"):
        copyfile(ROOT / "docs" / name, target / name)
    copyfile(ROOT / "ui" / "illustration.js", target / "illustration.js")
    (target / "fixtures.js").write_text(
        "const replay = " + json.dumps(data, allow_nan=False) + ";", encoding="utf8"
    )


if __name__ == "__main__":
    target = Path("_site")
    build(target)
    for file in ("fixtures.js", "illustration.js"):
        copyfile(target / file, ROOT / "docs" / file)
