"""Search plugin — common search engine interactions.

Provides actions for performing searches on Google and Wikipedia,
and extracting visible search results from the page.
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement

from actgpt.plugins.base import Plugin, action

if TYPE_CHECKING:
    from actgpt.core.browser import BrowserEnv

logger = logging.getLogger(__name__)


class SearchPlugin(Plugin):
    """Plugin for searching the web via popular search engines."""

    @property
    def name(self) -> str:
        return "search"

    @property
    def description(self) -> str:
        return "Perform searches on Google and Wikipedia, and extract results."

    # ------------------------------------------------------------------
    # Google
    # ------------------------------------------------------------------

    @action(
        name="google_search",
        description="Navigate to Google and search for the given query.",
        example='google_search(env, "Python tutorials")',
    )
    def google_search(self, env: BrowserEnv, query: str) -> None:
        """Open Google, locate the search box, type *query*, and press Enter."""
        logger.info("SearchPlugin: Google search for '%s'", query)
        env.get("https://www.google.com")

        try:
            search_box = self._find_search_box(
                env,
                xpaths=[
                    "//textarea[@name='q']",
                    "//input[@name='q']",
                ],
            )
            if search_box is None:
                logger.warning("SearchPlugin: Google search box not found")
                return

            env.click(search_box)
            env.send_keys(query)
            env.send_keys(env.Keys.ENTER)
            time.sleep(2)
            logger.info("SearchPlugin: Google search submitted")
        except NoSuchElementException:
            logger.warning("SearchPlugin: failed to interact with Google search box")

    # ------------------------------------------------------------------
    # Wikipedia
    # ------------------------------------------------------------------

    @action(
        name="wikipedia_search",
        description="Navigate to Wikipedia and search for the given query.",
        example='wikipedia_search(env, "Artificial intelligence")',
    )
    def wikipedia_search(self, env: BrowserEnv, query: str) -> None:
        """Open Wikipedia, locate the search box, type *query*, and press Enter."""
        logger.info("SearchPlugin: Wikipedia search for '%s'", query)
        env.get("https://en.wikipedia.org")

        try:
            search_box = self._find_search_box(
                env,
                xpaths=[
                    "//input[@name='search']",
                    "//input[@id='searchInput']",
                ],
            )
            if search_box is None:
                logger.warning("SearchPlugin: Wikipedia search box not found")
                return

            env.click(search_box)
            env.send_keys(query)
            env.send_keys(env.Keys.ENTER)
            time.sleep(2)
            logger.info("SearchPlugin: Wikipedia search submitted")
        except NoSuchElementException:
            logger.warning("SearchPlugin: failed to interact with Wikipedia search box")

    # ------------------------------------------------------------------
    # Result extraction
    # ------------------------------------------------------------------

    @action(
        name="extract_search_results",
        description="Extract visible text-based search results from the current page.",
        example="extract_search_results(env, max_results=5)",
    )
    def extract_search_results(
        self,
        env: BrowserEnv,
        max_results: int = 5,
    ) -> list[dict[str, Any]]:
        """Parse visible search result entries from the current page.

        Looks for common result patterns (headings inside links) and falls
        back to generic visible-text extraction when structured results
        are not found.

        Returns:
            A list of dicts, each with ``title``, ``url``, and ``snippet`` keys.
        """
        results: list[dict[str, Any]] = []

        # Strategy 1: Google-style results — <a> tags containing <h3>
        try:
            headings = env.find_elements(By.XPATH, "//a//h3")
            for heading in headings:
                if len(results) >= max_results:
                    break
                try:
                    if not heading.is_displayed():
                        continue
                    # Walk up to the parent <a> to get the href
                    parent_link = heading.find_element(By.XPATH, "./ancestor::a")
                    href = parent_link.get_attribute("href") or ""
                    title = heading.text.strip()
                    if title:
                        results.append({
                            "title": title,
                            "url": href,
                            "snippet": "",
                        })
                except (NoSuchElementException, Exception):  # noqa: BLE001
                    continue
        except NoSuchElementException:
            pass

        # Strategy 2: Wikipedia-style results — .mw-search-result
        if not results:
            try:
                items = env.find_elements(
                    By.XPATH,
                    "//*[contains(@class, 'mw-search-result') or contains(@class, 'searchresult')]",
                )
                for item in items:
                    if len(results) >= max_results:
                        break
                    try:
                        if not item.is_displayed():
                            continue
                        link = item.find_element(By.TAG_NAME, "a")
                        href = link.get_attribute("href") or ""
                        title = link.text.strip()
                        snippet = item.text.strip()
                        if title:
                            results.append({
                                "title": title,
                                "url": href,
                                "snippet": snippet,
                            })
                    except (NoSuchElementException, Exception):  # noqa: BLE001
                        continue
            except NoSuchElementException:
                pass

        # Strategy 3: fallback — grab visible link text
        if not results:
            try:
                links = env.find_elements(By.TAG_NAME, "a")
                for link in links:
                    if len(results) >= max_results:
                        break
                    try:
                        if not link.is_displayed():
                            continue
                        text = link.text.strip()
                        href = link.get_attribute("href") or ""
                        if text and href.startswith("http"):
                            results.append({
                                "title": text,
                                "url": href,
                                "snippet": "",
                            })
                    except (NoSuchElementException, Exception):  # noqa: BLE001
                        continue
            except NoSuchElementException:
                pass

        logger.info("SearchPlugin: extracted %d results", len(results))
        return results

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _find_search_box(
        env: BrowserEnv,
        xpaths: list[str],
    ) -> WebElement | None:
        """Try multiple XPaths to locate a visible search input."""
        for xpath in xpaths:
            try:
                element = env.wait_for_element(xpath, timeout=5.0, condition="visible")
                if element.is_displayed():
                    return element
            except (NoSuchElementException, Exception):  # noqa: BLE001
                continue
        return None
