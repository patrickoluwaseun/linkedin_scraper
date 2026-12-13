"""
Unit test suite for LinkedIn parser logic and search URL builder.

Tests parsing of sample card HTML, authenticated unified job detail view markup,
public topcard layout markup, and advanced search URL query string generation.
"""

import unittest
from bs4 import BeautifulSoup
import parser
import config


SAMPLE_CARD_HTML = """
<li class="jobs-search-results__list-item" data-occludable-job-id="3847291048">
  <div class="job-card-container">
    <a class="job-card-list__title--link" href="https://www.linkedin.com/jobs/view/senior-python-engineer-3847291048?position=1">
      Senior Python Engineer
    </a>
    <div class="job-card-container__primary-description">
      <a href="https://www.linkedin.com/company/acme-corp/">Acme Corp</a>
    </div>
    <ul class="job-card-container__metadata-wrapper">
      <li class="job-card-container__metadata-item">San Francisco, CA (Remote)</li>
    </ul>
  </div>
</li>
"""

CURRENT_CARD_HTML = """
<main id="SearchResultsMainContent">
  <div role="button" componentkey="job-card-component-ref-4493635593">
    <p><span aria-hidden="true">Python Engineer (AI/ML) Level I-II</span></p>
    <p>Cavista Technologies</p><p>Nigeria</p>
  </div>
  <div>More results</div>
  <div role="button" componentkey="job-card-component-ref-4432954293">
    <p><span aria-hidden="true">Remote Junior Backend Developer</span></p>
    <p>Bankable Wisdom</p><p>Nigeria</p>
  </div>
</main>
"""

SAMPLE_DETAIL_HTML = """
<div class="jobs-search__job-details--container">
  <div class="jobs-unified-top-card">
    <h1 class="job-details-jobs-unified-top-card__job-title">Senior Python Engineer</h1>
    <div class="job-details-jobs-unified-top-card__company-name">
      <a href="https://www.linkedin.com/company/acme-corp/">Acme Corp</a>
    </div>
    <div class="job-details-jobs-unified-top-card__primary-description-container">
      San Francisco, CA · 2 days ago · Over 100 applicants · Remote
    </div>
    <button class="jobs-apply-button">Easy Apply</button>
  </div>
  <ul class="job-details-jobs-unified-top-card__job-insight">
    <li>Full-time</li>
    <li>Mid-Senior level</li>
  </ul>
  <div id="job-details">
    <p>We are seeking an experienced Senior Python Engineer to build scalable microservices.</p>
    <h3>Requirements:</h3>
    <ul>
      <li>5+ years of Python experience</li>
      <li>Experience with Selenium and FastApi</li>
    </ul>
  </div>
</div>
"""

SAMPLE_PUBLIC_DETAIL_HTML = """
<div class="top-card-layout">
  <h1 class="top-card-layout__title">Python Developer</h1>
  <div class="topcard__flavor-row">
    <span class="topcard__flavor">
      <a class="topcard__org-name-link" href="https://www.linkedin.com/company/tech-stars">Tech Stars</a>
    </span>
    <span class="topcard__flavor topcard__flavor--bullet">London, England</span>
  </div>
  <div class="topcard__flavor-row">
    <span class="posted-time-ago__text topcard__flavor--metadata">3 days ago</span>
    <span class="num-applicants__caption topcard__flavor--metadata topcard__flavor--bullet">42 applicants</span>
  </div>
  <ul class="description__job-criteria-list">
    <li class="description__job-criteria-item">
      <h3 class="description__job-criteria-subheader">Seniority level</h3>
      <span class="description__job-criteria-text">Mid-Senior level</span>
    </li>
    <li class="description__job-criteria-item">
      <h3 class="description__job-criteria-subheader">Employment type</h3>
      <span class="description__job-criteria-text">Full-time</span>
    </li>
  </ul>
  <div class="show-more-less-html__markup">
    <p>Join our London team developing high performance backend services in Python.</p>
  </div>
</div>
"""


