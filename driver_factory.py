"""
Chrome WebDriver factory with stealth options, session persistence, and interactive
login management for the LinkedIn Job Scraper.

This module is responsible for constructing a Google Chrome ``webdriver.Chrome``
instance that:

* Applies anti-automation detection flags to appear as a regular browser.
* Injects a Chrome DevTools Protocol (CDP) script that masks
  ``navigator.webdriver``.
* Optionally persists cookies and session state via a local Chrome user-data
  directory so that the user only needs to log in once.
* Provides helpers for detecting an active LinkedIn session and prompting an
  interactive one-time login flow.
"""

import os
import time
import logging
from typing import Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By

from config import LOGIN_URL

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT: str = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
)
"""
Realistic desktop Chrome user-agent string injected into the browser to avoid
trivial bot detection based on the default Selenium user-agent.
"""


def get_chrome_options(
    profile_dir: Optional[str] = None,
    headless: bool = False,
    user_agent: str = DEFAULT_USER_AGENT,
) -> Options:
    """
    Builds a ``ChromeOptions`` object configured with anti-detection flags and
    an optional persistent user-profile directory.

    The following anti-bot measures are applied unconditionally:

    * ``--disable-blink-features=AutomationControlled`` – removes the
      ``navigator.webdriver`` property from the Blink engine.
    * ``excludeSwitches: ["enable-automation"]`` – hides the Chrome automation
      info-bar.
    * ``useAutomationExtension: False`` – disables the Selenium automation
      extension.
    * A realistic desktop ``user-agent`` header.

    When a ``profile_dir`` is provided the browser stores its cookies, local
    storage, and session tokens there, enabling persistent logins across runs.

    Args:
        profile_dir (Optional[str]): Filesystem path to the Chrome user-data
            directory.  The directory is created automatically if it does not
            exist.  When ``None``, no persistent profile is used and each
            browser session starts fresh.
        headless (bool): When ``True``, Chrome launches in the new headless
            mode (``--headless=new``).  Defaults to ``False`` because LinkedIn
            is more likely to flag headless browsers.
        user_agent (str): User-agent string to inject.  Defaults to
            ``DEFAULT_USER_AGENT``.

    Returns:
        Options: A fully configured ``selenium.webdriver.chrome.options.Options``
        object ready to be passed to ``webdriver.Chrome()``.

    Raises:
        OSError: If ``profile_dir`` is provided but cannot be created due to
            permission issues.
    """
    options = Options()

    if headless:
        options.add_argument("--headless=new")

    # Anti-bot and stealth flags
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    # Standard browser capabilities
    options.add_argument(f"user-agent={user_agent}")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--start-maximized")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-notifications")
    options.add_argument("--lang=en-US,en;q=0.9")

    # Session persistence via user profile
    if profile_dir:
        abs_profile_dir = os.path.abspath(profile_dir)
        os.makedirs(abs_profile_dir, exist_ok=True)
        options.add_argument(f"--user-data-dir={abs_profile_dir}")
        options.add_argument("--profile-directory=Default")
        logger.info(f"Using Chrome profile directory: {abs_profile_dir}")

    return options


def create_driver(
    profile_dir: Optional[str] = "./chrome_profile",
    headless: bool = False,
) -> webdriver.Chrome:
    """
    Initialises and returns a stealth-configured Chrome ``WebDriver`` instance.

    The driver is created using Selenium's built-in Selenium Manager (4.6+)
    which automatically downloads a matching ChromeDriver binary for the
    installed Google Chrome version.  If Selenium Manager is unavailable or
    fails, ``webdriver-manager`` is used as a fallback.

    After the driver is started, a CDP script is injected via
    ``Page.addScriptToEvaluateOnNewDocument`` that overrides
    ``navigator.webdriver`` to return ``undefined`` on every page load,
    further reducing the bot fingerprint.

    Args:
        profile_dir (Optional[str]): Path to the persistent Chrome user-data
            directory.  Defaults to ``"./chrome_profile"``.  Pass ``None`` to
            start a clean, non-persistent session.
        headless (bool): When ``True``, runs Chrome without a visible window.
            Defaults to ``False``.

    Returns:
        webdriver.Chrome: A ready-to-use Selenium Chrome WebDriver instance
        with anti-detection settings applied.

    Raises:
        selenium.common.exceptions.WebDriverException: If Chrome cannot be
            launched (e.g. Chrome is not installed or the port is in use).
        Exception: Any unexpected error raised by the underlying driver
            initialisation is re-raised after logging.
    """
    options = get_chrome_options(profile_dir=profile_dir, headless=headless)

    try:
        # Selenium 4.6+ auto-manages chromedriver via Selenium Manager
        driver = webdriver.Chrome(options=options)
    except Exception as e:
        logger.warning(f"Selenium Manager failed: {e}. Trying ChromeDriverManager...")
        from webdriver_manager.chrome import ChromeDriverManager
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)

    # Inject CDP script to mask navigator.webdriver on every page
    try:
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {
                "source": """
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });
                """
            },
        )
    except Exception as e:
        logger.debug(f"CDP masking script injection failed (non-fatal): {e}")

    return driver


