"""Run with the built app served on port 8000. No physical camera access."""

from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route(
        "**/rest.png",
        lambda route: route.fulfill(path=Path(__file__).with_name("rest.png")),
    )
    page.add_init_script("""
      navigator.mediaDevices.getUserMedia = async () => {
        const canvas = document.createElement('canvas')
        canvas.width = 900
        canvas.height = 600
        const frames = await Promise.all(['rest','raise'].map(async name => {
          const img = new Image()
          img.src = '/' + name + '.png'
          await img.decode()
          return img
        }))
        window.draw = n => canvas.getContext('2d').drawImage(frames[n],0,0,900,600)
        draw(0)
        return canvas.captureStream(15)
      }
    """)
    page.goto("http://127.0.0.1:8000/", wait_until="networkidle")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    click("Patient profile")
    page.get_by_label("Display name").fill("Test participant")
    click("Save profile")
    expect(page.locator(".profile")).to_contain_text("Test participant")
    click("Session settings")
    page.get_by_label("Repetition goal").fill("1")
    click("Apply settings")
    click("Start webcam")
    cue = page.locator(".cue p")
    expect(cue).to_contain_text("Raise out", timeout=70000)
    print("Rest detected", flush=True)
    click("Pause")
    expect(page.locator(".badge")).to_contain_text("Paused")
    click("Resume")
    expect(cue).to_contain_text("Raise out", timeout=6000)
    page.evaluate("draw(1)")
    expect(cue).to_contain_text("Target reached", timeout=6000)
    print("Raise detected", flush=True)
    page.evaluate("draw(0)")
    expect(page.locator("dialog")).to_contain_text("Goal reached", timeout=6000)
    click("Save session")
    expect(page.locator("tbody")).to_contain_text("1 / 1")
    page.reload()
    click("Progress")
    click("Therapist")
    expect(page.locator("th").get_by_text("Peak angle")).to_be_visible()
    with page.expect_download() as download:
        click("Export CSV")
    assert "Lateral arm raise" in download.value.path().read_text()
    page.locator("tbody button").click()
    click("Delete session")
    expect(page.locator("main")).to_contain_text("No sessions")
    click("Exercises")
    page.get_by_role("button", name="Select exercise").last.click()
    expect(page.locator(".select")).to_contain_text("Elbow curl")
    page.evaluate(
        """() => {navigator.mediaDevices.getUserMedia = async () => {throw new DOMException('No','NotAllowedError')}}"""
    )
    click("Start webcam")
    expect(page.get_by_role("alert")).to_contain_text("permission was denied")
    assert not errors, errors
    browser.close()
    print(
        "Camera, model, rep, storage, therapist view, export, deletion and denial passed"
    )
