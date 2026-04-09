"""Additional validation utilities for URLs, XPaths, and user input."""

from __future__ import annotations

import logging
import re
import unicodedata
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Schemes that must be blocked — they can execute code in browser contexts.
_BLOCKED_SCHEMES: set[str] = {"javascript", "data", "vbscript"}


def sanitize_url(url: str) -> str:
    """Normalize *url* and block dangerous schemes.

    * Strips leading/trailing whitespace.
    * Rejects ``javascript:``, ``data:``, and ``vbscript:`` schemes.
    * Prepends ``https://`` when no scheme is present.

    Returns:
        The sanitized URL string.

    Raises:
        ValueError: If the URL uses a blocked scheme.
    """
    url = url.strip()
    if not url:
        raise ValueError("URL must not be empty.")

    # Some attack payloads insert whitespace inside the scheme, e.g.
    # "java\tscript:alert(1)" — collapse all whitespace first.
    collapsed = re.sub(r"\s+", "", url)
    parsed = urlparse(collapsed)
    scheme = (parsed.scheme or "").lower()

    if scheme in _BLOCKED_SCHEMES:
        raise ValueError(
            f"URL scheme '{scheme}:' is blocked for security reasons."
        )

    # If no scheme at all, assume https.
    if not parsed.scheme:
        url = f"https://{url}"
        logger.debug("No scheme in URL, prepended https:// → %s", url)

    return url


def validate_xpath(xpath: str) -> bool:
    """Perform basic syntactic validation of an XPath expression.

    This is *not* a full XPath parser — it checks for common structural
    issues that would certainly fail:
        * empty / blank strings
        * unbalanced brackets or parentheses
        * strings consisting only of whitespace

    Returns:
        ``True`` if the expression looks structurally reasonable.
    """
    if not xpath or not xpath.strip():
        return False

    # Check balanced square brackets
    if xpath.count("[") != xpath.count("]"):
        logger.debug("XPath has unbalanced square brackets: %s", xpath)
        return False

    # Check balanced parentheses
    if xpath.count("(") != xpath.count(")"):
        logger.debug("XPath has unbalanced parentheses: %s", xpath)
        return False

    # Check balanced quotes (single and double)
    if xpath.count("'") % 2 != 0:
        logger.debug("XPath has unbalanced single quotes: %s", xpath)
        return False
    if xpath.count('"') % 2 != 0:
        logger.debug("XPath has unbalanced double quotes: %s", xpath)
        return False

    return True


def sanitize_user_input(text: str) -> str:
    """Strip control characters from *text* while preserving normal whitespace.

    Removes Unicode category ``Cc`` (control) characters except for common
    whitespace (``\\n``, ``\\r``, ``\\t``).  This prevents invisible characters
    from being injected into prompts or form fields.
    """
    allowed_controls = {"\n", "\r", "\t"}
    cleaned = "".join(
        ch
        for ch in text
        if ch in allowed_controls or unicodedata.category(ch) != "Cc"
    )
    return cleaned


def check_domain_allowed(url: str, blocked_domains: list[str]) -> bool:
    """Return ``True`` if *url*'s domain is **not** in the blocked list.

    Matching is case-insensitive and also catches sub-domains.  For example,
    blocking ``"example.com"`` will also block ``"sub.example.com"``.
    """
    try:
        parsed = urlparse(url)
    except Exception:
        logger.warning("Failed to parse URL for domain check: %s", url)
        return False

    hostname = (parsed.hostname or "").lower()
    if not hostname:
        return False

    for domain in blocked_domains:
        domain = domain.lower().strip()
        if hostname == domain or hostname.endswith(f".{domain}"):
            logger.info("Domain '%s' is blocked (rule: %s).", hostname, domain)
            return False

    return True
