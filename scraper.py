"""
Main scraper orchestrator for LinkedIn Jobs.
Handles search navigation, smooth feed scrolling, card clicking, detail expansion, and pagination.
"""

import time
import random
import logging
from typing import Dict, Any, List, Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    StaleElementReferenceException,
    ElementClickInterceptedException,
)

from config import SELECTORS, DEFAULT_CONFIG
import parser
from storage import JobStorage

logger = logging.getLogger(__name__)


class LinkedInJobScraper:
    """
    Orchestrates the crawling of LinkedIn job postings.
    """

    def __init__(
        self,
        driver: webdriver.Chrome,
        storage: JobStorage,
        delay_min: float = 2.0,
        delay_max: float = 4.0,
    ):
        self.driver = driver
        self.storage = storage
        self.delay_min = delay_min
        self.delay_max = delay_max

    def _sleep_jitter(self, multiplier: float = 1.0):
        """Applies human-like randomized sleep."""
        sleep_time = random.uniform(self.delay_min, self.delay_max) * multiplier
        time.sleep(sleep_time)

    def dismiss_modals(self):
        """Dismisses any sign-in banners, cookie popups, or overlay modals."""
        try:
            for selector in SELECTORS["sign_in_dismiss"]:
                dismiss_buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                for btn in dismiss_buttons:
                    if btn.is_displayed():
                        btn.click()
                        time.sleep(0.5)
        except Exception:
            pass

    def _scroll_job_feed(self, max_scrolls: int = 5):
        """
        Scrolls the job listings list container down smoothly to trigger lazy-loaded cards.
        """
        # Try finding the scrollable list container first
        container = None
        for selector in SELECTORS["job_list_container"]:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements and elements[0].is_displayed():
                    container = elements[0]
                    break
            except Exception:
                continue

        logger.info("Scrolling job listing feed to load cards...")
        for i in range(max_scrolls):
            if container:
                # Scroll container
                self.driver.execute_script(
                    "arguments[0].scrollTop = arguments[0].scrollTop + 800;", container
                )
            else:
                # Fallback to window scroll
                self.driver.execute_script("window.scrollBy(0, 800);")

            time.sleep(1.2)
            self.dismiss_modals()

    def _get_job_cards(self) -> List[WebElement]:
        """Finds all visible job card elements on the current page."""
        for selector in SELECTORS["job_card"]:
            try:
                cards = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if cards:
                    return cards
            except Exception:
                continue
        return []

    def _expand_description(self):
        """Clicks the 'Show more' button in the detail view if present."""
        for selector in SELECTORS["show_more_button"]:
            try:
                buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                for btn in buttons:
                    if btn.is_displayed():
                        self.driver.execute_script("arguments[0].click();", btn)
                        time.sleep(0.5)
                        return
            except Exception:
                continue

    def _click_card(self, card: WebElement) -> bool:
        """Clicks on a job card or title to trigger loading details in the side pane."""
        try:
            # Scroll card into view
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", card)
            time.sleep(0.3)

            # Try clicking the title link first
            for selector in SELECTORS["job_card_clickable"]:
                links = card.find_elements(By.CSS_SELECTOR, selector)
                if links and links[0].is_displayed():
                    try:
                        links[0].click()
                        return True
                    except (ElementClickInterceptedException, Exception):
                        self.driver.execute_script("arguments[0].click();", links[0])
                        return True

            # If no clickable sub-element found, click the card itself
            try:
                card.click()
                return True
            except Exception:
                self.driver.execute_script("arguments[0].click();", card)
                return True
        except Exception as e:
            logger.debug(f"Error clicking job card: {e}")
            return False

    def scrape_current_job_details(self, card_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Expands the detail view, extracts full details, and merges with card data.
        """
        self._expand_description()
        details = parser.parse_detail_pane(self.driver)

        # Merge card data and detail data (prefer non-empty values)
        merged = dict(card_data)
        for key, value in details.items():
            if value:
                merged[key] = value

        # Ensure job_url is populated
        if not merged.get("job_url") and merged.get("job_id"):
            merged["job_url"] = f"https://www.linkedin.com/jobs/view/{merged['job_id']}/"

        return merged

    def go_to_next_page(self, current_page: int) -> bool:
        """
        Attempts to navigate to the next page of search results.
        """
        # Method 1: Click next page button
        for selector in SELECTORS["pagination_next"]:
            try:
                buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                for btn in buttons:
                    if btn.is_displayed() and btn.is_enabled():
                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                        time.sleep(0.5)
                        self.driver.execute_script("arguments[0].click();", btn)
                        logger.info(f"Navigated to next page using next button.")
                        time.sleep(3.0)
                        return True
            except Exception:
                continue

        # Method 2: Click numbered page button for current_page + 1
        next_page_num = current_page + 1
        try:
            page_buttons = self.driver.find_elements(By.CSS_SELECTOR, "ul.artdeco-pagination__pages button")
            for btn in page_buttons:
                if btn.text.strip() == str(next_page_num):
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                    time.sleep(0.5)
                    self.driver.execute_script("arguments[0].click();", btn)
                    logger.info(f"Navigated to page {next_page_num} using page number button.")
                    time.sleep(3.0)
                    return True
        except Exception:
            pass

        return False

    def scrape(self, search_url: str, limit: int = 25) -> int:
        """
        Crawls jobs matching the search URL up to `limit` total jobs.
        """
        logger.info(f"Navigating to search URL: {search_url}")
        self.driver.get(search_url)
        time.sleep(3.0)
        self.dismiss_modals()

        total_scraped = 0
        current_page = 1
        max_pages = 25

        while total_scraped < limit and current_page <= max_pages:
            print(f"\n--- Scraping Page {current_page} (Progress: {total_scraped}/{limit} jobs) ---")
            self._scroll_job_feed(max_scrolls=6)

            cards = self._get_job_cards()
            if not cards:
                logger.warning(f"No job cards found on page {current_page}.")
                break

            logger.info(f"Found {len(cards)} job cards on page {current_page}.")

            for idx, card in enumerate(cards):
                if total_scraped >= limit:
                    break

                try:
                    # Extract list-level data
                    card_data = parser.parse_job_element(self.driver, card)
                    card_job_id = card_data.get("job_id")

                    if card_job_id and card_job_id in self.storage.seen_ids:
                        logger.info(f"[{total_scraped + 1}/{limit}] Job ID {card_job_id} already saved. Skipping.")
                        continue

                    # Click to load details
                    clicked = self._click_card(card)
                    if clicked:
                        # Wait for details to update
                        time.sleep(1.2)

                    # Extract full details
                    full_job = self.scrape_current_job_details(card_data)

                    title = full_job.get("title") or "Untitled Job"
                    company = full_job.get("company") or "Unknown Company"
                    location = full_job.get("location") or "N/A"

                    # Save to storage immediately
                    saved = self.storage.add_job(full_job)
                    if saved:
                        total_scraped += 1
                        print(f"[{total_scraped}/{limit}] Scraped: {title} | {company} ({location})")
                    else:
                        print(f"[-] Duplicate skipped: {title} | {company}")

                    # Random delay between job clicks
                    self._sleep_jitter()

                except StaleElementReferenceException:
                    logger.debug("Card element became stale, continuing...")
                    continue
                except Exception as e:
                    logger.warning(f"Error processing card {idx + 1}: {e}")
                    continue

            if total_scraped >= limit:
                break

            # Navigate to next page
            has_next = self.go_to_next_page(current_page)
            if not has_next:
                logger.info("No further pages found. Scraping complete.")
                break

            current_page += 1

        print(f"\n[✓] Scraping finished! Total jobs scraped: {total_scraped}")
        return total_scraped
