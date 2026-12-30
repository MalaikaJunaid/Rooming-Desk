"""Local QA against an isolated loopback UI. No hotel calls."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright

from scripts.browser_login import sign_in


def check():
    url = os.environ.get("DESK_TEST_URL", "http://127.0.0.1:8501")
    restricted = os.environ.get("DESK_LOCKED_URL", "http://127.0.0.1:8514")
    assert all(urlsplit(u).hostname == "127.0.0.1" for u in (url, restricted))
    errors = []
    with sync_playwright() as p, TemporaryDirectory() as folder:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME_PATH"))

        def visit(u=url, width=1440):
            page = browser.new_page(viewport=dict(width=width, height=940))
            page.set_default_timeout(12000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(u)
            sign_in(page)
            page.locator("#desk h1").wait_for()
            return page

        t = visit()
        q = t.locator

        def click(k):
            q(f'[data-do="{k}"]').first.click()

        def decision(action):
            q(f'[data-value="{action}"][data-do=decide]').click()

        def download(k, name):
            with t.expect_download() as result:
                click(k)
            path = Path(folder) / name
            result.value.save_as(path)
            return path

        def file(n):
            data = f"guest_name,arrival,nights,shared_ref\nAlpha,2027-01-01,{n},001\nBeta,2027-01-01,2,002\n"
            return dict(name="list.csv", mimeType="text/csv", buffer=data.encode())

        def fit():
            assert q("#desk").evaluate("(e)=>e.scrollWidth<=e.clientWidth+2")

        try:
            fit()
            click("help")
            for _ in range(6):
                click("guideNext")
            click("dismiss")
            t.set_viewport_size(dict(width=390, height=940))
            click("multi")
            click("reset")
            q("[data-do=multi]").wait_for()
            t.set_viewport_size(dict(width=1440, height=940))
            locked = visit(restricted)
            assert not locked.locator("input").count()
            assert "disabled" in locked.locator("#desk").inner_text()
            locked.close()
            if os.getenv("DESK_SHOTS"):
                for width, label in [(1440, "welcome"), (390, "phone"), (1024, "tablet")]:
                    t.set_viewport_size(dict(width=width, height=940))
                    fit()
                    t.screenshot(path=f"assets/{label}.png", full_page=True)
                t.set_viewport_size(dict(width=1440, height=940))
            click("upload")
            if os.getenv("DESK_SHOTS"):
                t.screenshot(path="assets/import.png", full_page=True)
            q("#agency").set_input_files(file(2))
            q("#hotels").set_input_files(file(1))
            click("read")
            q("#shared").check()
            preset = download("preset", "profile.json")
            q("#shared").uncheck()
            q("#presetFile").set_input_files(preset)
            expect(q("#shared")).to_be_checked()
            click("validate")
            click("apply")
            q("#records").wait_for()
            fit()
            print("import and preset passed", flush=True)
            click("openStrong")
            assert q(".batchlist .line").count() == 2
            click("doConfirmStrong")
            expect(q("[data-do=openStrong]")).to_have_count(0)
            click("undo")
            q("[data-do=openStrong]").wait_for()
            t.keyboard.press("j")
            expect(q(".current")).to_have_attribute("aria-label", "Beta")
            t.keyboard.press("k")
            expect(q(".current")).to_have_attribute("aria-label", "Alpha")
            decision("Confirm link")
            q("#reason").fill("Recheck")
            q("summary").filter(has_text="Unlink this").click()
            decision("Unlink")
            decision("Reject")
            q("summary").filter(has_text="Rejected candidates").click()
            if not q("#reason").is_visible():
                q("summary").filter(has_text="Add a note").click()
            q("#reason").fill("Reinstated")
            click("restorePair")
            decision("Confirm link")
            q("#reason").fill("Check stay")
            decision("Correction requested")
            t.get_by_text("Issue · Correction requested", exact=True).wait_for()
            print("batch, keyboard and review passed", flush=True)
            for width in (1024, 390):
                t.set_viewport_size(dict(width=width, height=900))
                if q("[data-do=backList]").is_visible():
                    click("backList")
                q("button.entry").first.click()
                fit()
                if width == 390:
                    click("backList")
            t.set_viewport_size(dict(width=1440, height=940))
            q("#role").select_option("Finance")
            assert "Charge review" in q("#desk").inner_text()
            q("#role").select_option("Supervisor")
            click("summary")
            assert "Critical discrepancies" in q("#desk").inner_text()
            click("pms")
            assert "Hotel connection" in q("#desk").inner_text()
            click("export")
            path = download("workbook", "export.xlsx")
            assert load_workbook(path)["Audit"].max_row >= 8
            saved = download("saveCheckpoint", "checkpoint.json")
            other = visit()
            assert "Alpha" not in other.locator("#desk").inner_text()
            other.get_by_text("Saved events and activity", exact=False).first.click()
            other.get_by_role("button", name="Open saved event", exact=True).click()
            other.locator("#records").wait_for()
            assert "Alpha" in other.locator("#desk").inner_text()
            if not other.get_by_role("button", name="Sign out").is_visible():
                other.get_by_text("Saved events and activity", exact=False).first.click()
            other.get_by_role("button", name="Sign out", exact=True).click()
            other.get_by_label("Username", exact=True).wait_for()
            assert not other.locator("#desk").count()
            other.close()
            click("reset")
            click("confirmReset")
            q("[data-do=upload]").first.wait_for()
            assert "Alpha" not in q("#desk").inner_text()
            click("resume")
            q("#checkpointFile").set_input_files(saved)
            click("resumeCheckpoint")
            q("#records").wait_for()
            click("revision")
            q("#revisionFile").set_input_files(file(2))
            click("uploadRevision")
            click("compareRevision")
            q("#switch").check()
            assert "100.0%" in q("#desk").inner_text()
            assert (
                load_workbook(download("downloadRevision", "revision.xlsx"))[
                    "Revision Review"
                ].max_row
                == 3
            )
            expect(q("#switch")).not_to_be_checked()
            q("#switch").check()
            click("promote")
            q("#records").wait_for()
            click("history")
            assert "Revision opened" in q("#desk").inner_text()
            click("reset")
            click("confirmReset")
            q("[data-do=upload]").first.wait_for()
            click("upload")

            def same_name(count):
                return dict(
                    name="collision.csv",
                    mimeType="text/csv",
                    buffer=b"guest_name,arrival,nights,room_type\n"
                    + b"Sam Ali,2027-01-13,2,STD\n" * count,
                )

            q("#agency").set_input_files(same_name(2))
            q("#hotels").set_input_files(same_name(1))
            click("read")
            click("validate")
            click("apply")
            q("#records").wait_for()
            assert q("button.entry").count() == 3
            assert "Competing candidates" in q("#desk").inner_text()
            assert not q("[data-do=openStrong]").count()
            if os.getenv("DESK_SHOTS"):
                t.screenshot(path="assets/ambiguity.png", full_page=True)
            print("duplicate-name abstention passed", flush=True)
            assert not errors, errors
            print("mobile, isolation, export, reset, resume, revision passed", flush=True)
        except Exception:
            print(q("#desk").inner_text()[-550:], errors)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    check()
