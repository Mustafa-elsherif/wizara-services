"""Open the page on a phone and a desktop size, and use every control."""

import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise(page, port, width, shot=None):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: msg.type == "error" and errors.append(msg.text))
    page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
    page.wait_for_function("document.querySelector('#t-requests').textContent !== '–'")
    assert "request to HPD" in page.inner_text("#c-title")
    assert page.locator("#curve polyline").count() == 3
    page.click("#agencies button:text('DOT')")
    assert "DOT" in page.inner_text("#c-title") and page.evaluate("location.hash") == "#DOT"
    page.select_option("#kind", "Street Light Condition")
    assert page.locator("#borough option").count() >= 3
    page.select_option("#borough", "QUEENS")
    assert "half of such requests" in page.inner_text(
        "#answer"
    ) or "Over two weeks" in page.inner_text("#answer")
    assert page.locator("#agency-rows tr").count() == 14
    assert page.locator("#model-rows tr").count() == 4
    assert page.locator("#calib circle").count() == 10
    assert page.locator("#flow polyline").count() == 2
    assert page.locator("#quality li").count() == 6
    assert page.locator("#equity .bar").count() == 5
    # The photograph and the typefaces come from the site itself.
    assert page.evaluate("document.querySelector('.shot img').naturalWidth") > 0
    assert page.evaluate("document.fonts.check('700 40px PublicSans')")
    assert page.locator("#curve polygon.ci").count() == 1
    page.goto(f"http://127.0.0.1:{port}/#DPR", wait_until="networkidle")
    page.wait_for_function("document.querySelector('#c-title').textContent.includes('DPR')")
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    if shot:
        page.select_option("#kind", "HEATING")
        page.select_option("#borough", "BRONX")
        page.goto(f"http://127.0.0.1:{port}/#HPD", wait_until="networkidle")
        page.wait_for_timeout(900)
        page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        page.wait_for_timeout(300)
        page.screenshot(path=shot)
    assert not errors, errors


if __name__ == "__main__":
    handler = partial(Quiet, directory="docs")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as http:
        Thread(target=http.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None)
            for width, height in ((390, 844), (1440, 1100)):
                tab = browser.new_page(
                    viewport={"width": width, "height": height}, device_scale_factor=1.25
                )
                shot = os.getenv("CAPTURE") and width > 1000 and "/tmp/wizara-services-screen.png"
                exercise(tab, http.server_port, width, shot)
                print("passed", width)
                tab.close()
            browser.close()
        http.shutdown()
