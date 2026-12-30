"""Check the generated demo locally or on the published project site."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    url = os.getenv("PAGES_URL") or Path("_site/index.html").resolve().as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
        for width in (1360, 390, 320):
            page = browser.new_page(viewport={"width": width, "height": 950})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            response = page.goto(url)
            assert response is None or response.ok
            page.get_by_text("Maya Noor", exact=True).last.wait_for()
            if os.getenv("DESK_SHOTS"):
                page.screenshot(path=f"_site-{width}.png", full_page=True)

            def fit():
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

            fit()
            page.get_by_text("Request correction", exact=True).click()
            page.get_by_text("Check revised return", exact=False).click()
            assert "Leila Abbas" in page.locator("article").inner_text()
            page.get_by_text("Maya Noor", exact=False).first.click()
            page.get_by_text("Confirm stay", exact=True).click()
            page.get_by_text("Undo decision").click()
            page.get_by_text("Model lab", exact=True).click()
            page.get_by_text("Ambiguous", exact=True).first.click()
            assert "Withheld" in page.locator("article").inner_text()
            fit()
            page.locator("#reset").click()
            assert not errors, errors
            print(width, "passed")
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
