"""Exercise Ask Motive in Chromium without sending any network requests to Gemini."""

import os
from unittest.mock import patch

import httpx

from playwright.sync_api import expect, sync_playwright

from local_server import isolated_server
from dropdown import choose_option
from backend.chat import Matches

with (
    patch.dict(os.environ, GEMINI_API_KEY=""),
    isolated_server() as url,
    sync_playwright() as pw,
):
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(6000)
    page.goto(url + "#signup")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    page.get_by_label("Display name").fill("Guide tester")
    page.get_by_label("Email address").fill("test@example.org")
    page.locator("[name=password]").fill("test-only-credentials")
    click("Create account")
    expect(page.locator(".ask-motive")).to_be_visible()
    for width in (1440, 1280, 1151, 1024, 940, 800, 721, 720, 390, 320):
        page.set_viewport_size({"width": width, "height": 740})
        assert page.evaluate("""() => {
          const rect = s=>document.querySelector(s).getBoundingClientRect()
          const nav = rect("nav"), account = rect(".account")
          return rect(".brand").right <= account.left &&
            (nav.top >= account.bottom || nav.right <= account.left) &&
            document.documentElement.scrollWidth <= window.innerWidth
        }"""), width
    click("Ask Motive")
    modal = page.locator(".assistant")
    expect(modal).to_contain_text("Offline")
    expect(modal).to_contain_text("this server has no API key")
    click("Start chat")
    expect(page.locator(".chat-intake")).to_be_visible()
    choose_option(page, "Age range", "35")
    choose_option(page, "Gender", "Woman", keyboard=True)
    page.get_by_role("checkbox").check()
    click("Start chat")
    click("Seated movements")
    expect(modal).to_contain_text("Seated knee extension")
    assert modal.evaluate("node=>node.scrollWidth<=node.clientWidth")
    click("Preview Seated knee extension")
    expect(page.locator(".motion-dialog")).to_be_visible()
    click("Close preview")
    page.get_by_label("Message", exact=True).fill("my knee hurts")
    click("Send message")
    expect(modal).to_contain_text("assess symptoms")
    click("Start over")
    expect(modal).to_contain_text("35–44")
    expect(modal).not_to_contain_text("my knee hurts")
    click("Close chat")
    page.reload()
    click("Ask Motive")
    expect(modal).to_contain_text("35–44")
    expect(modal).to_contain_text("Woman")
    expect(page.locator(".chat-intake")).to_have_count(0)
    click("Seated movements")
    click("Use exercise")
    expect(page.get_by_role("combobox", name="Live exercise")).to_contain_text(
        "Seated knee extension"
    )
    expect(modal).to_have_count(0)
    page.set_viewport_size({"width": 1280, "height": 800})
    with (
        patch.dict(os.environ, GEMINI_API_KEY="disabled-in-test"),
        patch(
            "backend.chat.suggest",
            return_value=Matches(
                message="These arms reach overhead.", exercises=["overhead"]
            ),
        ) as provider,
    ):
        click("Ask Motive")
        expect(modal).to_contain_text("Woman")
        assert modal.evaluate("node=>node.getBoundingClientRect().right===innerWidth")
        expect(modal).to_contain_text("Gemini off")
        click("Chat settings")
        expect(modal).to_contain_text("Gemini available")
        expect(page.get_by_label("Use Gemini")).not_to_be_checked()
        click("Cancel")
        click("Enable Gemini")
        expect(modal).to_contain_text("Gemini · Exercise library")
        provider.assert_not_awaited()
        click("Reaching overhead")
        expect(modal).to_contain_text("These arms reach overhead.")
        expect(modal.locator(".chat-bubble small").last).to_have_text("Gemini")
        provider.assert_awaited_once()
        click("Close chat")
        click("Ask Motive")
        expect(modal).to_contain_text("Gemini · Exercise library")
        page.get_by_label("Message", exact=True).fill("Hello")
        click("Send message")
        expect(modal).to_contain_text("Answered locally")
        provider.assert_awaited_once()
        provider.side_effect = httpx.TimeoutException("private error")
        click("Find exercises with Gemini")
        expect(modal).to_contain_text("Gemini took too long")
        expect(modal).not_to_contain_text("private error")
        assert provider.await_count == 2
        click("Chat settings")
        expect(page.get_by_label("Use Gemini")).to_be_checked()
        page.once("dialog", lambda dialog: dialog.accept())
        click("Delete preferences")
        expect(page.locator(".chat-intake")).to_be_visible()
        expect(page.get_by_role("combobox", name="Age range")).to_contain_text("Skip")
        page.keyboard.press("Escape")
        expect(modal).to_have_count(0)
    assert not errors, errors
    browser.close()
    print("Guide, mobile layout, intake, library, previews and mocked Gemini passed")
