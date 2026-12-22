"""Two independent browser accounts and a disposable Motive database."""

from playwright.sync_api import expect, sync_playwright
from local_server import isolated_server

with isolated_server() as url, sync_playwright() as pw:
    browser = pw.chromium.launch()
    errors = []

    def click(page, label):
        page.get_by_role("button", name=label, exact=True).click()

    def signup(name, width):
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.set_default_timeout(15000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url + "#signup")
        page.get_by_label("Display name").fill(name)
        page.get_by_label("Email address").fill(name + "@example.org")
        page.locator("[name=password]").fill("test-only-credentials")
        click(page, "Create account")
        expect(page.locator(".ask-motive")).to_be_visible()
        return page

    doctor = signup("Doctor", 1280)
    patient = signup("Patient", 375)
    click(doctor, "Admin")
    doctor.get_by_label("Doctor email").fill("doctor@example.org")
    click(doctor, "Grant access")
    expect(doctor.get_by_text("doctor@example.org", exact=True)).to_be_visible()
    click(doctor, "Care")
    expect(doctor.locator("h1")).to_have_text("Doctor portal", timeout=8000)
    doctor.get_by_label("Patient email").fill("patient@example.org")
    click(doctor, "Invite patient")
    expect(doctor.get_by_text("Awaiting acceptance")).to_be_visible()
    click(patient, "Care")
    click(patient, "Accept invitation")
    expect(patient.get_by_text("Exercise plan", exact=True)).to_be_visible()
    click(doctor, "Refresh")
    click(doctor, "View patient")
    doctor.get_by_role("combobox", name="Exercise", exact=True).select_option(
        "extension"
    )
    doctor.get_by_label("Tracking side").select_option("right")
    doctor.get_by_label("Rep goal").fill("4")
    doctor.get_by_label("Plan type").select_option("suggested")
    doctor.get_by_label("Patient instructions").fill("Example plan instructions")
    click(doctor, "Add to plan")
    expect(doctor.locator(".care-item")).to_contain_text("Suggested")
    doctor.get_by_label("Plan type").select_option("assigned")
    click(doctor, "Update plan")
    expect(doctor.locator(".care-item")).to_contain_text("Assigned")
    click(patient, "Refresh")
    expect(patient.locator(".care-item")).to_contain_text("Example plan instructions")
    assert patient.evaluate("document.documentElement.scrollWidth <= innerWidth")
    click(patient, "Preview Seated knee extension")
    expect(patient.locator(".motion-dialog")).to_contain_text("Right leg")
    click(patient, "Close preview")
    click(patient, "Use exercise")
    expect(patient.locator(".select")).to_contain_text("Seated knee extension")
    expect(patient.locator(".rep strong")).to_contain_text("0 / 4")
    click(patient, "Session settings")
    expect(patient.locator("[name=side]")).to_have_value("right")
    click(patient, "Apply settings")
    result = patient.request.post(
        url + "api/workouts",
        headers={"X-Motive": "1"},
        data=dict(
            id=1700000000000,
            idExercise="extension",
            side="right",
            model="full",
            goal=4,
            reps=4,
            form=94,
            peak=162,
            samples=72,
            seconds=18,
        ),
    )
    assert result.ok, result.text()
    click(doctor, "Refresh progress")
    expect(doctor.locator("tbody")).to_contain_text("4 / 4")
    expect(doctor.locator("tbody")).to_contain_text("94%")
    expect(doctor.locator("tbody button")).to_have_count(0)
    doctor.set_viewport_size({"width": 375, "height": 850})
    assert doctor.evaluate("document.documentElement.scrollWidth <= innerWidth")
    click(patient, "Care")
    patient.once("dialog", lambda d: d.accept())
    click(patient, "Disconnect")
    expect(patient.locator(".care")).to_contain_text("Connect with your doctor")
    click(doctor, "Refresh progress")
    expect(doctor.locator("tbody")).to_have_count(0)
    assert not errors, errors
    browser.close()
    print(
        "Doctor access, invitation, plans, session setup, progress and revocation passed"
    )
