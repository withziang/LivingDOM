"""Run against an already running local demo with Playwright and Chromium."""
from playwright.sync_api import sync_playwright

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    for width, height in [(1440, 900), (390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8000")
        assert not page.locator("iframe").count()
        page.get_by_text("Play", exact=True).click()
        page.get_by_text("Move across", exact=False).wait_for(timeout=5000)
        frame = page.frame_locator("iframe")
        canvas = frame.locator("canvas")
        assert canvas.evaluate("c => c.getContext('2d').getImageData(5,5,1,1).data[3]") == 255
        canvas.hover()
        page.set_viewport_size({"width":width-20, "height":height})
        page.get_by_text("Stop", exact=True).click()
        assert not page.locator("iframe").count()
        assert not errors, errors
        page.close()
    browser.close()
    print("Desktop and mobile playback passed")
