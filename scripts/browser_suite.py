"""Start two isolated loopback test servers for the UI regression suite."""

import multiprocessing
import os
import runpy
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx


def serve(locked, url, db):
    os.environ.update(PUBLIC_DEMO=locked, DESK_DB=db)
    sys.argv = [
        "streamlit",
        "run",
        "app.py",
        "--server.address",
        "127.0.0.1",
        "--server.port",
        url.split(":")[-1],
    ]
    runpy.run_module("streamlit", run_name="__main__")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(
            os.environ,
            DESK_DB=str(Path(tmp) / "qa.sqlite3"),
            DESK_TEST_PASSWORD=secrets.token_urlsafe(32),
            DESK_TEST_URL="http://127.0.0.1:18501",
            DESK_LOCKED_URL="http://127.0.0.1:18514",
        )
        servers = []
        python = [sys.executable, "-m"]
        subprocess.run([*python, "scripts.browser_login"], env=env, check=True)
        try:
            for locked, key in (("false", "DESK_TEST_URL"), ("true", "DESK_LOCKED_URL")):
                url = env[key]
                server = multiprocessing.Process(target=serve, args=(locked, url, env["DESK_DB"]))
                server.start()
                servers.append(server)
                for _ in range(40):
                    time.sleep(0.5)
                    if not server.is_alive():
                        raise RuntimeError("Local server unavailable")
                    try:
                        if httpx.get(url + "/_stcore/health").is_success:
                            break
                    except httpx.HTTPError:
                        pass
            for script in ("browser_check", "check_hub", "browser_shadow", "browser_shadow_locked"):
                if script.endswith("_locked"):
                    env["DESK_TEST_URL"] = env["DESK_LOCKED_URL"]
                subprocess.run(
                    [*python, "scripts." + script.removesuffix("_locked")], check=True, env=env
                )
        finally:
            for server in servers:
                server.terminate()
                server.join(timeout=10)


if __name__ == "__main__":
    main()
