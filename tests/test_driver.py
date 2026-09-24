"""
Sanity check test suite for Chrome WebDriver initialization, stealth options, and clean teardown.

Validates that Google Chrome can be spawned headlessly by the driver factory,
that CDP stealth flags mask the automation fingerprint, and that resources are cleanly released.
"""

import unittest
import shutil
import tempfile
from driver_factory import create_driver


class TestDriverFactory(unittest.TestCase):
    """
    Test case suite for verifying Chrome WebDriver factory behaviors and anti-detection capabilities.
    """

    def setUp(self) -> None:
        """
        Creates a temporary isolated directory for Chrome profile storage before each test.

        Args:
            None

        Returns:
            None

        Raises:
            OSError: If the temporary directory cannot be created.
        """
        self.temp_profile = tempfile.mkdtemp()

    def tearDown(self) -> None:
        """
        Cleans up and removes the temporary Chrome profile directory after each test.

        Args:
            None

        Returns:
            None

        Raises:
            None
        """
        shutil.rmtree(self.temp_profile, ignore_errors=True)

    def test_create_driver_and_stealth(self) -> None:
        """
        Verifies that Chrome starts up, loads a webpage, and masks navigator.webdriver property.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If webpage title does not match or if navigator.webdriver is detected as true.
        """
        # Run with headless=True for automated testing environments
        driver = create_driver(profile_dir=self.temp_profile, headless=True)
        try:
            driver.get("https://example.com")
            title = driver.title
            self.assertIn("Example Domain", title)

            # Verify navigator.webdriver masking via JavaScript evaluation
            webdriver_prop = driver.execute_script("return navigator.webdriver;")
            self.assertFalse(webdriver_prop, "navigator.webdriver should be undefined or false")
        finally:
            driver.quit()


if __name__ == "__main__":
    unittest.main()
