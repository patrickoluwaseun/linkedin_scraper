"""
Configuration, selector definitions, and URL construction for the LinkedIn Job Scraper.

This module centralises all constants, advanced filter mappings, resilient DOM selector
fallback chains, default crawler settings, and the URL-builder utility so that the rest
of the application stays decoupled from LinkedIn-specific implementation details.
"""

import urllib.parse
from typing import Optional, Dict, Any

# ---------------------------------------------------------------------------
# Base URLs
# ---------------------------------------------------------------------------

LOGIN_URL = "https://www.linkedin.com/login"
"""LinkedIn login page URL used during the interactive authentication flow."""

SEARCH_BASE_URL = "https://www.linkedin.com/jobs/search/"
"""Base URL for LinkedIn job search. Query parameters are appended by build_search_url()."""

# ---------------------------------------------------------------------------
# Advanced Filter Mappings
# ---------------------------------------------------------------------------

DATE_POSTED_MAP: Dict[str, str] = {
    "past-24h": "r86400",
    "past-week": "r604800",
    "past-month": "r2592000",
}
"""Maps human-readable date-posted labels to LinkedIn's f_TPR query-parameter values."""

WORKPLACE_TYPE_MAP: Dict[str, str] = {
    "on-site": "1",
    "remote": "2",
    "hybrid": "3",
}
"""Maps workplace type labels to LinkedIn's f_WT query-parameter values."""

EXPERIENCE_LEVEL_MAP: Dict[str, str] = {
    "internship": "1",
    "entry": "2",
    "associate": "3",
    "mid-senior": "4",
    "director": "5",
    "executive": "6",
}
"""Maps experience level labels to LinkedIn's f_E query-parameter values."""

JOB_TYPE_MAP: Dict[str, str] = {
    "full-time": "F",
    "part-time": "P",
    "contract": "C",
    "temporary": "T",
    "internship": "I",
    "volunteer": "V",
}
"""Maps job-type labels to LinkedIn's f_JT query-parameter letter codes."""

SORT_BY_MAP: Dict[str, str] = {
    "recent": "DD",
    "relevance": "R",
}
"""Maps sort-order labels to LinkedIn's sortBy query-parameter values."""

# ---------------------------------------------------------------------------
# Resilient DOM Selectors
# ---------------------------------------------------------------------------

SELECTORS: Dict[str, list] = {
    # --- Job list view ---
    "job_list_container": [
        ".jobs-search-results-list",
        ".scaffold-layout__list",
        "div[data-view-name='job-card']",
        ".scaffold-layout__list-container",
    ],
    "job_card": [
        "main [role='button'][componentkey^='job-card-component-ref-']",
        "[role='button'][componentkey^='job-card-component-ref-']",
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

    # --- Job detail pane ---
    "detail_container": [
        ".jobs-search__job-details--container",
        ".jobs-search__job-details",
        ".scaffold-layout__detail",
        ".job-view-layout",
        "[data-testid*='job-detail']",
        "[data-view-name*='job-detail']",
        "[aria-label*='Job details']",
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
"""
Ordered lists of CSS selectors for each page element.

Each key maps to a priority-ordered list so that if the first selector fails to match
(e.g. due to a LinkedIn DOM update), the next one is tried automatically.
"""

# ---------------------------------------------------------------------------
# Default crawler settings
# ---------------------------------------------------------------------------

DEFAULT_CONFIG: Dict[str, Any] = {
    "default_limit": 25,
    "delay_min": 2.0,
    "delay_max": 4.0,
    "page_timeout": 15,
    "scroll_pause_time": 1.5,
    "default_profile_dir": "./chrome_profile",
    "default_output_csv": "jobs.csv",
}
"""
Default runtime settings for the LinkedIn crawler.

Keys:
    default_limit (int): Maximum number of jobs scraped per run when none is supplied.
    delay_min (float): Lower bound of the per-job random delay in seconds.
    delay_max (float): Upper bound of the per-job random delay in seconds.
    page_timeout (int): Seconds to wait for a page element before timing out.
    scroll_pause_time (float): Seconds to pause between each scroll step.
    default_profile_dir (str): Path to the persistent Chrome user-data directory.
    default_output_csv (str): Default filename for the scraped jobs CSV file.
"""


# ---------------------------------------------------------------------------
# URL builder
# ---------------------------------------------------------------------------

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
    Constructs a fully-qualified LinkedIn job search URL with optional advanced filters.

    Each keyword argument maps to a specific LinkedIn query parameter.  Unknown or
    ``None`` values are silently ignored so that only the supplied filters are applied.

    Args:
        keywords (Optional[str]): Job title or keywords to search for
            (e.g. ``"Python Developer"``).
        location (Optional[str]): Target location string as understood by LinkedIn
            (e.g. ``"Remote"``, ``"United States"``, ``"London"``).
        date_posted (Optional[str]): Restrict results by posting recency.
            Accepted values: ``"past-24h"``, ``"past-week"``, ``"past-month"``.
        workplace_type (Optional[str]): Filter by workplace arrangement.
            Accepted values: ``"on-site"``, ``"remote"``, ``"hybrid"``.
        experience_level (Optional[str]): Filter by required seniority.
            Accepted values: ``"internship"``, ``"entry"``, ``"associate"``,
            ``"mid-senior"``, ``"director"``, ``"executive"``.
        job_type (Optional[str]): Filter by employment contract type.
            Accepted values: ``"full-time"``, ``"part-time"``, ``"contract"``,
            ``"temporary"``, ``"internship"``, ``"volunteer"``.
        easy_apply (bool): When ``True``, restricts results to Easy Apply jobs only.
            Defaults to ``False``.
        sort_by (Optional[str]): Result ordering preference.
            Accepted values: ``"recent"`` (most recent first),
            ``"relevance"`` (best match first).
        start (int): Zero-based pagination offset.  Defaults to ``0`` (first page).

    Returns:
        str: A complete LinkedIn job search URL ready to be loaded in a browser or
        passed directly to ``LinkedInJobScraper.scrape()``.

    Raises:
        None: Unrecognised filter values are silently ignored and the URL is still
        returned without the unknown parameter applied.

    Example:
        >>> url = build_search_url(
        ...     keywords="Data Engineer",
        ...     location="Remote",
        ...     workplace_type="remote",
        ...     date_posted="past-week",
        ...     easy_apply=True,
        ... )
        >>> print(url)
        https://www.linkedin.com/jobs/search/?keywords=Data+Engineer&location=Remote&f_TPR=r604800&f_WT=2&f_AL=true
    """
    params: Dict[str, Any] = {}

    if keywords:
        params["keywords"] = keywords
    if location:
        params["location"] = location

    if date_posted and date_posted in DATE_POSTED_MAP:
        params["f_TPR"] = DATE_POSTED_MAP[date_posted]

    if workplace_type and workplace_type in WORKPLACE_TYPE_MAP:
        params["f_WT"] = WORKPLACE_TYPE_MAP[workplace_type]

    if experience_level and experience_level in EXPERIENCE_LEVEL_MAP:
        params["f_E"] = EXPERIENCE_LEVEL_MAP[experience_level]

    if job_type and job_type in JOB_TYPE_MAP:
        params["f_JT"] = JOB_TYPE_MAP[job_type]

    if easy_apply:
        params["f_AL"] = "true"

    if sort_by and sort_by in SORT_BY_MAP:
        params["sortBy"] = SORT_BY_MAP[sort_by]

    if start > 0:
        params["start"] = str(start)

    query_str = urllib.parse.urlencode(params)
    return f"{SEARCH_BASE_URL}?{query_str}"
