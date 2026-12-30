"""Loopback-only UI smoke test for the lab, fictional example, imports and downloads."""

import json
import os
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from scripts.browser_login import sign_in


def check():
    url = os.getenv("DESK_TEST_URL", "http://127.0.0.1:8501")
    assert urlsplit(url).hostname == "127.0.0.1"
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
        page = browser.new_page(viewport={"width": 1440, "height": 1240})
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda e: errors.append(e))
        page.goto(url)
        sign_in(page)
        q = page.locator

        def click(name):
            page.get_by_role("button", name=name, exact=True).first.click()

        def evidence():
            with page.expect_download() as info:
                click("Export evidence")
            body = info.value.path().read_text()
            assert "said" not in body.casefold() and "PRIVATE" not in body
            return json.loads(body)

        click("Model lab")
        click("Run example")
        q(".lab-detail").wait_for()
        if os.getenv("DESK_SHOTS"):
            page.screenshot(path="assets/model-lab.png")
        click("Unsure")
        q('[data-do="labFeedback"][aria-pressed=true]').wait_for()
        data = evidence()
        assert data["demo"] and data["rows"][0]["feedback"] == "Unsure"
        click("Withheld 2")
        assert "Ambiguous" in q(".lab-detail").inner_text()
        click("Multi-part 1")
        assert "Experimental full" in q(".lab-detail").inner_text()
        click("Run again")
        page.get_by_text("Rated 1", exact=True).wait_for()
        for width in (1440, 1024, 390):
            page.set_viewport_size({"width": width, "height": 900})
            assert q(".lab").evaluate("(x)=> x.scrollWidth <= x.clientWidth+2")
        click("Home")
        if q('[data-do="upload"]').count():
            page.set_viewport_size({"width": 1360, "height": 980})
            click("Compare files")
            for key, name in (("agency", "سعيد"), ("hotels", "Said")):
                text = f"guest_name,arrival,nights,rooms,local_ref\n{name},2027-02-04,2,1,PRIVATE\n"
                q("#" + key).set_input_files(
                    dict(name=key + ".csv", mimeType="text/csv", buffer=text.encode())
                )
            click("Map columns")
            click("Preview comparison")
            click("Compare reservations")
            q("#records").wait_for()
            before = q("#records").inner_text()
            click("Model lab")
            click("Run comparison")
            q(".lab-detail").wait_for()
            current = evidence()
            assert not current["demo"] and len(current["rows"]) == 1
            assert current["rows"][0]["shadow"] == 0 and current["rows"][0]["feedback"] is None
            click("Same stay")
            q('[data-do="labFeedback"][aria-pressed=true]').wait_for()
            click("Review queue")
            assert q("#records").inner_text() == before
            click("Model lab")
            assert evidence()["rows"][0]["feedback"] == "Same stay"
            print("File comparison and isolation passed")
        assert not errors, errors
        browser.close()
        print("Model lab browser checks passed")


if __name__ == "__main__":
    check()