def is_logged_in(driver: webdriver.Chrome) -> bool:
    """
    Determines whether the current browser session is authenticated on LinkedIn.

    The check searches for well-known DOM elements that are only present when a
    user is logged in (global navigation bar, profile photo, etc.).  As a
    secondary heuristic it inspects the current URL; if the page URL contains
    ``"feed"`` or ``"jobs"`` and there are no visible login call-to-action
    buttons, the session is considered active.

    Args:
        driver (webdriver.Chrome): An active Selenium Chrome WebDriver pointed
            at any LinkedIn page.

    Returns:
        bool: ``True`` if a logged-in LinkedIn session is detected, ``False``
        otherwise (including on any unexpected WebDriver error).

    Raises:
        None: All internal exceptions are caught and result in ``False`` being
        returned so that calling code can safely react without crashing.
    """
    try:
        logged_in_indicators = [
            ".global-nav",
            "#global-nav-search",
            "nav.global-nav",
            ".feed-identity-module",
            "img.global-nav__me-photo",
            "button.global-nav__primary-link-me-menu-trigger",
        ]
        for selector in logged_in_indicators:
            elements = driver.find_elements(By.CSS_SELECTOR, selector)
            if elements and any(el.is_displayed() for el in elements):
                return True

        # URL-based heuristic
        current_url = driver.current_url.lower()
        if "feed" in current_url or "jobs" in current_url:
            login_buttons = driver.find_elements(
                By.CSS_SELECTOR, "a.nav__button-secondary, a[href*='login']"
            )
            if not login_buttons:
                return True

        return False
    except Exception:
        return False


def prompt_login_session(driver: webdriver.Chrome, timeout: int = 300) -> bool:
    """
    Opens the LinkedIn login page and guides the user through a one-time
    interactive authentication flow.

    If a valid session already exists in the Chrome profile directory the
    function short-circuits and returns ``True`` immediately without prompting
    the user.

    The function pauses execution until the user presses ``[ENTER]`` in the
    terminal, at which point it verifies the session using :func:`is_logged_in`
    and reports success or a warning.

    Args:
        driver (webdriver.Chrome): An active Selenium Chrome WebDriver instance.
            The browser window should be visible (``headless=False``) so the
            user can interact with the login form.
        timeout (int): Reserved parameter for future automatic timeout support.
            Currently unused. Defaults to ``300`` (seconds).

    Returns:
        bool: ``True`` if a logged-in LinkedIn session was confirmed after the
        user pressed ``[ENTER]``.  ``False`` if the login state could not be
        verified (the scraper continues anyway with a warning).

    Raises:
        None: Any WebDriver communication errors are handled internally.
        KeyboardInterrupt: Propagated if the user presses ``Ctrl+C`` instead
        of completing the login flow.
    """
    logger.info("Opening LinkedIn login page...")
    driver.get(LOGIN_URL)

    if is_logged_in(driver):
        print("\n[✓] Already logged into LinkedIn session.")
        return True

    print("\n" + "=" * 65)
    print("ACTION REQUIRED: Log in to your dedicated LinkedIn account")
    print("=" * 65)
    print("1. A Google Chrome window has opened.")
    print("2. Please enter your login credentials, complete 2FA or CAPTCHA.")
    print("3. When you see your LinkedIn Feed or search bar, return here.")
    print("=" * 65)

    input("Press [ENTER] in this terminal once you have successfully logged in: ")

    time.sleep(2)
    if is_logged_in(driver):
        print("[✓] Login verified! Session cookies saved to profile directory.\n")
        return True
    else:
        print("[!] Warning: Could not detect logged-in state. Proceeding anyway...\n")
        return False