class TestLinkedInParser(unittest.TestCase):
    """
    Test case suite for testing LinkedIn HTML parsing and URL construction logic.
    """

    def test_extract_job_id(self) -> None:
        """
        Tests extraction of numeric job IDs from URNs, direct URLs, and query parameters.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If extracted job ID does not match expected numeric string.
        """
        self.assertEqual(
            parser.extract_job_id("urn:li:jobPosting:3847291048"),
            "3847291048",
        )
        self.assertEqual(
            parser.extract_job_id("https://www.linkedin.com/jobs/view/3847291048/"),
            "3847291048",
        )
        self.assertEqual(
            parser.extract_job_id("https://www.linkedin.com/jobs/search/?currentJobId=3847291048"),
            "3847291048",
        )

    def test_parse_job_card(self) -> None:
        """
        Tests parsing of a search results listing job card snippet into dictionary fields.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If parsed card fields do not match expected values.
        """
        soup = BeautifulSoup(SAMPLE_CARD_HTML, "html.parser")
        card_data = parser.parse_job_card_soup(soup)

        self.assertEqual(card_data["job_id"], "3847291048")
        self.assertEqual(card_data["title"], "Senior Python Engineer")
        self.assertEqual(card_data["company"], "Acme Corp")
        self.assertEqual(card_data["company_url"], "https://www.linkedin.com/company/acme-corp/")
        self.assertEqual(card_data["location"], "San Francisco, CA (Remote)")
        self.assertEqual(card_data["job_url"], "https://www.linkedin.com/jobs/view/senior-python-engineer-3847291048")

    def test_parse_current_layout_job_card(self) -> None:
        """Parses the ID and ordered text fields from a current search card."""
        soup = BeautifulSoup(CURRENT_CARD_HTML, "html.parser")
        card = soup.select_one("[componentkey='job-card-component-ref-4493635593']")
        card_data = parser.parse_job_card_soup(card)

        self.assertEqual(card_data["job_id"], "4493635593")
        self.assertEqual(card_data["title"], "Python Engineer (AI/ML) Level I-II")
        self.assertEqual(card_data["company"], "Cavista Technologies")
        self.assertEqual(card_data["location"], "Nigeria")
        self.assertEqual(
            card_data["job_url"],
            "https://www.linkedin.com/jobs/view/4493635593/",
        )

    def test_parse_empty_detail_pane(self) -> None:
        """Returns empty optional fields when no detail markup is present.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If empty markup produces fabricated detail values.
        """
        details = parser.parse_job_details_soup(BeautifulSoup("", "html.parser"))

        self.assertEqual(details["title"], "")
        self.assertEqual(details["description"], "")
        self.assertEqual(details["employment_type"], "")
        self.assertEqual(details["easy_apply"], "No")

    def test_parse_job_details(self) -> None:
        """
        Tests parsing of an authenticated unified job detail view snippet into structured fields.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If parsed detail fields do not match expected values.
        """
        soup = BeautifulSoup(SAMPLE_DETAIL_HTML, "html.parser")
        details = parser.parse_job_details_soup(soup)

        self.assertEqual(details["title"], "Senior Python Engineer")
        self.assertEqual(details["company"], "Acme Corp")
        self.assertEqual(details["company_url"], "https://www.linkedin.com/company/acme-corp/")
        self.assertEqual(details["date_posted"], "2 days ago")
        self.assertEqual(details["workplace_type"], "Remote")
        self.assertEqual(details["applicants_count"], "Over 100 applicants")
        self.assertEqual(details["easy_apply"], "Yes")
        self.assertEqual(details["employment_type"], "Full-time")
        self.assertEqual(details["seniority_level"], "Mid-Senior Level")
        self.assertIn("Senior Python Engineer to build scalable microservices", details["description"])
        self.assertIn("5+ years of Python experience", details["description"])

    def test_parse_public_job_details(self) -> None:
        """
        Tests parsing of a public guest job detail layout snippet into structured fields.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If public detail layout fields are not extracted correctly.
        """
        soup = BeautifulSoup(SAMPLE_PUBLIC_DETAIL_HTML, "html.parser")
        details = parser.parse_job_details_soup(soup)

        self.assertEqual(details["title"], "Python Developer")
        self.assertEqual(details["company"], "Tech Stars")
        self.assertEqual(details["company_url"], "https://www.linkedin.com/company/tech-stars")
        self.assertEqual(details["location"], "London, England")
        self.assertEqual(details["date_posted"], "3 days ago")
        self.assertEqual(details["applicants_count"], "42 applicants")
        self.assertEqual(details["seniority_level"], "Mid-Senior level")
        self.assertEqual(details["employment_type"], "Full-time")
        self.assertIn("Join our London team developing high performance backend services", details["description"])

    def test_build_search_url(self) -> None:
        """
        Tests construction of a search URL with keywords, location, and multiple advanced filters.

        Args:
            None

        Returns:
            None

        Raises:
            AssertionError: If the assembled URL is missing expected query parameters.
        """
        url = config.build_search_url(
            keywords="Python Developer",
            location="Remote",
            workplace_type="remote",
            date_posted="past-week",
            experience_level="mid-senior",
            easy_apply=True,
            sort_by="recent",
        )
        self.assertIn("keywords=Python+Developer", url)
        self.assertIn("location=Remote", url)
        self.assertIn("f_WT=2", url)
        self.assertIn("f_TPR=r604800", url)
        self.assertIn("f_E=4", url)
        self.assertIn("f_AL=true", url)
        self.assertIn("sortBy=DD", url)


if __name__ == "__main__":
    unittest.main()
