"""End-to-end checks of the two portals, as a requester and as a technician."""
import re

import pytest
from playwright.sync_api import expect

from tests.e2e.conftest import SKIP_DEMO_NOTICE

pytestmark = pytest.mark.e2e


def start_chat(page, base_url, text):
    page.goto(base_url + "/")
    page.fill("#input", text)
    page.keyboard.press("Enter")
    expect(page.locator(".msg.ai").first).to_be_visible()


def open_ticket(page, base_url, text):
    page.goto(base_url + "/tickets#dashboard")
    page.locator("#ticket-rows tr[data-id]", has_text=text).first.click()
    expect(page.locator("#drawer")).to_be_visible()


def test_polling_never_redraws_unchanged_rows(page, base_url):
    """Runs first, while only the example tickets exist, so nothing legitimately changes."""
    page.add_init_script("localStorage.setItem('mm_visitor_id', 'seed-demo-browser')")  # the sample tickets' browser
    page.goto(base_url + "/tickets#dashboard")
    expect(page.locator("#ticket-rows tr[data-id]").first).to_be_visible()
    page.evaluate("document.querySelectorAll('#ticket-rows tr').forEach(r => r.dataset.marker = '1')")
    page.wait_for_timeout(9000)  # two dashboard polls
    assert page.evaluate("[...document.querySelectorAll('#ticket-rows tr')].every(r => r.dataset.marker === '1')")


def test_requester_escalates_and_ai_confirms_handoff(page, base_url):
    start_chat(page, base_url, "Outlook crashes every time I open it")
    page.click("#btn-escalate")
    expect(page.locator(".msg.requester", has_text="I'd like to talk to an IT technician.")).to_be_visible()
    expect(page.locator(".msg.ai").last).to_contain_text("technician has been notified")
    expect(page.locator(".msg.pending")).to_have_count(0)


def test_writing_in_a_closed_ticket_starts_a_new_one(page, base_url):
    start_chat(page, base_url, "Excel freezes when I save a large file")
    first_code = page.inner_text("#ticket-code")
    page.click("#btn-resolved")
    browser_id = page.evaluate("localStorage.getItem('mm_visitor_id')")
    ticket_id = page.evaluate("([code, id]) => fetch('/api/tickets', {headers: {'X-Visitor-Id': id}})"
                              ".then(r => r.json()).then(all => all.find(t => t.code === code).id)",
                              [first_code, browser_id])
    page.request.patch(f"{base_url}/api/tickets/{ticket_id}", data={"status": "Closed"},
                       headers={"X-Visitor-Id": browser_id})
    expect(page.locator("#input")).to_have_attribute("placeholder", re.compile("create a new ticket"))
    page.fill("#input", "Now Word freezes too")
    page.keyboard.press("Enter")
    expect(page.locator("#ticket-code")).not_to_have_text(first_code)


def test_technician_claims_ticks_a_step_and_edits_details(page, base_url):
    start_chat(page, base_url, "My VPN drops on Windows 11 with error 809 on my Dell Latitude 5440")
    open_ticket(page, base_url, "error 809")
    details = page.locator('[data-panel="details"]')
    expect(details).to_contain_text("Windows 11")  # filled in by the AI from the chat
    page.click("#a-claim")
    expect(page.locator("#d-badges")).to_contain_text("In Progress")

    tried = page.locator('[data-step][data-mark="tried"]').first
    tried.check()
    expect(tried).to_be_checked()
    expect(page.locator('[data-panel="history"] [data-content]')).not_to_contain_text("Step")

    details.locator('[data-action="edit-details"]').click()
    page.fill("#e-device", "Dell Latitude 7440")
    page.click('[data-details-form] button[type="submit"]')
    expect(details).to_contain_text("Dell Latitude 7440")
    expect(details.locator("[data-badge]")).to_contain_text("edited by a technician")


def test_closed_tickets_move_to_the_archive(page, base_url):
    start_chat(page, base_url, "The printer on floor 3 is jammed")
    open_ticket(page, base_url, "printer on floor 3")
    resolution = page.locator('[data-panel="resolution"]')
    if "collapsed" in (resolution.get_attribute("class") or ""):
        resolution.locator(".panel-head").click()
    page.fill("#resolution-text", "Cleared the paper jam.")
    page.click("#a-resolve")
    page.click("#a-close")
    page.click("#d-close")
    expect(page.locator("#ticket-rows", has_text="printer on floor 3")).to_have_count(0)
    page.click('[data-view-link="archived"]')
    expect(page.locator("#archived-rows")).to_contain_text("Cleared the paper jam.")


def test_typing_indicator_sits_inside_the_conversation(page, browser, base_url):
    start_chat(page, base_url, "Teams says my microphone is not detected")
    technician = browser.new_page()
    technician.add_init_script(SKIP_DEMO_NOTICE)
    same_browser = page.evaluate("localStorage.getItem('mm_visitor_id')")  # each browser sees only its own tickets
    technician.add_init_script(f"localStorage.setItem('mm_visitor_id', '{same_browser}')")
    open_ticket(technician, base_url, "microphone is not detected")
    page.locator("#input").press_sequentially("still broken", delay=50)
    expect(technician.locator("#d-transcript #d-typing")).to_contain_text("is typing", timeout=10_000)
    technician.close()


@pytest.mark.parametrize("path", ["/", "/tickets#dashboard", "/tickets#archived"])
def test_phone_layout_has_no_sideways_scrolling(phone, base_url, path):
    phone.goto(base_url + path)
    phone.wait_for_timeout(800)
    assert phone.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    phone.tap("#menu-btn")
    expect(phone.locator(".sidebar")).to_be_in_viewport()


def test_technician_portal_explains_demo_access_once(browser, base_url):
    context = browser.new_context(viewport={"width": 1400, "height": 900})
    page = context.new_page()
    page.goto(base_url + "/tickets#archived")
    notice = page.locator("#demo-notice")
    expect(notice).to_be_visible()
    expect(notice).to_contain_text("restricted to IT staff")
    page.get_by_role("button", name="Continue to portal").click()
    expect(notice).to_be_hidden()
    page.goto(base_url + "/tickets#dashboard")
    page.wait_for_timeout(500)
    expect(notice).to_be_hidden()  # remembered: shown only on the first visit
    context.close()
