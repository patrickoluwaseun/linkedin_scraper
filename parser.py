"""
Parser module for extracting structured job data from LinkedIn DOM and raw HTML.

This module provides a hierarchy of pure parsing functions that operate on either:

* **Live Selenium WebElements** – the browser's current rendered DOM is read
  via ``element.get_attribute("outerHTML")`` and then handed off to
  BeautifulSoup for structured extraction.
* **Static BeautifulSoup objects** – useful for offline unit-testing or when
  the full page source has already been captured.

The parsing strategy is *resilient*: every field lookup tries multiple CSS
selectors in priority order so that minor LinkedIn DOM updates are handled
gracefully with no code changes required.

Extracted fields are returned as plain Python ``dict`` objects so they remain
fully serialisable by the storage layer.
"""

import re
import logging
from typing import Dict, Any, Optional

from bs4 import BeautifulSoup
from selenium.webdriver.remote.webelement import WebElement

from config import SELECTORS

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Text Cleaning Utilities
# ---------------------------------------------------------------------------

def clean_text(text: Optional[str]) -> str:
    """
    Normalises multi-line raw text scraped from HTML elements.

    Performs the following transformations in order:

    1. Returns an empty string immediately if ``text`` is ``None`` or falsy.
    2. Replaces non-breaking space characters (``\\xa0``) with a regular space.
    3. Strips leading and trailing whitespace from every line.
    4. Removes blank lines, collapsing the content into a compact multi-line
       string.

    This function is intended for long-form fields such as job descriptions
    where preserving paragraph breaks (newlines) is desirable.

    Args:
        text (Optional[str]): Raw text content extracted from an HTML element,
            or ``None``.

    Returns:
        str: A cleaned, compact multi-line string.  Returns ``""`` when
        ``text`` is ``None`` or empty.

    Raises:
        None
    """
    if not text:
        return ""
    text = text.replace("\xa0", " ")
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def clean_inline_text(text: Optional[str]) -> str:
    """
    Normalises a single-line string extracted from an HTML element.

    Performs the following transformations:

    1. Returns an empty string immediately if ``text`` is ``None`` or falsy.
    2. Replaces non-breaking space characters (``\\xa0``) with a regular space.
    3. Strips leading and trailing whitespace.
    4. Collapses consecutive whitespace characters (tabs, multiple spaces) into
       a single space using a regular expression.

    This function is intended for compact fields such as job titles, company
    names, and location strings where internal newlines should not be preserved.

    Args:
        text (Optional[str]): Raw text content from a single-line HTML element,
            or ``None``.

    Returns:
        str: A clean, single-line string with normalised whitespace.  Returns
        ``""`` when ``text`` is ``None`` or empty.

    Raises:
        None
    """
    if not text:
        return ""
    text = text.replace("\xa0", " ").strip()
    return re.sub(r"\s+", " ", text)


# ---------------------------------------------------------------------------
# Job ID Extraction
# ---------------------------------------------------------------------------

def extract_job_id(element_or_url: str) -> str:
    """
    Extracts a numeric LinkedIn job ID from a URN, URL, or query string.

    The function tries several pattern-matching strategies in order of
    specificity:

    1. **Query parameter** – ``currentJobId=<digits>`` (used in search URLs).
    2. **URL path segment** – ``/view/<optional-slug>-<digits>`` (canonical
       job-view URLs).
    3. **URN format** – ``urn:li:jobPosting:<digits>``.
    4. **Fallback** – any standalone sequence of 8–12 digits in the string.

    Args:
        element_or_url (str): A string that may contain a LinkedIn job ID in
            any of the formats described above.  Typical inputs include:

            * ``"urn:li:jobPosting:3847291048"``
            * ``"https://www.linkedin.com/jobs/view/senior-python-3847291048"``
            * ``"https://www.linkedin.com/jobs/search/?currentJobId=3847291048"``

    Returns:
        str: The extracted numeric job ID as a string (e.g. ``"3847291048"``).
        Returns an empty string ``""`` when no valid ID pattern is found or
        when ``element_or_url`` is falsy.

    Raises:
        None
    """
    if not element_or_url:
        return ""

    match = re.search(r"currentJobId=(\d+)", element_or_url)
    if match:
        return match.group(1)

    match = re.search(r"/view/(?:[a-zA-Z0-9\-_]+?-)?(\d+)", element_or_url)
    if match:
        return match.group(1)

    match = re.search(r"jobPosting:(\d+)", element_or_url)
    if match:
        return match.group(1)

    match = re.search(r"\b(\d{8,12})\b", element_or_url)
    if match:
        return match.group(1)

    return ""


