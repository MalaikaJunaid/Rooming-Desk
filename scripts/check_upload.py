"""Run only with the UI in local mode and synthetic data."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    t = b.new_page(viewport={"width": 1024, "height": 960})
    t.set_default_timeout(20000)
    t.goto(os.getenv("DESK_TEST_URL", "http://127.0.0.1:8501"))

    def click(name):
        t.get_by_role("button", name=name, exact=True).first.click()

    try:
        for large in [False, True]:
            click("Compare files")
            src = root / "samples" / ("forum" if large else "")
            t.locator("#agency").set_input_files(src / "agency.csv")
            t.locator("#hotels").set_input_files(
                [
                    src / n
                    for n in (
                        ["creekside.xlsx", "palm.csv", "marina.xlsx"] if large else ["hotel.xlsx"]
                    )
                ]
            )
            click("Map columns")
            t.locator("#shared").check()
            t.locator("#one_room").check()
            if large:
                for f, name in [
                    ("creekside.xlsx", "Creekside Hotel"),
                    ("palm.csv", "Palm Court"),
                    ("marina.xlsx", "Marina House"),
                ]:
                    click(f)
                    t.locator("#propertyName").fill(name)
            click("Preview comparison")
            if not large:
                t.locator("#quarantine").check()
            click("Compare reservations")
            t.locator("#records").wait_for()
            assert (
                "250 agency rows" if large else "Hotel checkout is 1 night earlier"
            ) in t.locator("#desk").inner_text()
            print("Import and compare passed", large, flush=True)
            click("Reset")
            click("Reset event")
    except Exception:
        print(t.locator("#desk").inner_text()[-780:])
        raise
    finally:
        b.close()
