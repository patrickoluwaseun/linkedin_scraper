"""
Parser module for extracting job data from LinkedIn DOM and HTML.
Supports both live Selenium WebElements and BeautifulSoup HTML parsing.
"""

import re
import logging
from typing import Dict, Any, Optional
from bs4 import BeautifulSoup
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.common.by import By

from config import SELECTORS

logger = logging.getLogger(__name__)


def clean_text(text: Optional[str]) -> str:
    """Cleans up raw text: removes excessive whitespace, non-breaking spaces, and empty lines."""
    if not text:
        return ""
    text = text.replace("\xa0", " ")
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def clean_inline_text(text: Optional[str]) -> str:
    """Cleans up single-line strings by collapsing multiple spaces."""
    if not text:
        return ""
    text = text.replace("\xa0", " ").strip()
    return re.sub(r"\s+", " ", text)


def extract_job_id(element_or_url: str) -> str:
    """
    Extracts a numeric or URN job ID from a string, URN, or URL.
    Examples:
      - 'urn:li:jobPosting:3847291048' -> '3847291048'
      - 'https://www.linkedin.com/jobs/view/3847291048/' -> '3847291048'
      - 'currentJobId=3847291048' -> '3847291048'
    """
    if not element_or_url:
        return ""

    # Check for direct numeric ID in URL or query param
    match = re.search(r"currentJobId=(\d+)", element_or_url)
    if match:
        return match.group(1)

    match = re.search(r"/view/(?:[a-zA-Z0-9\-_]+-)?(\d+)", element_or_url)
    if match:
        return match.group(1)

    match = re.search(r"jobPosting:(\d+)", element_or_url)
    if match:
        return match.group(1)

    # Any 8-12 digit sequence
    match = re.search(r"\b(\d{8,12})\b", element_or_url)
    if match:
        return match.group(1)

    return ""


def parse_job_card_soup(card_soup: BeautifulSoup) -> Dict[str, Any]:
    """
    Parses a job card from a BeautifulSoup element.
    """
    data = {
        "job_id": "",
        "title": "",
        "company": "",
        "company_url": "",
        "location": "",
        "date_posted": "",
        "job_url": "",
    }

    # Extract Job ID
    data_urn = card_soup.get("data-entity-urn", "") or card_soup.get("data-occludable-job-id", "")
    data["job_id"] = extract_job_id(str(data_urn))

    # Title & Link
    link_el = (
        card_soup.select_one("a.job-card-list__title--link")
        or card_soup.select_one("a.job-card-container__link")
        or card_soup.select_one("a.base-card__full-link")
        or card_soup.select_one("a[href*='/jobs/view/']")
    )
    if link_el:
        title_text = link_el.get_text()
        data["title"] = clean_inline_text(title_text)
        href = link_el.get("href", "")
        if href:
            if not href.startswith("http"):
                href = f"https://www.linkedin.com{href}"
            data["job_url"] = href.split("?")[0]
            if not data["job_id"]:
                data["job_id"] = extract_job_id(href)

    if not data["title"]:
        title_el = card_soup.select_one(".job-card-list__title") or card_soup.select_one("h3.base-search-card__title") or card_soup.select_one("h3")
        if title_el:
            data["title"] = clean_inline_text(title_el.get_text())

    # Company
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

    # Location (prefer direct location span)
    loc_el = (
        card_soup.select_one(".job-search-card__location")
        or card_soup.select_one(".job-card-container__metadata-item")
        or card_soup.select_one("span.job-search-card__location")
    )
    if loc_el:
        data["location"] = clean_inline_text(loc_el.get_text())

    # Date posted
    time_el = card_soup.select_one("time.job-search-card__listdate") or card_soup.find("time")
    if time_el:
        data["date_posted"] = clean_inline_text(time_el.get_text())

    return data