# ---------------------------------------------------------------------------
# Job Card Parser
# ---------------------------------------------------------------------------

def parse_job_card_soup(card_soup: BeautifulSoup) -> Dict[str, Any]:
    """
    Extracts list-level job data from a BeautifulSoup element representing a
    single job card in the LinkedIn search results list.

    Job cards contain a limited set of fields.  Full details (description,
    criteria, etc.) are only available after clicking through to the detail
    pane and are captured separately by :func:`parse_job_details_soup`.

    Selector fallback chains are used for every field so that minor LinkedIn
    DOM changes do not break extraction.

    Args:
        card_soup (BeautifulSoup): A BeautifulSoup object (or ``Tag``) wrapping
            the outer HTML of a single job card ``<li>`` or ``<div>`` element.

    Returns:
        Dict[str, Any]: A dictionary with the following keys:

        * ``"job_id"`` (str): Numeric LinkedIn job ID, or ``""`` if not found.
        * ``"title"`` (str): Job title text, or ``""`` if not found.
        * ``"company"`` (str): Company name, or ``""`` if not found.
        * ``"company_url"`` (str): Absolute URL to the company's LinkedIn page,
          or ``""`` if not found.
        * ``"location"`` (str): Job location string, or ``""`` if not found.
        * ``"date_posted"`` (str): Relative posting time (e.g. ``"2 days ago"``),
          or ``""`` if not found.
        * ``"job_url"`` (str): Direct link to the job posting (query-string
          stripped), or ``""`` if not found.

    Raises:
        None: All parsing errors are handled gracefully; missing data is
        represented as empty strings.
    """
    data: Dict[str, Any] = {
        "job_id": "",
        "title": "",
        "company": "",
        "company_url": "",
        "location": "",
        "date_posted": "",
        "job_url": "",
    }

    # --- Job ID ---
    component_key = str(card_soup.get("componentkey", ""))
    data_urn = (
        card_soup.get("data-entity-urn", "")
        or card_soup.get("data-occludable-job-id", "")
    )
    data["job_id"] = extract_job_id(str(data_urn))
    if not data["job_id"] and component_key.startswith("job-card-component-ref-"):
        data["job_id"] = extract_job_id(component_key)

    # --- Title & Job URL ---
    link_el = (
        card_soup.select_one("a.job-card-list__title--link")
        or card_soup.select_one("a.job-card-container__link")
        or card_soup.select_one("a.base-card__full-link")
        or card_soup.select_one("a[href*='/jobs/view/']")
    )
    if link_el:
        data["title"] = clean_inline_text(link_el.get_text())
        href = link_el.get("href", "")
        if href:
            if not href.startswith("http"):
                href = f"https://www.linkedin.com{href}"
            data["job_url"] = href.split("?")[0]
            if not data["job_id"]:
                data["job_id"] = extract_job_id(href)

    # Fallback title lookup when the link element had no text
    if not data["title"]:
        title_el = (
            card_soup.select_one(".job-card-list__title")
            or card_soup.select_one("h3.base-search-card__title")
            or card_soup.select_one("h3")
        )
        if title_el:
            data["title"] = clean_inline_text(title_el.get_text())

    # Current search cards expose fields as ordered text blocks without stable
    # semantic classes. The first block is the title, followed by company and location.
    if not data["title"] or not data["company"] or not data["location"]:
        paragraphs = card_soup.find_all("p")
        values = []
        for paragraph in paragraphs:
            hidden_title = paragraph.select_one("span[aria-hidden='true']")
            value = clean_inline_text(
                hidden_title.get_text() if hidden_title else paragraph.get_text()
            )
            if value and value not in values:
                values.append(value)
        if values:
            data["title"] = data["title"] or values[0]
            data["company"] = data["company"] or (values[1] if len(values) > 1 else "")
            data["location"] = data["location"] or (values[2] if len(values) > 2 else "")

    # --- Company & Company URL ---
    company_el = (
        card_soup.select_one(".job-card-container__primary-description")
        or card_soup.select_one(".job-card-container__company-name")
        or card_soup.select_one("h4.base-search-card__subtitle")
        or card_soup.select_one(".artdeco-entity-lockup__subtitle")
    )
    if company_el:
        data["company"] = clean_inline_text(company_el.get_text())
        if company_el.name == "a":
            href = company_el.get("href", "")
            data["company_url"] = href.split("?")[0] if href else ""
        else:
            comp_link = company_el.find("a")
            if comp_link and comp_link.get("href"):
                data["company_url"] = comp_link.get("href").split("?")[0]

    # --- Location ---
    loc_el = (
        card_soup.select_one(".job-search-card__location")
        or card_soup.select_one(".job-card-container__metadata-item")
        or card_soup.select_one("span.job-search-card__location")
    )
    if loc_el:
        data["location"] = clean_inline_text(loc_el.get_text())

    # --- Date Posted ---
    time_el = (
        card_soup.select_one("time.job-search-card__listdate")
        or card_soup.find("time")
    )
    if time_el:
        data["date_posted"] = clean_inline_text(time_el.get_text())

    # The current React search cards expose their ID in ``componentkey`` but
    # may not include a job link. Build the canonical URL from that ID so the
    # card still has a stable public link.
    if not data["job_url"] and data["job_id"]:
        data["job_url"] = (
            f"https://www.linkedin.com/jobs/view/{data['job_id']}/"
        )

    return data


