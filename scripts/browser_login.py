"""Use a throwaway account only in an isolated local browser test database."""

import os


def sign_in(page):
    page.locator("#desk").or_(page.get_by_label("Username", exact=True)).first.wait_for()
    if page.locator("#desk").count():
        return
    page.get_by_label("Username", exact=True).fill("browser-test")
    page.get_by_label("Password", exact=True).fill(os.environ["DESK_TEST_PASSWORD"])
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.locator("#desk").wait_for()


if __name__ == "__main__":
    from rooming import store

    if not os.getenv("DESK_DB") or store.entries("SELECT 1 FROM users LIMIT 1"):
        raise SystemExit("Set DESK_DB to a fresh test database.")
    store.account("browser-test", "Administrator", os.environ["DESK_TEST_PASSWORD"])
