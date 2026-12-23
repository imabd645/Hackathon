"""Build the app before running. Uses an isolated database. No physical camera access."""

from pathlib import Path
import os
from playwright.sync_api import sync_playwright, expect

from local_server import isolated_server
from dropdown import choose_option

with isolated_server() as url, sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route(
        "**/rest.png",
        lambda route: route.fulfill(path=Path(__file__).with_name("rest.png")),
    )
    page.add_init_script("""
      window.spoken = []
      Object.defineProperty(window, "speechSynthesis", {value:{
        speak: phrase => window.spoken.push(phrase.text),
        cancel: () => {}
      }})
      navigator.mediaDevices.getUserMedia = async options => {
        window.requestedCamera = options
        const canvas = document.createElement('canvas')
        canvas.width = 900
        canvas.height = location.search.includes('cropped') ? 408 : 600
        const frames = await Promise.all(['rest','raise'].map(async name => {
          const img = new Image()
          img.src = '/' + name + '.png'
          await img.decode()
          return img
        }))
        const ctx = canvas.getContext('2d')
        let current = 0
        window.draw = n => {
          current = n
          ctx.drawImage(frames[n],0,0,900,600)
          ctx.fillStyle = n ? 'red' : 'blue'
          ctx.fillRect(0,0,30,30)
        }
        draw(1)
        const timer = setInterval(() => {if (!window.stall) draw(current)}, 33)
        const stream = canvas.captureStream(30)
        const track = stream.getVideoTracks()[0]
        track.getCapabilities = () => ({ zoom: {min: 0.5, max: 3} })
        track.applyConstraints = async settings => {
          window.zoomAttempt = settings.advanced[0].zoom
          // A denied zoom adjustment must not prevent camera startup.
          throw new Error('zoom unavailable')
        }
        stream.getTracks()[0].addEventListener("ended", () => clearInterval(timer))
        return stream
      }
    """)
    page.goto(
        url + ("?cropped" if os.getenv("MOTIVE_CROPPED") else ""),
        wait_until="networkidle",
    )

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def check_sync(raised):
        frame, overlay, red, blue, angle = page.evaluate("""() => {
          const c = document.querySelector('.stage canvas')
          const svg = document.querySelector('.skeleton')
          const [r, ,b] = c.getContext('2d').getImageData(5,5,1,1).data
          return [c.dataset.frame,svg.dataset.frame,r,b,parseInt(svg.querySelector('text').textContent)]
        }""")
        assert frame and frame == overlay
        assert (red > blue) == raised and (angle > 60) == raised
        if not raised and "cropped" in page.url:
            # Each of the four visible joints has two circles. Hips and wrists
            # fall outside this camera view when the arms are at rest.
            expect(page.locator(".skeleton circle")).to_have_count(8)

    expect(page.locator("h1")).to_contain_text("Home rehab")
    click("Pose overlay")
    expect(page.locator(".skeleton")).to_have_count(0)
    click("Pose overlay")
    expect(page.locator(".skeleton")).to_have_count(1)
    page.get_by_role("link", name="Explore exercises").click()
    choose_option(page, "Exercise", "knee", keyboard=True)
    expect(page.locator(".sample-diagram")).to_contain_text("Side view")
    click("Preview Seated knee extension")
    demo = page.locator(".motion-dialog")
    expect(demo).to_contain_text("Side view · Auto")
    expect(demo.locator("[aria-current=step]")).to_contain_text(
        "Extend your knee", timeout=4500
    )
    click("Pause preview")
    click("Slow motion")
    expect(demo.locator(".speed-motion")).to_have_attribute("aria-pressed", "true")
    click("Restart preview")
    expect(demo.locator("[aria-current=step]")).to_contain_text("Sit side-on")
    page.keyboard.press("Escape")
    expect(demo).to_have_count(0)
    # The figures must change between the endpoints and return to the same pose.
    for movement in page.locator("#movement option:not([value=''])").evaluate_all(
        "items => items.map(i => i.textContent)"
    ):
        choose_option(page, "Exercise", movement)
        page.locator(".sample-diagram").click()
        positions = []
        for button in demo.locator(".motion-guide button").all():
            button.click()
            positions.append(demo.locator(".figure").inner_html())
        assert (
            len(positions) == 3
            and positions[0] != positions[1]
            and positions[0] == positions[2]
        ), movement
        click("Close preview")
    page.locator(".sample-guide button").first.click()
    expect(page.locator(".sample-guide button").first).to_have_attribute(
        "aria-pressed", "true"
    )
    page.locator("summary").first.click()
    expect(page.locator("details[open] p")).to_be_visible()
    assert not page.evaluate("window.requestedCamera")
    click("Log in")
    page.get_by_role("link", name="Motive home").click()
    click("Get started")
    page.get_by_label("Display name").fill("New account")
    page.get_by_label("Email address").fill("owner@example.org")
    page.locator("[name=password]").fill("test-only-credentials")
    click("Create account")
    page.locator(".navbar .brand").click()
    click("Use this exercise")
    live = page.get_by_role("combobox", name="Live exercise")
    expect(live).to_contain_text("Lateral arm raise")
    live.click()
    search = page.get_by_role("searchbox", name="Search Live exercise")
    search.fill("zzzzzzz")
    expect(page.get_by_text("No matches found")).to_be_visible()
    search.fill("legs front view")
    expect(page.locator(".ts-dropdown:visible .option")).to_have_count(2)
    search.press("Escape")
    expect(live).to_contain_text("Lateral arm raise")
    choose_option(page, "Live exercise", "mini squ", keyboard=True)
    expect(live).to_contain_text("Mini squat")
    click("Admin")
    click("New exercise")
    click("Lateral arm raise")
    page.get_by_label("Exercise name").fill("Custom raises")
    page.get_by_label("Min angle").fill("65")
    page.get_by_label("Max angle").fill("110")
    page.get_by_label("Rep goal").fill("3")
    page.locator("textarea").nth(1).fill(
        "Raise out to the sides for the custom exercise."
    )
    click("Add exercise")
    click("Use exercise")
    click("Exercise preview")
    expect(demo).to_contain_text("Custom raises")
    expect(demo).to_contain_text("Raise out to the sides for the custom exercise.")
    expect(demo).to_contain_text("65–110°")
    click("Close preview")
    assert not page.evaluate("window.requestedCamera")
    expect(page.locator(".rep strong")).to_contain_text("0 / 3")
    expect(page.locator(".stats")).to_contain_text("65–110°")
    click("Patient profile")
    page.get_by_label("Display name").fill("Test participant")
    click("Save profile")
    expect(page.locator(".profile")).to_contain_text("Test participant")
    click("Session settings")
    choose_option(page, "Detection model", os.getenv("MOTIVE_MODEL", "full"))
    choose_option(page, "Preferred camera", "rear")
    choose_option(page, "Preferred camera", "front")
    page.get_by_label("Repetition goal").fill("3")
    click("Apply settings")
    wide = page.get_by_role("switch", name="Full-body view")
    expect(wide).to_have_attribute("aria-checked", "true")
    wide.click()
    expect(wide).to_have_attribute("aria-checked", "false")
    wide.click()
    voice = page.get_by_role("switch", name="Spoken rep counts")
    expect(voice).to_have_attribute("aria-checked", "false")
    voice.click()
    expect(voice).to_have_attribute("aria-checked", "true")
    click("Start webcam")
    cue = page.locator(".cue p")
    expect(page.locator(".camera-check")).to_contain_text(
        "Joints visible", timeout=70000
    )
    assert page.evaluate("requestedCamera.video.resizeMode.ideal") == "none"
    assert page.evaluate("requestedCamera.video.aspectRatio.ideal") == 4 / 3
    assert page.evaluate("zoomAttempt") == 0.5
    expect(wide).to_be_disabled()
    expect(live).to_be_disabled()
    expect(page.locator(".frame-hint")).to_contain_text("move the camera")
    expect(page.locator(".timer")).to_contain_text("00:00")
    expect(page.locator(".rep strong")).to_contain_text("0 / 3")
    page.evaluate("draw(0)")
    expect(page.locator(".camera-check")).to_contain_text("Camera ready", timeout=6000)
    expect(cue).to_contain_text("Raise out", timeout=70000)
    print("Rest detected", flush=True)
    check_sync(False)
    page.evaluate("window.stall = true")
    expect(cue).to_contain_text("Waiting for fresh camera frames", timeout=4000)
    expect(page.locator(".skeleton")).to_have_count(0)
    page.evaluate("window.stall = false")
    expect(cue).to_contain_text("Raise out", timeout=6000)
    click("Pause")
    expect(page.locator(".badge")).to_contain_text("Paused")
    click("Resume")
    expect(cue).to_contain_text("Raise out", timeout=6000)
    page.evaluate("draw(1)")
    expect(cue).to_contain_text("Target reached", timeout=6000)
    page.locator(".rep-help summary").click()
    expect(page.locator(".rep-help details")).to_contain_text("Return to the start")
    page.locator(".rep-help summary").click()
    print("Raise detected", flush=True)
    check_sync(True)
    click("Pause")
    page.evaluate("draw(0)")
    click("Resume")
    expect(cue).to_contain_text("Raise out", timeout=6000)
    expect(page.locator(".rep strong")).to_contain_text("0 / 3")
    check_sync(False)
    expect(page.locator(".missed-rep")).to_contain_text("Tracking paused")
    assert page.evaluate("window.spoken") == ["Spoken counts on"]
    for rep in range(1, 4):
        page.evaluate("draw(1)")
        expect(cue).to_contain_text("Target reached", timeout=6000)
        page.evaluate("draw(0)")
        if rep < 3:
            expect(page.locator(".rep strong")).to_contain_text(
                f"{rep} / 3", timeout=6000
            )
            expect(page.locator(".live-reps")).to_contain_text(f"{rep} / 3 reps")
            expect(page.locator(".missed-rep")).to_have_count(0)
            print(f"Live counters show {rep} / 3", flush=True)
    expect(page.locator("dialog")).to_contain_text("Goal reached", timeout=6000)
    expect(page.locator("dialog")).to_contain_text("3 / 3")
    assert page.evaluate("window.spoken") == ["Spoken counts on", "1", "2", "3"]
    click("Save session")
    expect(page.locator("tbody")).to_contain_text("3 / 3")
    page.reload()
    click("Progress")
    expect(page.get_by_role("button", name="Therapist")).to_have_count(0)
    expect(page.locator(".chart")).to_contain_text("Repetitions by session")
    choose_option(page, "Filter by exercise", "mini squat")
    expect(page.get_by_text("No sessions for this exercise yet.")).to_be_visible()
    choose_option(page, "Filter by exercise", "Custom raises", keyboard=True)
    expect(page.locator("tbody")).to_contain_text("Custom raises")
    choose_option(page, "Filter by exercise", "All exercises")
    expect(page.get_by_role("columnheader", name="Peak angle")).to_have_count(0)
    with page.expect_download() as download:
        click("Export CSV")
    assert "Custom raises" in download.value.path().read_text()
    click("Admin")
    click("Archive")
    click("Progress")
    expect(page.locator("tbody")).to_contain_text("Custom raises")
    page.locator("tbody button").click()
    click("Delete session")
    expect(page.locator("main")).to_contain_text("No sessions")
    click("Exercises")
    expect(page.locator("article")).to_have_count(10)
    click("Legs")
    expect(page.locator("article")).to_have_count(4)
    for leg in ("Left", "Right"):
        title = leg + " side leg raise"
        click("Preview " + title)
        expect(demo).to_contain_text("Front view · " + leg + " leg")
        click("Close preview")
        page.locator("article").filter(has_text=title).get_by_role(
            "button", name="Select exercise"
        ).click()
        expect(page.locator(".guide")).to_contain_text(
            "straight " + leg.lower() + " leg"
        )
        click("Session settings")
        expect(page.locator("[name=side] option")).to_have_count(1)
        expect(page.locator("[name=side]")).to_have_value(leg.lower())
        click("Apply settings")
        click("Exercises")
        click("Legs")
    page.locator("article").filter(has_text="Mini squat").get_by_role(
        "button", name="Select exercise"
    ).click()
    expect(page.locator(".camera-check")).to_contain_text("either side to camera")
    expect(page.locator(".guide")).to_contain_text("either side facing the camera")
    click("Session settings")
    expect(page.locator("[name=side]")).to_have_value("auto")
    choose_option(page, "Track", "right")
    click("Apply settings")
    expect(page.locator(".camera-check")).to_contain_text("right side to camera")
    click("Session settings")
    choose_option(page, "Track", "auto")
    click("Apply settings")
    click("Exercises")
    click("Legs")
    click("Preview Seated knee extension")
    expect(demo).to_be_visible()
    click("Close preview")
    page.locator("article").filter(has_text="Seated knee extension").get_by_role(
        "button", name="Select exercise"
    ).click()
    expect(page.locator(".stats")).to_contain_text("Knee angle")
    expect(page.locator(".guide")).to_contain_text("either side facing the camera")
    click("Session settings")
    choose_option(page, "Track", "right")
    click("Apply settings")
    page.emulate_media(reduced_motion="reduce")
    click("Exercise preview")
    expect(demo).to_contain_text("Side view · Right leg")
    click("Play preview")
    click("Pause preview")
    click("Close preview")
    expect(page.locator(".guide")).to_contain_text("Right leg")
    expect(page.locator(".guide")).to_contain_text("right side facing the camera")
    click("Exercises")
    click("Arms")
    page.locator("article").filter(has_text="Elbow curl").get_by_role(
        "button", name="Select exercise"
    ).click()
    expect(live).to_contain_text("Elbow curl")
    page.evaluate(
        """() => {navigator.mediaDevices.getUserMedia = async () => {throw new DOMException('No','NotAllowedError')}}"""
    )
    click("Start webcam")
    expect(page.get_by_role("alert")).to_contain_text("permission was denied")
    click("Patient profile")
    click("Log out")
    click("Sign up")
    page.get_by_label("Display name").fill("Member")
    page.get_by_label("Email address").fill("member@example.org")
    page.locator("[name=password]").fill("test-only-credentials")
    click("Create account")
    click("Progress")
    expect(page.locator("nav")).not_to_contain_text("Admin")
    expect(page.get_by_role("button", name="Therapist")).to_have_count(0)
    expect(page.locator("main")).to_contain_text("No sessions")
    click("Patient profile")
    click("Log out")
    click("Log in")
    page.get_by_label("Email address").fill("owner@example.org")
    page.locator("[name=password]").fill("test-only-credentials")
    click("Log in")
    click("Admin")
    click("Archived")
    click("Restore")
    click("Exercises")
    click("Custom")
    expect(page.locator("article")).to_have_count(1)
    assert not errors, errors
    browser.close()
    print("Camera, model, rep, storage, progress, export, deletion and denial passed")
