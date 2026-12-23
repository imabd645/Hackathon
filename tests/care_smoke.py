"""Two independent browser accounts and a disposable Motive database."""

from playwright.sync_api import expect, sync_playwright
from local_server import isolated_server
from dropdown import choose_option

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
    click(doctor, "Progress")
    expect(doctor.get_by_role("button", name="Therapist")).to_have_count(0)
    click(doctor, "Doctor portal")
    expect(doctor.get_by_role("button", name="Care", exact=True)).to_have_count(0)
    expect(doctor.get_by_role("button", name="My care", exact=True)).to_have_count(0)
    expect(patient.get_by_role("button", name="Doctor portal")).to_have_count(0)
    expect(doctor.locator("h1")).to_have_text("Doctor portal", timeout=8000)
    doctor.get_by_label("Patient email").fill("patient@example.org")
    click(doctor, "Invite patient")
    expect(doctor.get_by_text("Awaiting acceptance")).to_be_visible()
    click(patient, "Care")
    click(patient, "Accept invitation")
    expect(patient.get_by_text("Exercise plan", exact=True)).to_be_visible()
    click(doctor, "Refresh")
    click(doctor, "View patient")
    choose_option(doctor, "Exercise", "seated", keyboard=True)
    choose_option(doctor, "Tracking side", "right")
    doctor.get_by_label("Rep goal").fill("4")
    choose_option(doctor, "Plan type", "suggest")
    doctor.get_by_label("Patient instructions").fill("Example plan instructions")
    click(doctor, "Add to plan")
    expect(doctor.locator(".care-item")).to_contain_text("Suggested")
    choose_option(doctor, "Plan type", "assigned")
    click(doctor, "Update plan")
    expect(doctor.locator(".care-item")).to_contain_text("Assigned")
    click(patient, "Refresh")
    expect(patient.locator(".care-item")).to_contain_text("Example plan instructions")
    assert patient.evaluate("document.documentElement.scrollWidth <= innerWidth")
    click(patient, "Preview Seated knee extension")
    expect(patient.locator(".motion-dialog")).to_contain_text("Right leg")
    click(patient, "Close preview")
    click(patient, "Use exercise")
    expect(patient.get_by_role("combobox", name="Live exercise")).to_contain_text(
        "Seated knee extension"
    )
    expect(patient.locator(".rep strong")).to_contain_text("0 / 4")
    click(patient, "Session settings")
    expect(patient.locator("[name=side]")).to_have_value("right")
    click(patient, "Apply settings")
    click(doctor, "Completions")
    expect(doctor.locator(".completion-feed")).to_contain_text(
        "No completed exercises yet"
    )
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
    # No reload needed. Check the exact finish instant and the local display.
    entry = doctor.locator(".completion-entry")
    expect(entry).to_have_count(1, timeout=25000)
    expect(entry).to_contain_text("patient@example.org")
    expect(entry).to_contain_text("Seated knee extension")
    expect(entry).to_contain_text("4 / 4 reps")
    expect(entry.locator("time")).to_have_attribute(
        "datetime", "2023-11-14T22:13:20.000Z"
    )
    expect(entry.locator("time")).to_contain_text(
        doctor.evaluate(
            """new Date(1700000000000).toLocaleTimeString(undefined,{hour:"numeric",minute:"2-digit",second:"2-digit"})"""
        )
    )
    choose_option(doctor, "Filter completions by patient", "patient@example.org")
    expect(entry).to_have_count(1)
    choose_option(doctor, "Filter completions by patient", "all patients")
    expect(
        doctor.get_by_role("combobox", name="Filter completions by patient")
    ).to_contain_text("All patients")
    expect(entry).to_have_count(1)
    for width in (375, 320, 1280):
        doctor.set_viewport_size({"width": width, "height": 850})
        assert doctor.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
            width
        )
    click(doctor, "View patient")
    click(doctor, "Refresh progress")
    expect(doctor.locator("tbody")).to_contain_text("4 / 4")
    expect(doctor.locator("tbody")).to_contain_text("94%")
    expect(doctor.get_by_role("button", name="Therapist")).to_have_count(0)
    expect(doctor.get_by_role("columnheader", name="Peak angle")).to_be_visible()
    expect(doctor.locator(".chart")).to_contain_text("Form score by session")
    expect(doctor.locator("tbody button")).to_have_count(0)
    doctor.set_viewport_size({"width": 375, "height": 850})
    assert doctor.evaluate("document.documentElement.scrollWidth <= innerWidth")
    click(patient, "Care")
    patient.once("dialog", lambda d: d.accept())
    click(patient, "Disconnect")
    expect(patient.locator(".care")).to_contain_text("Connect with your doctor")
    click(doctor, "Refresh progress")
    expect(doctor.locator("tbody")).to_have_count(0)
    click(doctor, "Completions")
    expect(doctor.locator(".completion-feed")).to_contain_text(
        "No completed exercises yet"
    )
    assert not errors, errors
    browser.close()
    print(
        "Doctor access, invitation, plans, session setup, progress and revocation passed"
    )
