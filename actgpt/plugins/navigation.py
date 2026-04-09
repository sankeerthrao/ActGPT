"""Navigation plugin — page navigation and scrolling actions.

Provides actions for URL navigation, browser history traversal,
page refresh, scrolling, and basic page information retrieval.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from actgpt.plugins.base import Plugin, action

if TYPE_CHECKING:
    from actgpt.core.browser import BrowserEnv

logger = logging.getLogger(__name__)


class NavigationPlugin(Plugin):
    """Plugin for browser navigation and page interaction."""

    @property
    def name(self) -> str:
        return "navigation"

    @property
    def description(self) -> str:
        return "Navigate pages, traverse history, scroll, and inspect page info."

    @action(
        name="goto",
        description="Navigate the browser to the specified URL.",
        example='goto(env, "https://example.com")',
    )
    def goto(self, env: BrowserEnv, url: str) -> None:
        """Navigate the browser to *url*.

        The ``BrowserEnv.get`` method automatically prepends ``https://`` if
        no protocol is specified.
        """
        logger.info("NavigationPlugin: navigating to %s", url)
        env.get(url)

    @action(
        name="go_back",
        description="Go back one step in browser history.",
        example="go_back(env)",
    )
    def go_back(self, env: BrowserEnv) -> None:
        """Navigate back in the browser history."""
        logger.info("NavigationPlugin: going back")
        env.go_back()

    @action(
        name="go_forward",
        description="Go forward one step in browser history.",
        example="go_forward(env)",
    )
    def go_forward(self, env: BrowserEnv) -> None:
        """Navigate forward in the browser history."""
        logger.info("NavigationPlugin: going forward")
        env.go_forward()

    @action(
        name="refresh_page",
        description="Refresh the current page.",
        example="refresh_page(env)",
    )
    def refresh_page(self, env: BrowserEnv) -> None:
        """Refresh (reload) the current page."""
        logger.info("NavigationPlugin: refreshing page")
        env.refresh()

    @action(
        name="scroll_down",
        description="Scroll the page downward by a pixel amount.",
        example="scroll_down(env, 500)",
    )
    def scroll_down(self, env: BrowserEnv, amount: int = 500) -> None:
        """Scroll the page down by *amount* pixels."""
        logger.info("NavigationPlugin: scrolling down %d px", amount)
        env.scroll_page(direction="down", amount=amount)

    @action(
        name="scroll_up",
        description="Scroll the page upward by a pixel amount.",
        example="scroll_up(env, 500)",
    )
    def scroll_up(self, env: BrowserEnv, amount: int = 500) -> None:
        """Scroll the page up by *amount* pixels."""
        logger.info("NavigationPlugin: scrolling up %d px", amount)
        env.scroll_page(direction="up", amount=amount)

    @action(
        name="get_page_info",
        description="Return a dict with the current page title, URL, and element count.",
        example="get_page_info(env)",
    )
    def get_page_info(self, env: BrowserEnv) -> dict[str, Any]:
        """Collect basic information about the current page.

        Returns:
            A dict with keys ``title``, ``url``, and ``element_count``.
        """
        from selenium.common.exceptions import NoSuchElementException
        from selenium.webdriver.common.by import By

        title = env.get_title()
        url = env.get_current_url()

        try:
            elements = env.find_elements(By.XPATH, "//*")
            element_count = len(elements)
        except NoSuchElementException:
            element_count = 0

        info: dict[str, Any] = {
            "title": title,
            "url": url,
            "element_count": element_count,
        }
        logger.info("NavigationPlugin: page info — %s", info)
        return info
