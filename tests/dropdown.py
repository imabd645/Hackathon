"""Use the visible Tom Select input rather than bypassing it via the hidden field."""

from playwright.sync_api import expect


def choose_option(page, label, query, *, keyboard=False):
    combo = page.get_by_role("combobox", name=label, exact=True)
    combo.click()
    search = page.get_by_role("searchbox", name="Search " + label, exact=True)
    expect(search).to_be_focused()
    search.fill(query)
    result = page.locator(".ts-dropdown:visible .option")
    expect(result).to_have_count(1)
    if keyboard:
        search.press("Enter")
    else:
        result.click()
    expect(combo).to_have_attribute("aria-expanded", "false")