# ---------------------------------------------------------------------------
# Job Detail Pane Parser
# ---------------------------------------------------------------------------

def parse_job_details_soup(soup: BeautifulSoup) -> Dict[str, Any]:
    """
    Extracts the full set of job details from a BeautifulSoup object that
    represents the job detail pane or a standalone job-view page.

    This function handles both the **authenticated unified-top-card** layout
    (visible when logged into LinkedIn) and the **public guest topcard** layout
    (visible without authentication), applying layout-specific selectors in
    the correct priority order.

    Args:
        soup (BeautifulSoup): A BeautifulSoup object wrapping the HTML of the
            detail pane container or the full page source.  Ideally narrowed to
            the detail pane container to improve accuracy, but the full page
            source is also acceptable.

    Returns:
        Dict[str, Any]: A dictionary with the following keys:

        * ``"title"`` (str): Job title.
        * ``"company"`` (str): Hiring company name.
        * ``"company_url"`` (str): LinkedIn company page URL.
        * ``"location"`` (str): City, region, or country.
        * ``"date_posted"`` (str): Relative posting timestamp
          (e.g. ``"3 days ago"``).
        * ``"workplace_type"`` (str): ``"Remote"``, ``"Hybrid"``, or
          ``"On-site"``.
        * ``"employment_type"`` (str): e.g. ``"Full-time"``, ``"Contract"``.
        * ``"seniority_level"`` (str): e.g. ``"Mid-Senior level"``.
        * ``"job_function"`` (str): Functional area tag
          (e.g. ``"Information Technology"``).
        * ``"industries"`` (str): Industry tag (e.g. ``"Software Development"``).
        * ``"applicants_count"`` (str): Applicant count string
          (e.g. ``"Over 100 applicants"``).
        * ``"easy_apply"`` (str): ``"Yes"`` or ``"No"``.
        * ``"description"`` (str): Full cleaned plain-text job description.

        Fields that cannot be extracted are returned as ``""`` (or ``"No"``
        for ``easy_apply``).

    Raises:
        None: All parsing errors are handled gracefully; missing fields are
        represented as empty strings.
    """
    details: Dict[str, Any] = {
        "title": "",
        "company": "",
        "company_url": "",
        "location": "",
        "date_posted": "",
        "workplace_type": "",
        "employment_type": "",
        "seniority_level": "",
        "job_function": "",
        "industries": "",
        "applicants_count": "",
        "easy_apply": "No",
        "description": "",
    }

    # --- Title ---
    title_el = (
        soup.select_one("h1.job-details-jobs-unified-top-card__job-title")
        or soup.select_one(".jobs-unified-top-card__job-title")
        or soup.select_one("h1.top-card-layout__title")
        or soup.select_one("h2.topcard__title")
        or soup.select_one(".topcard__title")
        or soup.select_one(".job-details-jobs-unified-top-card__title-container")
        or soup.select_one("h1")
    )
    if title_el:
        details["title"] = clean_inline_text(title_el.get_text())

    # --- Company & Company URL ---
    comp_el = (
        soup.select_one(".job-details-jobs-unified-top-card__company-name a")
        or soup.select_one(".jobs-unified-top-card__company-name a")
        or soup.select_one(".job-details-jobs-unified-top-card__company-name")
        or soup.select_one(".jobs-unified-top-card__company-name")
        or soup.select_one("a.topcard__org-name-link")
    )
    if comp_el:
        details["company"] = clean_inline_text(comp_el.get_text())
        if comp_el.name == "a" and comp_el.get("href"):
            details["company_url"] = comp_el["href"].split("?")[0]

    # --- Public layout: topcard bullet spans ---
    # Each bullet span may contain location, date, applicants, or workplace type
    flavor_bullets = soup.select(".topcard__flavor--bullet")
    for fb in flavor_bullets:
        fb_text = clean_inline_text(fb.get_text())
        if not fb_text:
            continue
        fb_lower = fb_text.lower()
        if "applicant" in fb_lower:
            details["applicants_count"] = fb_text
        elif any(term in fb_lower for term in ["ago", "reposted", "posted"]):
            details["date_posted"] = fb_text
        elif any(w in fb_lower for w in ["remote", "on-site", "hybrid"]):
            details["workplace_type"] = fb_text
        elif not details["location"] and fb_text != details["company"]:
            details["location"] = fb_text

    # --- Public layout: explicit time-ago and applicants spans ---
    time_ago_el = (
        soup.select_one(".posted-time-ago__text")
        or soup.select_one("span.posted-time-ago__text")
    )
    if time_ago_el:
        details["date_posted"] = clean_inline_text(time_ago_el.get_text())

    num_app_el = soup.select_one(".num-applicants__caption")
    if num_app_el:
        details["applicants_count"] = clean_inline_text(num_app_el.get_text())

    # --- Authenticated layout: unified primary-description container ---
    primary_info_container = (
        soup.select_one(
            ".job-details-jobs-unified-top-card__primary-description-container"
        )
        or soup.select_one(".jobs-unified-top-card__primary-description")
    )
    if primary_info_container:
        container_text = primary_info_container.get_text(separator=" · ")
        parts = [
            clean_inline_text(p)
            for p in container_text.split("·")
            if clean_inline_text(p)
        ]
        for part in parts:
            part_lower = part.lower()
            if (
                any(term in part_lower for term in ["ago", "reposted", "posted"])
                and not details["date_posted"]
            ):
                details["date_posted"] = part
            elif "applicant" in part_lower and not details["applicants_count"]:
                details["applicants_count"] = part
            elif (
                any(w in part_lower for w in ["remote", "on-site", "hybrid"])
                and not details["workplace_type"]
            ):
                details["workplace_type"] = part
            elif not details["location"] and part != details["company"]:
                details["location"] = part

    # Fallback: explicit workplace-type badge
    if not details["workplace_type"]:
        workplace_el = soup.select_one(
            ".job-details-jobs-unified-top-card__workplace-type"
        )
        if workplace_el:
            details["workplace_type"] = clean_inline_text(workplace_el.get_text())

    # Fallback: single location bullet
    if not details["location"]:
        loc_el = soup.select_one(".job-details-jobs-unified-top-card__bullet")
        if loc_el and clean_inline_text(loc_el.get_text()) != details["company"]:
            details["location"] = clean_inline_text(loc_el.get_text())

    # --- Easy Apply detection ---
    easy_apply_btn = (
        soup.select_one("button.jobs-apply-button")
        or soup.select_one("button[aria-label*='Easy Apply']")
        or soup.select_one(".jobs-apply-button--top-card")
    )
    if easy_apply_btn and "easy apply" in easy_apply_btn.get_text().lower():
        details["easy_apply"] = "Yes"

    # --- Job insight tags (authenticated layout) ---
    insight_items = (
        soup.select(".job-details-jobs-unified-top-card__job-insight")
        or soup.select(".jobs-unified-top-card__job-insight")
        or soup.select(".description__job-criteria-item")
    )
    for item in insight_items:
        text = clean_inline_text(item.get_text())
        text_lower = text.lower()

        for emp_type in ["full-time", "part-time", "contract", "temporary", "internship"]:
            if emp_type in text_lower:
                details["employment_type"] = emp_type.capitalize()
                break

        for sen in [
            "entry level", "mid-senior level", "associate",
            "director", "executive", "internship",
        ]:
            if sen in text_lower:
                details["seniority_level"] = sen.title()
                break

        for wt in ["remote", "hybrid", "on-site"]:
            if wt in text_lower and not details["workplace_type"]:
                details["workplace_type"] = wt.capitalize()

    # --- Structured criteria list (public layout) ---
    criteria_items = soup.select(".description__job-criteria-item")
    for item in criteria_items:
        header = item.select_one(".description__job-criteria-subheader")
        val = item.select_one(".description__job-criteria-text")
        if header and val:
            h_text = header.get_text().lower().strip()
            v_text = clean_inline_text(val.get_text())
            if "seniority" in h_text:
                details["seniority_level"] = v_text
            elif "employment" in h_text:
                details["employment_type"] = v_text
            elif "function" in h_text:
                details["job_function"] = v_text
            elif "industr" in h_text:
                details["industries"] = v_text

    # --- Full job description ---
    desc_el = (
        soup.select_one("#job-details")
        or soup.select_one(".jobs-description__content")
        or soup.select_one(".jobs-description-content__text")
        or soup.select_one(".jobs-box__html-content")
        or soup.select_one(".show-more-less-html__markup")
    )
    if desc_el:
        details["description"] = clean_text(desc_el.get_text())

    return details


