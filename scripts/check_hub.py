"""Opt-in browser QA of the local replay or the official Mews shared demo."""

import argparse
import os
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from openpyxl import load_workbook
from playwright.sync_api import sync_playwright

from scripts.browser_login import sign_in


def check(page, url, live=False, locked=False):
    assert urlsplit(url).hostname == "127.0.0.1"
    page.set_default_timeout(180000 if live else 15000)
    page.goto(url)
    sign_in(page)
    q = page.locator

    def click(key):
        q(f"[data-do={key}]").first.click()

    def wait(selector):
        page.locator(selector).first.or_(page.locator(".danger")).first.wait_for()
        if q(".danger").count():
            raise RuntimeError(q(".danger").first.inner_text())
        q(selector).first.wait_for()

    def fit():
        assert q("#desk").evaluate("(e)=>e.scrollWidth<=e.clientWidth+2")

    click("integrations")
    if not live and not locked:
        if os.getenv("DESK_SHOTS"):
            page.screenshot(path="assets/integrations.png")
        q("[data-code=apaleo]").click()
        assert "Apaleo Developer API" in q("#desk").inner_text()
        q("[data-code=replay]").click()
    if locked:
        assert q("[data-code=mews-gross]").is_disabled()
    click("hubConnect")
    wait("#hubStart")
    print("property ready", live, locked, flush=True)
    click("hubFetch")
    wait("[data-do=hubPractice]")
    print("preview", q(".hubtable tbody tr").count(), flush=True)
    fit()
    if not live:
        q("#hubEnd").fill("2027-01-13")
        assert not q("[data-do=hubPractice]").is_visible()
        q("#hubEnd").fill("2027-01-12")
        assert q("[data-do=hubPractice]").is_visible()
        page.set_viewport_size(dict(width=390, height=940))
        fit()
        page.set_viewport_size(dict(width=1440, height=940))
        if os.getenv("DESK_SHOTS"):
            page.screenshot(path="assets/replay.png")
    with TemporaryDirectory() as folder:

        def download(key, name):
            with page.expect_download() as result:
                click(key)
            path = Path(folder) / name
            result.value.save_as(path)
            return path

        if locked:
            assert not q("input[type=file]").count()
            click("hubPractice")
        else:
            agency = download("practiceBook", "practice.xlsx")
            assert load_workbook(agency).active.max_row > 1
            page.locator(".hubcall summary").click()
            q("#hubFile").set_input_files(agency)
            q("#testOnly").check()
            click("hubCustom")
            wait("#event")
            if os.getenv("DESK_SHOTS") and not live:
                page.screenshot(path="assets/mapping.png")
            if q("#uncertain").count():
                q("#uncertain").check()
            click("validate")
            wait("[data-do=apply]")
            if q("#quarantine").count():
                q("#quarantine").check()
            click("apply")
        wait("#records")
        print("review loaded", flush=True)
        if not live:
            if os.getenv("DESK_SHOTS"):
                page.screenshot(path="assets/discrepancy.png")
            q("[data-do=decide][data-value='Confirm link']").click()
            q("#reason").fill("Practice only")
            q("[data-value='Correction requested']").first.click()
            page.get_by_text("Issue · Correction requested", exact=True).wait_for()
        click("pms")
        assert not q("[data-do=pmsSend]").count()
        click("hubRefresh")
        wait("#switch")
        if not live:
            assert "100.0%" in q("#desk").inner_text()
        revision = load_workbook(download("downloadRevision", "revision.xlsx"))
        assert revision["Revision Review"].max_row > 1
        assert revision["Summary"]["A2"].value == "Synthetic practice"
        if not live and os.getenv("DESK_SHOTS"):
            page.screenshot(path="assets/revision.png")
        print("refresh comparison passed", flush=True)
        q("#switch").check()
        click("promote")
        wait("#records")
        click("export")
        handover = download("workbook", "handover.xlsx")
        sheet = load_workbook(handover)["Executive Summary"]
        assert sheet.max_row > 5 and sheet["A2"].value == "Synthetic practice"
        if not live and not locked and os.getenv("DESK_SHOTS"):
            copyfile(handover, "assets/synthetic-handover.xlsx")
        print("handover passed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mews",
        action="store_true",
        help="Read the official Mews demo with synthetic agency data.",
    )
    args = parser.parse_args()
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
        for locked in [False] if args.mews else [True, False]:
            t = b.new_page(viewport=dict(width=1440, height=940))
            t.on("pageerror", lambda e: errors.append(type(e).__name__))
            try:
                check(
                    t,
                    os.getenv("DESK_LOCKED_URL", "http://127.0.0.1:8514")
                    if locked
                    else os.getenv("DESK_TEST_URL", "http://127.0.0.1:8501"),
                    args.mews,
                    locked,
                )
            except Exception:
                if not args.mews:
                    print(t.locator("#desk").inner_text()[-550:])
                raise
            finally:
                t.close()
        b.close()
        assert not errors, errors


if __name__ == "__main__":
    main()
