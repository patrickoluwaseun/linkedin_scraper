"""
Chrome WebDriver factory with stealth options, session persistence, and login management.
"""

import os
import time
import logging
from typing import Optional
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.common.exceptions import WebDriverException

from config import LOGIN_URL

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
)


def get_chrome_options(
    profile_dir: Optional[str] = None,
    headless: bool = False,
    user_agent: str = DEFAULT_USER_AGENT,
) -> Options:
    """
    Builds ChromeOptions with anti-detection flags and optional persistent profile.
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
    Initializes and returns a stealth Chrome WebDriver instance.
    """
    options = get_chrome_options(profile_dir=profile_dir, headless=headless)

    try:
        # Selenium 4.6+ automatically manages chromedriver via Selenium Manager
        driver = webdriver.Chrome(options=options)
    except Exception as e:
        logger.warning(f"Selenium Manager failed: {e}. Trying ChromeDriverManager...")
        from webdriver_manager.chrome import ChromeDriverManager
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)

    # CDP command to mask navigator.webdriver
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
        logger.debug(f"CDP masking error: {e}")

    return driver


def is_logged_in(driver: webdriver.Chrome) -> bool:
    """
    Checks if the user is currently logged into LinkedIn.
    """
    try:
        # Check for presence of global navigation or feed elements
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

        # Check current URL
        current_url = driver.current_url.lower()
        if "feed" in current_url or "jobs" in current_url:
            # If on jobs or feed, check if login wall is absent
            login_buttons = driver.find_elements(By.CSS_SELECTOR, "a.nav__button-secondary, a[href*='login']")
            if not login_buttons:
                return True

        return False
    except Exception:
        return False


def prompt_login_session(driver: webdriver.Chrome, timeout: int = 300) -> bool:
    """
    Navigates to LinkedIn login and waits for the user to authenticate manually.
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
