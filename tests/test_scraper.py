"""Regression tests for selecting and merging LinkedIn job detail data."""

import unittest
from unittest.mock import patch

from selenium.common.exceptions import TimeoutException

from scraper import LinkedInJobScraper


class TestJobDetailSelection(unittest.TestCase):
    """Tests that detail data is associated with the selected search card."""

    def setUp(self) -> None:
        """Creates a scraper with a lightweight stand-in browser driver.

        Args:
            None

        Returns:
            None

        Raises:
            None
        """
        self.driver = object()
        self.scraper = LinkedInJobScraper(self.driver, storage=object())

    def test_wait_accepts_matching_title_with_company_suffix(self) -> None:
        """Accepts detail titles matching cards that append a company suffix.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If the matching pane is rejected.
        """
        details = {
            "title": "Remote Junior Backend Developer",
            "company": "Bankable Wisdom",
            "description": "Build backend services.",
        }
        card = {
            "title": "Remote Junior Backend Developer @ the99edge Company",
            "company": "Bankable Wisdom",
        }

        with patch("scraper.parser.parse_detail_pane", return_value=details):
            with patch("scraper.WebDriverWait") as wait_factory:
                wait_factory.return_value.until.side_effect = (
                    lambda condition: condition(self.driver)
                )
                result = self.scraper._wait_for_matching_detail(card)

        self.assertEqual(result, details)

    def test_wait_rejects_a_different_company(self) -> None:
        """Does not accept an old pane for a different company with same title.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If stale detail data is returned.
        """
        details = {"title": "Backend Developer", "company": "Old Company"}
        card = {"title": "Backend Developer", "company": "Current Company"}

        def timeout_after_check(condition):
            """Runs one wait check, then simulates the configured timeout.

            Args:
                condition (Callable): Selenium wait condition to evaluate.

            Returns:
                None

            Raises:
                TimeoutException: Always, after evaluating the condition.
            """
            condition(self.driver)
            raise TimeoutException()

        with patch("scraper.parser.parse_detail_pane", return_value=details):
            with patch("scraper.WebDriverWait") as wait_factory:
                wait_factory.return_value.until.side_effect = timeout_after_check
                result = self.scraper._wait_for_matching_detail(card)

        self.assertEqual(result, {})

    def test_failed_card_click_skips_detail_parsing(self) -> None:
        """Keeps card data and URL when clicking failed, avoiding stale details.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If detail parsing runs after a failed card click.
        """
        card = {
            "job_id": "4493635593",
            "title": "Python Engineer",
            "company": "Cavista Technologies",
            "job_url": "",
        }

        with patch("scraper.parser.parse_detail_pane") as parse_details:
            result = self.scraper.scrape_current_job_details(
                card,
                detail_clicked=False,
            )

        parse_details.assert_not_called()
        self.assertEqual(
            result["job_url"],
            "https://www.linkedin.com/jobs/view/4493635593/",
        )


if __name__ == "__main__":
    unittest.main()
