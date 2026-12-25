"""A runtime page beside a Session's own, which loads no page again once it is locked."""

from playwright.sync_api import Page

from reelspec.runtime import RUNTIME_PREFIX, Session


def fresh_page(session: Session) -> Page:
    """The runtime as it comes, without what a test added to `session`; close it after."""
    browser = session.page.context.browser
    assert browser is not None
    page = browser.new_page()
    page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
    return page
