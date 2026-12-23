"""Exercise the live side-view pipeline with the app's own illustrated movement cycles."""

import os

from playwright.sync_api import expect, sync_playwright

from local_server import isolated_server
from dropdown import choose_option


def prepare_video(page):
    # Capture the current preview as a sequence of unannotated poses.
    page.evaluate("window.poses = []")
    for t in (0, 1450, 1700, 1900, 2100, 2300, 2500, 2750, 3000):
        page.locator(".motion-controls input").fill(str(t))
        page.locator(".motion-screen svg.figure").evaluate("""async svg => {
            const copy = svg.cloneNode(true)
            copy.setAttribute('width','420')
            copy.setAttribute('height','420')
            copy.querySelectorAll('g[stroke="#78ffdc"]').forEach(n=>n.remove())
            const image = new Image()
            image.src = 'data:image/svg+xml,' + encodeURIComponent(new XMLSerializer().serializeToString(copy))
            await image.decode()
            window.poses.push(image)
        }""")
    page.evaluate("""() => {
        navigator.mediaDevices.getUserMedia = async () => {
            const canvas = document.createElement('canvas')
            canvas.width = 800
            canvas.height = 450
            const ctx = canvas.getContext('2d')
            window.positionIndex = 0
            const paint = () => {
                ctx.fillStyle = "#eeeae5"
                ctx.fillRect(0,0,800,450)
                ctx.drawImage(window.poses[window.positionIndex],190,10)
            }
            paint()
            window.timer = setInterval(paint,33)
            return canvas.captureStream(30)
        }
    }""")


def move(page, reverse=False):
    page.evaluate(
        """async reverse => {
        for(let n=1;n<=8;n++) {
            window.positionIndex = reverse ? 8-n : n
            await new Promise(resolve=>setTimeout(resolve,125))
        }
    }""",
        reverse,
    )


with isolated_server() as url, sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.set_default_timeout(9000)
    page.goto(url + "#signup")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    page.get_by_label("Display name").fill("Profile test")
    page.get_by_label("Email address").fill("profile@example.org")
    page.locator("[name=password]").fill("test-only-credentials")
    click("Create account")
    for title in ("Seated knee extension", "Mini squat"):
        click("Exercises")
        page.locator("article").filter(has_text=title).get_by_role(
            "button", name="Select exercise"
        ).click()
        click("Exercise preview")
        prepare_video(page)
        click("Close preview")
        click("Session settings")
        expect(page.locator("[name=side]")).to_have_value("auto")
        choose_option(page, "Detection model", os.getenv("MOTIVE_MODEL", "full"))
        page.get_by_label("Repetition goal").fill("3")
        click("Apply settings")
        click("Start webcam")
        expect(page.locator(".camera-check")).to_contain_text(
            "Camera ready", timeout=70000
        )
        for count in (1, 2, 3):
            move(page)
            expect(page.locator(".cue p")).to_contain_text(
                "Target reached", timeout=6000
            )
            move(page, True)
            if count < 3:
                expect(page.locator(".live-reps")).to_contain_text(f"{count} / 3 reps")
        expect(page.locator("dialog")).to_contain_text("3 / 3")
        page.evaluate("clearInterval(window.timer)")
        click("Save session")
        expect(page.locator("tbody")).to_contain_text(title)
        print(title, "3/3 reps saved", flush=True)
    browser.close()
