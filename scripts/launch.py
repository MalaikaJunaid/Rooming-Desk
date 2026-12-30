"""Windows-friendly launcher. Inspect first and preserve installed versions."""

import argparse
import importlib.metadata as md
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 1))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--uploads", action="store_true", help="Enable local file comparison (default)"
    )
    parser.add_argument(
        "--check", action="store_true", help="Report dependencies without installing or starting"
    )
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        raise SystemExit("Choose the project's Python 3.12 virtual environment.")
    os.chdir(ROOT)
    print("Using", sys.executable, sys.version.split()[0])
    missing = []
    for file in ("requirements.txt", "requirements-dev.txt"):
        for spec in Path(file).read_text(encoding="utf-8").splitlines():
            if "==" not in spec:
                continue
            package, pin = spec.split("==")
            try:
                found = md.version(package)
                print(
                    f"{package:20} {found}"
                    + (f" (tested {pin}, preserving installed version)" if pin != found else "")
                )
            except md.PackageNotFoundError:
                missing.append(spec)
                print(package, "missing")

    def call(*cmd):
        return subprocess.run([sys.executable, "-m", *cmd], check=False).returncode

    if args.check:
        status = call("pip", "check")
        return 1 if missing or status else 0
    if missing:
        print("Missing dependencies:", ", ".join(missing))
        if input(
            "Install these and their dependencies in this venv? [y/N] "
        ).strip().casefold() not in ("y", "yes"):
            return 1
        if call("pip", "install", *missing):
            return 1
    if call("pip", "check") or call("pytest", "-q"):
        print("See README.md for an isolated fallback. Your .venv can stay in place.")
        return 1
    os.environ.setdefault("PUBLIC_DEMO", "false")
    from rooming.config import public

    if not public():
        from rooming import store
        from scripts.accounts import prompt

        if not store.entries("SELECT 1 FROM users LIMIT 1"):
            print("Create the first local administrator. Passwords must be 12–256 characters.")
            prompt(input("Username: "), "Administrator")
    print("Open http://127.0.0.1:8501 in a browser. Press Ctrl+C to stop.", flush=True)
    return call(
        "streamlit",
        "run",
        "app.py",
        "--server.address",
        "127.0.0.1",
        "--server.port",
        "8501",
        "--server.headless",
        "false",
    )


if __name__ == "__main__":
    raise SystemExit(main())
