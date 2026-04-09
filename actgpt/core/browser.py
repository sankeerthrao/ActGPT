"""Browser environment — multi-browser Selenium wrapper with robust element interaction.

Supports Chrome, Firefox, and Edge. Provides high-level methods for navigation,
element discovery, clicking, typing, and screenshot capture.
"""

from __future__ import annotations

import io
import logging
import time
from pathlib import Path
from typing import Any, Optional

from PIL import Image
from selenium import webdriver
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.relative_locator import locate_with
from selenium.webdriver.support.ui import WebDriverWait

from actgpt.core.config import BrowserType, Settings

logger = logging.getLogger(__name__)


class BrowserEnv:
    """Multi-browser Selenium environment with robust interaction methods.

    This class wraps Selenium WebDriver with higher-level abstractions for
    AI-driven browser automation, including smart element location, retry
    logic, and screenshot capture.
    """

    # Keys constant re-exported for use in generated code
    Keys = Keys

    def __init__(self, settings: Settings, driver: Optional[webdriver.Remote] = None) -> None:
        self.settings = settings
        self._action_count = 0

        if driver is not None:
            self.driver = driver
        else:
            self.driver = self._create_driver()

        self.driver.set_page_load_timeout(settings.page_load_timeout)
        self.driver.implicitly_wait(settings.implicit_wait)
        self.driver.set_window_size(settings.window_width, settings.window_height)

    def _create_driver(self) -> webdriver.Remote:
        """Create a WebDriver instance based on settings."""
        browser_type = self.settings.browser

        if browser_type == BrowserType.CHROME:
            return self._create_chrome_driver()
        elif browser_type == BrowserType.FIREFOX:
            return self._create_firefox_driver()
        elif browser_type == BrowserType.EDGE:
            return self._create_edge_driver()
        else:
            raise ValueError(f"Unsupported browser type: {browser_type}")

    def _create_chrome_driver(self) -> webdriver.Chrome:
        """Create a Chrome WebDriver with optimized options."""
        options = webdriver.ChromeOptions()
        options.add_argument(f"user-data-dir={self.settings.user_data_dir}")

        if self.settings.headless:
            options.add_argument("--headless=new")

        # Performance & stability options
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-extensions")
        options.add_argument(
            f"--window-size={self.settings.window_width},{self.settings.window_height}"
        )

        return webdriver.Chrome(options=options)

    def _create_firefox_driver(self) -> webdriver.Firefox:
        """Create a Firefox WebDriver."""
        options = webdriver.FirefoxOptions()

        if self.settings.headless:
            options.add_argument("--headless")

        options.set_preference("browser.download.folderList", 2)
        return webdriver.Firefox(options=options)

    def _create_edge_driver(self) -> webdriver.Edge:
        """Create an Edge WebDriver."""
        options = webdriver.EdgeOptions()

        if self.settings.headless:
            options.add_argument("--headless=new")

        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        return webdriver.Edge(options=options)

    # --- Navigation ---

    def get(self, url: str, wait: float = 2.0) -> None:
        """Navigate to a URL with automatic protocol prefix."""
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        # Check blocked domains
        from urllib.parse import urlparse

        domain = urlparse(url).netloc
        if domain in self.settings.blocked_domains:
            raise PermissionError(f"Navigation to blocked domain: {domain}")

        logger.info(f"Navigating to: {url}")
        self._increment_action()
        self.driver.get(url)
        time.sleep(wait)

    def get_current_url(self) -> str:
        """Return the current page URL."""
        return self.driver.current_url

    def get_title(self) -> str:
        """Return the current page title."""
        return self.driver.title

    def go_back(self) -> None:
        """Navigate back in browser history."""
        self._increment_action()
        self.driver.back()
        time.sleep(1)

    def go_forward(self) -> None:
        """Navigate forward in browser history."""
        self._increment_action()
        self.driver.forward()
        time.sleep(1)

    def refresh(self) -> None:
        """Refresh the current page."""
        self._increment_action()
        self.driver.refresh()
        time.sleep(2)

    # --- Element Interaction ---

    def find_elements(self, by: str = By.XPATH, value: str = "//*") -> list[WebElement]:
        """Find elements with the given locator strategy."""
        return self.driver.find_elements(by=by, value=value)

    def find_nearest_textbox(self, element: WebElement) -> WebElement:
        """Find the nearest text input to the given element."""
        try:
            return self.driver.find_element(
                locate_with(By.XPATH, "//div[@role = 'textbox']").near(element)
            )
        except NoSuchElementException:
            return self.driver.find_element(
                locate_with(By.TAG_NAME, "input").near(element)
            )

    def find_nearest_text(self, element: WebElement) -> str:
        """Find the nearest text content to the given element."""
        try:
            textbox = self.driver.find_element(
                locate_with(By.XPATH, "//*[text() != '']").near(element)
            )
            return textbox.text
        except NoSuchElementException:
            return ""

    def find_nearest(self, element: WebElement, xpath: str) -> WebElement:
        """Find the nearest element matching xpath relative to the given element."""
        try:
            return self.driver.find_element(locate_with(By.XPATH, xpath).near(element))
        except NoSuchElementException:
            return self.driver.find_element(locate_with(By.XPATH, xpath).below(element))

    def wait_for_element(
        self,
        xpath: str,
        timeout: float = 10.0,
        condition: str = "presence",
    ) -> WebElement:
        """Wait for an element to meet a condition.

        Args:
            xpath: XPath selector.
            timeout: Max wait time in seconds.
            condition: One of 'presence', 'visible', 'clickable'.
        """
        wait = WebDriverWait(self.driver, timeout)
        conditions = {
            "presence": EC.presence_of_element_located,
            "visible": EC.visibility_of_element_located,
            "clickable": EC.element_to_be_clickable,
        }
        cond_func = conditions.get(condition, EC.presence_of_element_located)
        return wait.until(cond_func((By.XPATH, xpath)))

    def send_keys(self, keys: str | Keys, pause: float = 0.5) -> None:
        """Type keys into the currently focused element."""
        self._increment_action()
        ActionChains(self.driver).pause(pause).send_keys(keys).pause(pause).perform()

    def click(self, element: WebElement, pause: float = 0.5) -> None:
        """Click an element with move-and-click action chain."""
        self._increment_action()
        ActionChains(self.driver).pause(pause).move_to_element(element).pause(pause).click(
            element
        ).perform()

    def scroll_to(self, element: WebElement) -> None:
        """Scroll the page so the element is in view."""
        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth'});", element)
        time.sleep(0.5)

    def scroll_page(self, direction: str = "down", amount: int = 500) -> None:
        """Scroll the page up or down by pixel amount."""
        sign = 1 if direction == "down" else -1
        self.driver.execute_script(f"window.scrollBy(0, {sign * amount});")
        time.sleep(0.5)

    def execute_js(self, script: str, *args: Any) -> Any:
        """Execute JavaScript in the browser context."""
        self._increment_action()
        return self.driver.execute_script(script, *args)

    # --- Observation ---

    def get_observation(self) -> list[dict[str, Any]]:
        """Get a structured observation of interactive elements on the page."""
        elements = self.driver.find_elements(By.XPATH, "//div[@role != '']|//button|//a|//input")

        observation = []
        for element in elements:
            try:
                if not element.is_displayed():
                    continue
                elem_type = self._classify_element(element)
                observation.append(
                    {
                        "type": elem_type,
                        "text": element.text[:200] if element.text else "",
                        "tag": element.tag_name,
                        "element": element,
                    }
                )
            except StaleElementReferenceException:
                continue

        return observation

    def get_page_text(self, max_length: int = 5000) -> str:
        """Extract visible text content from the page."""
        try:
            body = self.driver.find_element(By.TAG_NAME, "body")
            text = body.text
            return text[:max_length] if len(text) > max_length else text
        except NoSuchElementException:
            return ""

    # --- Screenshots ---

    def take_screenshot(self, filepath: Optional[str | Path] = None) -> bytes:
        """Capture a screenshot.

        Args:
            filepath: If provided, save the screenshot to this path.

        Returns:
            PNG image bytes.
        """
        png_bytes = self.driver.get_screenshot_as_png()

        if filepath:
            filepath = Path(filepath)
            filepath.parent.mkdir(parents=True, exist_ok=True)
            filepath.write_bytes(png_bytes)
            logger.info(f"Screenshot saved: {filepath}")

        return png_bytes

    def take_screenshot_as_image(self) -> Image.Image:
        """Capture a screenshot and return as PIL Image."""
        png_bytes = self.take_screenshot()
        return Image.open(io.BytesIO(png_bytes))

    # --- Element Classification ---

    @staticmethod
    def is_button(element: WebElement) -> bool:
        """Check if an element is a button."""
        return element.tag_name == "button" or element.get_attribute("role") == "button"

    @staticmethod
    def is_textbox(element: WebElement) -> bool:
        """Check if an element is a text input."""
        return (
            element.tag_name == "input"
            or element.get_attribute("role") == "textbox"
            or element.get_attribute("role") == "textarea"
        )

    @staticmethod
    def _classify_element(element: WebElement) -> str:
        """Classify an element into a category."""
        tag = element.tag_name
        role = element.get_attribute("role") or ""

        if tag == "button" or role == "button":
            return "button"
        elif tag == "input" or role in ("textbox", "textarea"):
            return "textbox"
        elif tag == "a":
            return "link"
        elif role == "checkbox":
            return "checkbox"
        elif role == "menu" or role == "menuitem":
            return "menu"
        else:
            return "interactive"

    # --- Lifecycle ---

    def _increment_action(self) -> None:
        """Track and limit actions per session."""
        self._action_count += 1
        if self._action_count > self.settings.max_actions_per_session:
            raise RuntimeError(
                f"Action limit exceeded ({self.settings.max_actions_per_session}). "
                "Increase max_actions_per_session in settings to continue."
            )

    @property
    def action_count(self) -> int:
        """Number of actions performed this session."""
        return self._action_count

    def close(self) -> None:
        """Close the browser and clean up resources."""
        try:
            self.driver.quit()
            logger.info("Browser closed.")
        except WebDriverException as e:
            logger.warning(f"Error closing browser: {e}")

    def __enter__(self) -> "BrowserEnv":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()
