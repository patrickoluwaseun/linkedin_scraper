"""
Main scraper orchestrator for LinkedIn Jobs.

This module defines ``LinkedInJobScraper``, the core class that ties together
browser control (via Selenium), DOM parsing (via ``parser``), and data
persistence (via ``JobStorage``).

The scraper implements a multi-step crawling loop:

1. Navigate to the target search URL.
2. Dismiss any login/cookie overlay modals.
3. Smooth-scroll the job list feed to trigger lazy-loaded cards.
4. For each visible job card: click it, wait for the detail pane to render,
   expand the truncated description, parse all fields, and write them to CSV.
5. Navigate to the next search-results page and repeat until the requested
   ``limit`` is reached or no more pages are available.

Human-like randomised delays are applied between card clicks to reduce the
likelihood of rate-limiting or bot detection.
"""

import time
import random
import logging
from typing import Dict, Any, List

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import (
    StaleElementReferenceException,
    ElementClickInterceptedException,
    TimeoutException,
)

from config import SELECTORS
import parser
from storage import JobStorage

logger = logging.getLogger(__name__)


class LinkedInJobScraper:
    """
    Orchestrates the end-to-end crawling of LinkedIn job postings.

    The scraper uses a Selenium Chrome ``WebDriver`` to interact with the
    LinkedIn jobs search interface and delegates HTML parsing to the ``parser``
    module and data persistence to a ``JobStorage`` instance.

    Attributes:
        driver (webdriver.Chrome): Active Selenium Chrome WebDriver used for
            all browser interactions.
        storage (JobStorage): Storage handler that writes scraped records to CSV
            in real time.
        delay_min (float): Lower bound (in seconds) of the per-job random delay.
        delay_max (float): Upper bound (in seconds) of the per-job random delay.
    """

    def __init__(
        self,
        driver: webdriver.Chrome,
        storage: JobStorage,
        delay_min: float = 2.0,
        delay_max: float = 4.0,
    ) -> None:
        """
        Initialises the scraper with a browser driver and storage backend.

        Args:
            driver (webdriver.Chrome): A ready-to-use Selenium Chrome WebDriver.
                Should be initialised using :func:`driver_factory.create_driver`
                to ensure anti-detection flags are applied.
            storage (JobStorage): An open ``JobStorage`` context for saving job
                records.  The caller is responsible for opening and closing this
                context (typically via a ``with`` statement).
            delay_min (float): Minimum number of seconds to pause between
                consecutive job card interactions.  Defaults to ``2.0``.
            delay_max (float): Maximum number of seconds to pause between
                consecutive job card interactions.  Defaults to ``4.0``.

        Returns:
            None

        Raises:
            None
        """
        self.driver = driver
        self.storage = storage
        self.delay_min = delay_min
        self.delay_max = delay_max

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _sleep_jitter(self, multiplier: float = 1.0) -> None:
        """
        Pauses execution for a randomised duration to mimic human browsing.

        The sleep duration is sampled uniformly from
        ``[delay_min * multiplier, delay_max * multiplier]``.

        Args:
            multiplier (float): Scaling factor applied to both bounds.  Use
                values greater than ``1.0`` for longer pauses (e.g. after
                page navigation) and values less than ``1.0`` for shorter
                micro-pauses.  Defaults to ``1.0``.

        Returns:
            None

        Raises:
            None
        """
        sleep_time = random.uniform(self.delay_min, self.delay_max) * multiplier
        time.sleep(sleep_time)

    def _scroll_job_feed(self, max_scrolls: int = 5) -> None:
        """
        Scrolls the jobs list container downward in steps to trigger lazy-loaded
        job cards.

        LinkedIn's search results list renders job cards incrementally as the
        user scrolls.  This method first attempts to find the scrollable inner
        container (``SELECTORS["job_list_container"]``) and scrolls it
        directly.  If no container is found it falls back to scrolling the
        browser window with ``window.scrollBy``.

        Between each scroll step any visible overlay modals are dismissed via
        :meth:`dismiss_modals`.

        Args:
            max_scrolls (int): Number of scroll steps to perform.  Each step
                moves the view 800 px downward.  Defaults to ``5``.

        Returns:
            None

        Raises:
            None: All Selenium exceptions are caught silently; if scrolling
            fails for any reason the method returns without raising.
        """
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
        for _ in range(max_scrolls):
            if container:
                self.driver.execute_script(
                    "arguments[0].scrollTop = arguments[0].scrollTop + 800;",
                    container,
                )
            else:
                self.driver.execute_script("window.scrollBy(0, 800);")

            time.sleep(1.2)
            self.dismiss_modals()

    def _get_job_cards(self) -> List[WebElement]:
        """
        Finds and returns all visible job card ``WebElement`` objects on the
        currently loaded search-results page.

        Iterates through the selector fallback chain in
        ``SELECTORS["job_card"]`` and returns the first non-empty list of
        matching elements found.

        Args:
            None

        Returns:
            List[WebElement]: A list of Selenium ``WebElement`` objects, one per
            job card.  Returns an empty list when no cards are found or when all
            selector attempts fail.

        Raises:
            None: Selector failures are caught and skipped silently.
        """
        for selector in SELECTORS["job_card"]:
            try:
                cards = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if cards:
                    return cards
            except Exception:
                continue
        return []

    def _expand_description(self) -> None:
        """
        Clicks the "Show more" button in the job detail pane to reveal the full
        job description when it has been truncated by LinkedIn.

        Tries each selector in ``SELECTORS["show_more_button"]`` in order and
        clicks the first visible button found using JavaScript to avoid
        ``ElementClickInterceptedException``.  Stops immediately after the first
        successful click.

        Args:
            None

        Returns:
            None

        Raises:
            None: All Selenium exceptions are caught and silently ignored.
        """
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
        """
        Scrolls a job card into the viewport and clicks it to load the job
        details in the side pane.

        The method first scrolls the card to the centre of the viewport, then
        attempts to click the card's primary title link using the selectors in
        ``SELECTORS["job_card_clickable"]``.  If no clickable child link is
        found it falls back to clicking the card element itself.  Both regular
        clicks and JavaScript-based clicks are attempted to handle
        ``ElementClickInterceptedException`` caused by overlay elements.

        Args:
            card (WebElement): A Selenium ``WebElement`` representing a single
                job card in the search results list.

        Returns:
            bool: ``True`` if the click was executed successfully (regardless
            of whether the detail pane actually updated).  ``False`` if an
            unrecoverable error prevented any click attempt.

        Raises:
            None: All Selenium exceptions are caught internally; failures result
            in ``False`` being returned.
        """
        try:
            self.driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});", card
            )
            time.sleep(0.3)

            for selector in SELECTORS["job_card_clickable"]:
                links = card.find_elements(By.CSS_SELECTOR, selector)
                if links and links[0].is_displayed():
                    try:
                        links[0].click()
                        return True
                    except (ElementClickInterceptedException, Exception):
                        self.driver.execute_script(
                            "arguments[0].click();", links[0]
                        )
                        return True

            try:
                card.click()
                return True
            except Exception:
                self.driver.execute_script("arguments[0].click();", card)
                return True

        except Exception as e:
            logger.debug(f"Error clicking job card: {e}")
            return False

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def dismiss_modals(self) -> None:
        """
        Attempts to close any sign-in banners, cookie consent popups, or
        overlay modals that might obscure the job listings.

        Iterates through each selector in ``SELECTORS["sign_in_dismiss"]``
        and clicks every visible dismiss/close button it finds.  A short pause
        is applied after each click to allow the modal to animate out.

        Args:
            None

        Returns:
            None

        Raises:
            None: All Selenium exceptions are caught silently; if no modal
            is present the method returns without doing anything.
        """
        try:
            for selector in SELECTORS["sign_in_dismiss"]:
                dismiss_buttons = self.driver.find_elements(
                    By.CSS_SELECTOR, selector
                )
                for btn in dismiss_buttons:
                    if btn.is_displayed():
                        btn.click()
                        time.sleep(0.5)
        except Exception:
            pass

    def _wait_for_matching_detail(self, card_data: Dict[str, Any]) -> Dict[str, Any]:
        """Waits until the detail pane belongs to the selected job card.

        Args:
            card_data (Dict[str, Any]): Card fields used to identify the
                selected job by title.

        Returns:
            Dict[str, Any]: Parsed detail fields for the selected job, or an
                empty dictionary if the pane did not update in time.

        Raises:
            None: A timeout is logged and represented as an empty dictionary.
        """
        card_title = str(card_data.get("title", "")).strip().lower()
        # Some current search cards append the company name to the title.
        expected_title = card_title.split(" @ ", maxsplit=1)[0].strip()
        expected_company = str(card_data.get("company", "")).strip().lower()

        def detail_matches_card(_driver: webdriver.Chrome) -> Any:
            """Returns parsed details only after the selected title is visible.

            Args:
                _driver (webdriver.Chrome): Active browser driver.

            Returns:
                Dict[str, Any] | bool: Parsed detail fields on a title match;
                    otherwise ``False`` so WebDriverWait keeps polling.

            Raises:
                None: Parsing failures are treated as a not-yet-loaded pane.
            """
            try:
                details = parser.parse_detail_pane(_driver)
            except Exception:
                return False

            detail_title = str(details.get("title", "")).strip().lower()
            detail_company = str(details.get("company", "")).strip().lower()
            title_matches = bool(
                detail_title
                and expected_title
                and detail_title == expected_title
            )
            company_matches = bool(
                not expected_company
                or not detail_company
                or detail_company == expected_company
            )
            if title_matches and company_matches:
                return details
            return False

        try:
            return WebDriverWait(self.driver, 10, poll_frequency=0.25).until(
                detail_matches_card
            )
        except TimeoutException:
            logger.warning(
                "Detail pane did not load for job title %r; saving card fields only.",
                card_data.get("title", ""),
            )
            return {}

    def scrape_current_job_details(
        self,
        card_data: Dict[str, Any],
        detail_clicked: bool = True,
    ) -> Dict[str, Any]:
        """
        Expands the job description in the currently active detail pane, extracts
        all available fields, and merges them with the card-level data.

        Card-level data (title, company, location, job_url) is used as the
        base.  Fields extracted from the detail pane overwrite card fields
        whenever the detail value is non-empty, ensuring the richest available
        value is retained for every key.

        A fallback job URL is constructed from the job ID if neither the card
        nor the detail pane provided one.

        Args:
            card_data (Dict[str, Any]): Dictionary of list-level fields already
                extracted by :func:`parser.parse_job_element` for the current
                card.  Must contain at least ``"job_id"`` for the URL fallback
                to work.
            detail_clicked (bool): Whether the card click succeeded. When
                ``False``, detail parsing is skipped to avoid merging fields
                from a previously selected job. Defaults to ``True``.

        Returns:
            Dict[str, Any]: A merged dictionary containing all available fields
            from both the card and the detail pane.  Keys match the column
            names in ``storage.FIELDNAMES``.

        Raises:
            None: Parsing exceptions inside :func:`parser.parse_detail_pane`
            are handled by that function and result in empty strings for the
            affected fields.
        """
        merged = dict(card_data)
        details: Dict[str, Any] = {}
        if detail_clicked:
            details = self._wait_for_matching_detail(card_data)
            if details:
                self._expand_description()
                # Reparse after expansion to capture the full description.
                details = parser.parse_detail_pane(self.driver)

        for key, value in details.items():
            if value:
                merged[key] = value

        if not merged.get("job_url") and merged.get("job_id"):
            merged["job_url"] = (
                f"https://www.linkedin.com/jobs/view/{merged['job_id']}/"
            )

        return merged

    def go_to_next_page(self, current_page: int) -> bool:
        """
        Navigates to the next page of LinkedIn job search results.

        Two strategies are attempted in order:

        1. **Next-button click** – looks for a "next page" button using the
           selectors in ``SELECTORS["pagination_next"]`` and clicks the first
           enabled, visible match.
        2. **Numbered page button** – scans the pagination bar for a button
           whose visible text matches ``current_page + 1`` and clicks it.

        A 3-second pause is applied after a successful navigation to allow the
        next page's job cards to render.

        Args:
            current_page (int): The 1-based index of the page that is currently
                displayed.

        Returns:
            bool: ``True`` if navigation to the next page was initiated
            successfully.  ``False`` if no next-page button could be found or
            clicked (indicating the last page of results has been reached).

        Raises:
            None: All Selenium exceptions are caught internally.
        """
        for selector in SELECTORS["pagination_next"]:
            try:
                buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                for btn in buttons:
                    if btn.is_displayed() and btn.is_enabled():
                        self.driver.execute_script(
                            "arguments[0].scrollIntoView({block: 'center'});", btn
                        )
                        time.sleep(0.5)
                        self.driver.execute_script("arguments[0].click();", btn)
                        logger.info("Navigated to next page using next button.")
                        time.sleep(3.0)
                        return True
            except Exception:
                continue

        next_page_num = current_page + 1
        try:
            page_buttons = self.driver.find_elements(
                By.CSS_SELECTOR, "ul.artdeco-pagination__pages button"
            )
            for btn in page_buttons:
                if btn.text.strip() == str(next_page_num):
                    self.driver.execute_script(
                        "arguments[0].scrollIntoView({block: 'center'});", btn
                    )
                    time.sleep(0.5)
                    self.driver.execute_script("arguments[0].click();", btn)
                    logger.info(
                        f"Navigated to page {next_page_num} using page number button."
                    )
                    time.sleep(3.0)
                    return True
        except Exception:
            pass

        return False

    def scrape(self, search_url: str, limit: int = 25) -> int:
        """
        Executes the full crawling loop for a LinkedIn job search URL.

        The method navigates to ``search_url``, then enters a pagination loop
        that scrolls the results list, clicks each job card, extracts details,
        and saves records to ``self.storage`` in real time.  The loop
        terminates when ``limit`` unique jobs have been saved or no further
        pages are available.

        Progress is printed to ``stdout`` after each job so the user can monitor
        the scrape interactively.

        Args:
            search_url (str): A fully qualified LinkedIn job search URL.  Can
                be generated by :func:`config.build_search_url` or copied
                directly from the browser address bar.
            limit (int): Maximum number of unique jobs to scrape.  The scraper
                stops as soon as this many new records have been saved to
                storage.  Defaults to ``25``.

        Returns:
            int: The total number of unique job records saved to storage during
            this call.  May be less than ``limit`` if LinkedIn returned fewer
            results.

        Raises:
            selenium.common.exceptions.WebDriverException: Propagated if the
                browser becomes unreachable (e.g. Chrome crashes).
            KeyboardInterrupt: Propagated if the user presses ``Ctrl+C``; any
                jobs scraped before the interrupt are already safely persisted.
        """
        logger.info(f"Navigating to search URL: {search_url}")
        self.driver.get(search_url)
        time.sleep(3.0)
        self.dismiss_modals()

        total_scraped = 0
        current_page = 1
        max_pages = 25

        while total_scraped < limit and current_page <= max_pages:
            print(
                f"\n--- Scraping Page {current_page} "
                f"(Progress: {total_scraped}/{limit} jobs) ---"
            )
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
                    card_data = parser.parse_job_element(self.driver, card)
                    card_job_id = card_data.get("job_id")

                    if card_job_id and card_job_id in self.storage.seen_ids:
                        logger.info(
                            f"[{total_scraped + 1}/{limit}] "
                            f"Job ID {card_job_id} already saved. Skipping."
                        )
                        continue

                    clicked = self._click_card(card)
                    if clicked:
                        time.sleep(1.2)

                    full_job = self.scrape_current_job_details(
                        card_data,
                        detail_clicked=clicked,
                    )

                    title = full_job.get("title") or "Untitled Job"
                    company = full_job.get("company") or "Unknown Company"
                    location = full_job.get("location") or "N/A"

                    saved = self.storage.add_job(full_job)
                    if saved:
                        total_scraped += 1
                        print(
                            f"[{total_scraped}/{limit}] "
                            f"Scraped: {title} | {company} ({location})"
                        )
                    else:
                        print(f"[-] Duplicate skipped: {title} | {company}")

                    self._sleep_jitter()

                except StaleElementReferenceException:
                    logger.debug("Card element became stale, continuing...")
                    continue
                except Exception as e:
                    logger.warning(f"Error processing card {idx + 1}: {e}")
                    continue

            if total_scraped >= limit:
                break

            has_next = self.go_to_next_page(current_page)
            if not has_next:
                logger.info("No further pages found. Scraping complete.")
                break

            current_page += 1

        print(f"\n[✓] Scraping finished! Total jobs scraped: {total_scraped}")
        return total_scraped
