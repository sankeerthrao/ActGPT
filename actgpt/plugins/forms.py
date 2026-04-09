"""Forms plugin — form element discovery and interaction.

Provides actions for locating text fields, filling in values,
submitting forms, selecting dropdown options, and toggling checkboxes.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import Select

from actgpt.plugins.base import Plugin, action

if TYPE_CHECKING:
    from actgpt.core.browser import BrowserEnv

logger = logging.getLogger(__name__)


class FormsPlugin(Plugin):
    """Plugin for interacting with web forms and input elements."""

    @property
    def name(self) -> str:
        return "forms"

    @property
    def description(self) -> str:
        return "Find and interact with form fields, dropdowns, and checkboxes."

    @action(
        name="find_textbox",
        description="Find a visible text input or textarea, optionally near the given text label.",
        example='find_textbox(env, near_text="Email")',
    )
    def find_textbox(
        self,
        env: BrowserEnv,
        near_text: str = "",
    ) -> WebElement | None:
        """Locate a visible text input on the page.

        If *near_text* is provided the method first finds an element
        containing that text and then looks for a textbox nearby using
        ``BrowserEnv.find_nearest_textbox``.  Otherwise it returns the
        first visible ``<input>`` or ``[role='textbox']`` element.

        Returns:
            The located ``WebElement``, or ``None`` if nothing matched.
        """
        try:
            if near_text:
                # Find the label / text element first
                label_xpath = f"//*[contains(text(), '{near_text}')]"
                label_el = env.wait_for_element(label_xpath, timeout=5.0, condition="visible")
                textbox = env.find_nearest_textbox(label_el)
                logger.info("FormsPlugin: found textbox near '%s'", near_text)
                return textbox

            # Fallback: first visible input / textbox
            candidates_xpaths = [
                "//input[@type='text' or @type='email' or @type='password' or @type='search' or @type='tel' or @type='url' or not(@type)]",
                "//textarea",
                "//*[@role='textbox']",
            ]
            for xpath in candidates_xpaths:
                try:
                    elements = env.find_elements(By.XPATH, xpath)
                    for el in elements:
                        if el.is_displayed():
                            logger.info("FormsPlugin: found textbox via %s", xpath)
                            return el
                except NoSuchElementException:
                    continue

            logger.warning("FormsPlugin: no visible textbox found")
            return None

        except NoSuchElementException:
            logger.warning("FormsPlugin: could not locate textbox (near_text=%r)", near_text)
            return None

    @action(
        name="fill_field",
        description="Click on a form field and type text into it.",
        example='fill_field(env, element, "hello@example.com")',
    )
    def fill_field(
        self,
        env: BrowserEnv,
        element: WebElement,
        text: str,
    ) -> None:
        """Click the *element* to focus it, clear existing content, and type *text*."""
        logger.info("FormsPlugin: filling field with %d chars", len(text))
        env.click(element)
        # Select all existing text and replace
        element.clear()
        env.send_keys(text)

    @action(
        name="submit_form",
        description="Submit the currently focused form by pressing Enter.",
        example="submit_form(env)",
    )
    def submit_form(self, env: BrowserEnv) -> None:
        """Press the Enter key to submit the active form."""
        logger.info("FormsPlugin: submitting form (Enter)")
        env.send_keys(env.Keys.ENTER)

    @action(
        name="select_option",
        description="Select an option from a <select> dropdown by visible text or value.",
        example='select_option(env, element, "United States")',
    )
    def select_option(
        self,
        env: BrowserEnv,
        element: WebElement,
        value: str,
    ) -> None:
        """Select a dropdown option matching *value*.

        Tries selecting by visible text first, then falls back to the
        ``value`` attribute.
        """
        try:
            select = Select(element)
            try:
                select.select_by_visible_text(value)
                logger.info("FormsPlugin: selected option by text '%s'", value)
            except NoSuchElementException:
                select.select_by_value(value)
                logger.info("FormsPlugin: selected option by value '%s'", value)
        except NoSuchElementException:
            logger.warning("FormsPlugin: option '%s' not found in dropdown", value)

    @action(
        name="check_checkbox",
        description="Toggle a checkbox element (click it).",
        example="check_checkbox(env, element)",
    )
    def check_checkbox(self, env: BrowserEnv, element: WebElement) -> None:
        """Click a checkbox element to toggle its state."""
        logger.info("FormsPlugin: toggling checkbox")
        env.click(element)
