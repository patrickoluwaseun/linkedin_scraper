"""
Configuration, selector definitions, and URL construction for LinkedIn Job Scraper.
"""

import urllib.parse
from typing import Optional, List, Dict, Any

# URLs
LOGIN_URL = "https://www.linkedin.com/login"
SEARCH_BASE_URL = "https://www.linkedin.com/jobs/search/"

# Advanced Filter Mappings
DATE_POSTED_MAP = {
    "past-24h": "r86400",
    "past-week": "r604800",
    "past-month": "r2592000",
}

WORKPLACE_TYPE_MAP = {
    "on-site": "1",
    "remote": "2",
    "hybrid": "3",
}

EXPERIENCE_LEVEL_MAP = {
    "internship": "1",
    "entry": "2",
    "associate": "3",
    "mid-senior": "4",
    "director": "5",
    "executive": "6",
}

JOB_TYPE_MAP = {
    "full-time": "F",
    "part-time": "P",
    "contract": "C",
    "temporary": "T",
    "internship": "I",
    "volunteer": "V",
}

SORT_BY_MAP = {
    "recent": "DD",
    "relevance": "R",
}

# Resilient DOM Selectors with Fallbacks
SELECTORS = {
    # Job list container and cards
    "job_list_container": [
        ".jobs-search-results-list",
        ".scaffold-layout__list",
        "div[data-view-name='job-card']",
        ".scaffold-layout__list-container",
    ],
    "job_card": [
        "li.jobs-search-results__list-item",
        "li[data-occludable-job-id]",
        ".job-card-container",
        "div.job-search-card",
        "li.ember-view.jobs-search-results__list-item",
    ],
    "job_card_clickable": [
        "a.job-card-list__title--link",
        "a.job-card-container__link",
        "a.base-card__full-link",
        ".job-card-list__title",
    ],
    "card_title": [
        ".job-card-list__title",
        "a.job-card-list__title--link",
        ".job-card-container__link",
        "h3.base-search-card__title",
    ],
    "card_company": [
        ".job-card-container__primary-description",
        ".job-card-container__company-name",
        "h4.base-search-card__subtitle",
        ".artdeco-entity-lockup__subtitle",
    ],
    "card_location": [
        ".job-card-container__metadata-item",
        ".job-card-container__metadata-wrapper",
        ".job-search-card__location",
    ],

    # Detail view pane
    "detail_container": [
        ".jobs-search__job-details--container",
        ".jobs-search__job-details",
        ".scaffold-layout__detail",
        ".job-view-layout",
    ],
    "detail_title": [
        "h1.job-details-jobs-unified-top-card__job-title",
        ".jobs-unified-top-card__job-title",
        "h2.topcard__title",
        "h1",
    ],
    "detail_company": [
        ".job-details-jobs-unified-top-card__company-name a",
        ".job-details-jobs-unified-top-card__company-name",
        ".jobs-unified-top-card__company-name a",
        ".jobs-unified-top-card__company-name",
        "a.topcard__org-name-link",
    ],
    "detail_location": [
        ".job-details-jobs-unified-top-card__bullet",
        ".job-details-jobs-unified-top-card__workplace-type",
        ".jobs-unified-top-card__bullet",
        ".topcard__flavor--bullet",
    ],
    "detail_description": [
        "#job-details",
        ".jobs-description__content",
        ".jobs-description-content__text",
        ".jobs-box__html-content",
        ".show-more-less-html__markup",
    ],
    "show_more_button": [
        "button[aria-label*='Click to see more description']",
        "button.jobs-description__footer-button",
        ".jobs-description__footer button",
        "button[aria-label*='Show more']",
        ".show-more-less-html__button--more",
    ],
    "job_criteria_items": [
        ".job-details-jobs-unified-top-card__job-insight",
        ".jobs-unified-top-card__job-insight",
        "li.job-details-jobs-unified-top-card__job-insight",
        ".description__job-criteria-item",
    ],
    "easy_apply_button": [
        "button.jobs-apply-button",
        "button[aria-label*='Easy Apply']",
        ".jobs-apply-button--top-card",
    ],
    "pagination_next": [
        "button[aria-label='View next page']",
        "button.artdeco-pagination__button--next",
        "button[aria-label*='next' i]",
    ],
    "pagination_pages": [
        "ul.artdeco-pagination__pages button",
        ".artdeco-pagination__pages li",
    ],
    "sign_in_dismiss": [
        "button[aria-label='Dismiss']",
        "button.modal__dismiss",
        "button[data-tracking-control-name='public_jobs_contextual-sign-in-modal_modal_dismiss']",
    ],
}

# Default crawler settings
DEFAULT_CONFIG = {
    "default_limit": 25,
    "delay_min": 2.0,
    "delay_max": 4.0,
    "page_timeout": 15,
    "scroll_pause_time": 1.5,
    "default_profile_dir": "./chrome_profile",
    "default_output_csv": "jobs.csv",
}


def build_search_url(
    keywords: Optional[str] = None,
    location: Optional[str] = None,
    date_posted: Optional[str] = None,
    workplace_type: Optional[str] = None,
    experience_level: Optional[str] = None,
    job_type: Optional[str] = None,
    easy_apply: bool = False,
    sort_by: Optional[str] = None,
    start: int = 0,
) -> str:
    """
    Constructs a LinkedIn job search URL with optional advanced filters.
    """
    params: Dict[str, Any] = {}

    if keywords:
        params["keywords"] = keywords
    if location:
        params["location"] = location

    # Date posted filter
    if date_posted and date_posted in DATE_POSTED_MAP:
        params["f_TPR"] = DATE_POSTED_MAP[date_posted]

    # Workplace type filter (On-site, Remote, Hybrid)
    if workplace_type and workplace_type in WORKPLACE_TYPE_MAP:
        params["f_WT"] = WORKPLACE_TYPE_MAP[workplace_type]

    # Experience level
    if experience_level and experience_level in EXPERIENCE_LEVEL_MAP:
        params["f_E"] = EXPERIENCE_LEVEL_MAP[experience_level]

    # Job type
    if job_type and job_type in JOB_TYPE_MAP:
        params["f_JT"] = JOB_TYPE_MAP[job_type]

    # Easy Apply
    if easy_apply:
        params["f_AL"] = "true"

    # Sorting
    if sort_by and sort_by in SORT_BY_MAP:
        params["sortBy"] = SORT_BY_MAP[sort_by]

    if start > 0:
        params["start"] = str(start)

    query_str = urllib.parse.urlencode(params)
    return f"{SEARCH_BASE_URL}?{query_str}"