# ---------------------------------------------------------------------------
# Selenium-backed entry points
# ---------------------------------------------------------------------------

def parse_job_element(driver, card_element: WebElement) -> Dict[str, Any]:
    """
    Extracts list-level job data from a live Selenium ``WebElement`` representing
    a single job card.

    The element's outer HTML is retrieved from the browser, parsed with
    BeautifulSoup, and passed to :func:`parse_job_card_soup`.

    Args:
        driver: An active Selenium ``WebDriver`` instance.  Currently unused
            directly but retained for interface consistency and future use
            (e.g. executing JavaScript on the element).
        card_element (WebElement): A Selenium ``WebElement`` corresponding to a
            single job card ``<li>`` or ``<div>`` in the search results list.

    Returns:
        Dict[str, Any]: A dictionary with the same structure as the return value
        of :func:`parse_job_card_soup`.  Fields that cannot be extracted are
        returned as empty strings.

    Raises:
        selenium.common.exceptions.StaleElementReferenceException: If the element
            has become detached from the DOM before ``outerHTML`` can be read.
            The caller (``LinkedInJobScraper.scrape``) is responsible for
            handling this exception.
    """
    html = card_element.get_attribute("outerHTML")
    soup = BeautifulSoup(html, "html.parser")
    return parse_job_card_soup(soup)


def parse_detail_pane(driver) -> Dict[str, Any]:
    """
    Extracts full job details from the currently rendered detail pane by
    reading the live page source via the Selenium driver.

    The function reads the full ``driver.page_source``, then attempts to narrow
    the search scope to the detail pane container using the selector chain
    defined in ``SELECTORS["detail_container"]``.  If no container is found the
    entire page soup is used as a fallback.

    Args:
        driver: An active Selenium ``WebDriver`` instance whose current page
            contains a rendered LinkedIn job detail pane.

    Returns:
        Dict[str, Any]: A dictionary with the same structure as the return value
        of :func:`parse_job_details_soup`.  Fields that cannot be extracted are
        returned as empty strings (or ``"No"`` for ``easy_apply``).

    Raises:
        None: HTML parsing errors from BeautifulSoup are handled gracefully;
        missing fields are represented as empty strings.
    """
    html = driver.page_source
    soup = BeautifulSoup(html, "html.parser")

    # Narrow scope to the detail pane container when possible
    container = None
    for selector in SELECTORS["detail_container"]:
        c = soup.select_one(selector)
        if c:
            container = c
            break

    target_soup = container if container else soup
    return parse_job_details_soup(target_soup)
