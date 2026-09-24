"""
Command-line interface for LinkedIn Job Scraper.
"""

import sys
import argparse
import logging
from config import build_search_url, DEFAULT_CONFIG
from driver_factory import create_driver, prompt_login_session, is_logged_in
from storage import JobStorage
from scraper import LinkedInJobScraper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(
        description="LinkedIn Job Scraper using Selenium & Google Chrome",
        formatter_class=argparse.RawTextHelpFormatter,
    )

    mode_group = parser.add_argument_group("Operation Modes")
    mode_group.add_argument(
        "--login",
        action="store_true",
        help="Open Chrome to log into your dedicated scraping account and save the session.",
    )

    search_group = parser.add_argument_group("Search Query & Filters")
    search_group.add_argument(
        "--keywords",
        type=str,
        help="Job search keywords (e.g., 'Python Developer', 'Data Engineer').",
    )
    search_group.add_argument(
        "--location",
        type=str,
        help="Job location (e.g., 'Remote', 'United States', 'London').",
    )
    search_group.add_argument(
        "--url",
        type=str,
        help="Direct LinkedIn search URL (useful if you configured filters in your browser).",
    )
    search_group.add_argument(
        "--remote",
        action="store_true",
        help="Filter for Remote jobs.",
    )
    search_group.add_argument(
        "--hybrid",
        action="store_true",
        help="Filter for Hybrid jobs.",
    )
    search_group.add_argument(
        "--on-site",
        action="store_true",
        help="Filter for On-site jobs.",
    )
    search_group.add_argument(
        "--date-posted",
        choices=["past-24h", "past-week", "past-month"],
        help="Filter by date posted.",
    )
    search_group.add_argument(
        "--experience",
        choices=["internship", "entry", "associate", "mid-senior", "director", "executive"],
        help="Filter by experience level.",
    )
    search_group.add_argument(
        "--job-type",
        choices=["full-time", "part-time", "contract", "internship"],
        help="Filter by job type.",
    )
    search_group.add_argument(
        "--easy-apply",
        action="store_true",
        help="Filter for Easy Apply jobs only.",
    )
    search_group.add_argument(
        "--sort",
        choices=["recent", "relevance"],
        default="recent",
        help="Sorting criteria (default: 'recent').",
    )

    crawl_group = parser.add_argument_group("Crawler Controls")
    crawl_group.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_CONFIG["default_limit"],
        help=f"Maximum number of jobs to scrape (default: {DEFAULT_CONFIG['default_limit']}).",
    )
    crawl_group.add_argument(
        "--output",
        type=str,
        default=DEFAULT_CONFIG["default_output_csv"],
        help=f"Output CSV filepath (default: '{DEFAULT_CONFIG['default_output_csv']}').",
    )
    crawl_group.add_argument(
        "--export-json",
        action="store_true",
        help="Also export a JSON copy of the scraped dataset.",
    )
    crawl_group.add_argument(
        "--profile-dir",
        type=str,
        default=DEFAULT_CONFIG["default_profile_dir"],
        help=f"Chrome user data directory for session storage (default: '{DEFAULT_CONFIG['default_profile_dir']}').",
    )
    crawl_group.add_argument(
        "--headless",
        action="store_true",
        help="Run Chrome in headless mode (default: False / headed mode).",
    )
    crawl_group.add_argument(
        "--delay-min",
        type=float,
        default=DEFAULT_CONFIG["delay_min"],
        help=f"Minimum delay between actions in seconds (default: {DEFAULT_CONFIG['delay_min']}).",
    )
    crawl_group.add_argument(
        "--delay-max",
        type=float,
        default=DEFAULT_CONFIG["delay_max"],
        help=f"Maximum delay between actions in seconds (default: {DEFAULT_CONFIG['delay_max']}).",
    )

    return parser.parse_args()


def main():
    args = parse_args()

    # Determine workplace type
    workplace_type = None
    if args.remote:
        workplace_type = "remote"
    elif args.hybrid:
        workplace_type = "hybrid"
    elif args.on_site:
        workplace_type = "on-site"

    print("=" * 60)
    print("   LinkedIn Job Web Crawler (Selenium & ChromeDriver)   ")
    print("=" * 60)

    # Launch Chrome
    logger.info(f"Launching Chrome (headed={not args.headless}, profile='{args.profile_dir}')...")
    driver = create_driver(profile_dir=args.profile_dir, headless=args.headless)

    try:
        if args.login:
            prompt_login_session(driver)
            print("[✓] Login setup complete. You can now run searches using this session profile.")
            return

        # Check if search URL or keywords provided
        if not args.url and not args.keywords:
            print("\n[!] Please specify --keywords (and optional --location) or a direct --url.")
            print("Run with --help to see all available options.")
            return

        # Determine target search URL
        if args.url:
            search_url = args.url
        else:
            search_url = build_search_url(
                keywords=args.keywords,
                location=args.location,
                date_posted=args.date_posted,
                workplace_type=workplace_type,
                experience_level=args.experience,
                job_type=args.job_type,
                easy_apply=args.easy_apply,
                sort_by=args.sort,
            )

        print(f"\nTarget Search URL: {search_url}")
        print(f"Scrape Limit:      {args.limit} jobs")
        print(f"Output File:       {args.output}")
        print(f"Delays:            {args.delay_min}s - {args.delay_max}s\n")

        with JobStorage(filepath=args.output) as storage:
            scraper = LinkedInJobScraper(
                driver=driver,
                storage=storage,
                delay_min=args.delay_min,
                delay_max=args.delay_max,
            )
            scraped_count = scraper.scrape(search_url=search_url, limit=args.limit)

            if args.export_json:
                storage.export_json()

        print(f"\n[✓] Finished. {scraped_count} jobs saved to '{args.output}'.")

    except KeyboardInterrupt:
        print("\n[!] Scraping stopped by user. All progress saved.")
    except Exception as e:
        logger.error(f"Unexpected error during scraping: {e}", exc_info=True)
    finally:
        logger.info("Closing Chrome browser...")
        driver.quit()


if __name__ == "__main__":
    main()
