"""
Sanity check test for Chrome WebDriver initialization, stealth options, and clean teardown.
"""

import unittest
import shutil
import tempfile
from driver_factory import create_driver


class TestDriverFactory(unittest.TestCase):

    def setUp(self):
        self.temp_profile = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_profile, ignore_errors=True)

    def test_create_driver_and_stealth(self):
        # We test with headless=True for automated testing
        driver = create_driver(profile_dir=self.temp_profile, headless=True)
        try:
            driver.get("https://example.com")
            title = driver.title
            self.assertIn("Example Domain", title)

            # Verify navigator.webdriver masking
            webdriver_prop = driver.execute_script("return navigator.webdriver;")
            self.assertFalse(webdriver_prop, "navigator.webdriver should be undefined or false")
        finally:
            driver.quit()


if __name__ == "__main__":
    unittest.main()
