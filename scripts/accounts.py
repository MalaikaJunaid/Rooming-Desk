"""Local workstation owner provisioning. Never pass a password on the command line."""

import argparse
from getpass import getpass

from rooming import store


def prompt(name, role, replace=False):
    password = getpass("Password: ")
    if password != getpass("Repeat password: "):
        raise SystemExit("Passwords differ.")
    try:
        store.account(name, role, password, replace=replace)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("role", choices=store.ROLES)
    parser.add_argument(
        "--reset", action="store_true", help="Replace password and revoke all sessions."
    )
    args = parser.parse_args()
    prompt(args.name, args.role, args.reset)