def parse_job_details_soup(soup: BeautifulSoup) -> Dict[str, Any]:
    """
    Parses full job details from the job detail pane HTML using BeautifulSoup.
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

    # Title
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

    # Company & Company URL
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

    # Primary Top Card Info (Location, Date, Applicants, Workplace Type)
    # Check public layout topcard flavors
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

    # Check posted time ago text
    time_ago_el = soup.select_one(".posted-time-ago__text") or soup.select_one("span.posted-time-ago__text")
    if time_ago_el:
        details["date_posted"] = clean_inline_text(time_ago_el.get_text())

    # Check applicants caption
    num_app_el = soup.select_one(".num-applicants__caption")
    if num_app_el:
        details["applicants_count"] = clean_inline_text(num_app_el.get_text())

    # Authenticated / Unified layout container
    primary_info_container = (
        soup.select_one(".job-details-jobs-unified-top-card__primary-description-container")
        or soup.select_one(".jobs-unified-top-card__primary-description")
    )
    if primary_info_container:
        container_text = primary_info_container.get_text(separator=" · ")
        parts = [clean_inline_text(p) for p in container_text.split("·") if clean_inline_text(p)]
        for part in parts:
            part_lower = part.lower()
            if any(term in part_lower for term in ["ago", "reposted", "posted"]) and not details["date_posted"]:
                details["date_posted"] = part
            elif "applicant" in part_lower and not details["applicants_count"]:
                details["applicants_count"] = part
            elif any(w in part_lower for w in ["remote", "on-site", "hybrid"]) and not details["workplace_type"]:
                details["workplace_type"] = part
            elif not details["location"] and part != details["company"]:
                details["location"] = part

    # Check for direct workplace type badge if not yet found
    if not details["workplace_type"]:
        workplace_el = soup.select_one(".job-details-jobs-unified-top-card__workplace-type")
        if workplace_el:
            details["workplace_type"] = clean_inline_text(workplace_el.get_text())

    # Fallback for location if still missing
    if not details["location"]:
        loc_el = soup.select_one(".job-details-jobs-unified-top-card__bullet")
        if loc_el and clean_inline_text(loc_el.get_text()) != details["company"]:
            details["location"] = clean_inline_text(loc_el.get_text())

    # Easy Apply Indicator
    easy_apply_btn = (
        soup.select_one("button.jobs-apply-button")
        or soup.select_one("button[aria-label*='Easy Apply']")
        or soup.select_one(".jobs-apply-button--top-card")
    )
    if easy_apply_btn and "easy apply" in easy_apply_btn.get_text().lower():
        details["easy_apply"] = "Yes"

    # Criteria items (Seniority, Employment Type, Job Function, Industries)
    # Typically in .job-details-jobs-unified-top-card__job-insight or .description__job-criteria-item
    insight_items = soup.select(".job-details-jobs-unified-top-card__job-insight") or soup.select(
        ".jobs-unified-top-card__job-insight"
    ) or soup.select(".description__job-criteria-item")

    for item in insight_items:
        text = clean_inline_text(item.get_text())
        text_lower = text.lower()

        # Employment type
        for emp_type in ["full-time", "part-time", "contract", "temporary", "internship"]:
            if emp_type in text_lower:
                details["employment_type"] = emp_type.capitalize()
                break

        # Seniority level
        for sen in ["entry level", "mid-senior level", "associate", "director", "executive", "internship"]:
            if sen in text_lower:
                details["seniority_level"] = sen.title()
                break

        # Workplace type
        for wt in ["remote", "hybrid", "on-site"]:
            if wt in text_lower and not details["workplace_type"]:
                details["workplace_type"] = wt.capitalize()

    # Criteria list from public job layout:
    # <li class="description__job-criteria-item"><h3 class="description__job-criteria-subheader">Seniority level</h3><span class="description__job-criteria-text">Mid-Senior level</span></li>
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

    # Description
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


def parse_job_element(driver, card_element: WebElement) -> Dict[str, Any]:
    """
    Extracts high-level information from a live Selenium job card WebElement.
    """
    html = card_element.get_attribute("outerHTML")
    soup = BeautifulSoup(html, "html.parser")
    return parse_job_card_soup(soup)


def parse_detail_pane(driver) -> Dict[str, Any]:
    """
    Extracts full job details from the currently rendered detail pane in Selenium driver.
    """
    html = driver.page_source
    soup = BeautifulSoup(html, "html.parser")

    # Locate detail pane container if present to narrow search scope
    container = None
    for selector in SELECTORS["detail_container"]:
        c = soup.select_one(selector)
        if c:
            container = c
            break

    target_soup = container if container else soup
    return parse_job_details_soup(target_soup)
