# Working in this repo

This repository is a Python command-line scraper for LinkedIn job listings. It uses Selenium with Chrome to load search results, BeautifulSoup to parse job cards and details, and CSV storage with optional JSON export. Keep changes consistent with the current flat module layout and the behavior documented in `README.md`.

## Project layout

- `main.py`: CLI arguments and application orchestration.
- `config.py`: LinkedIn URLs, filter mappings, selectors, and defaults.
- `driver_factory.py`: Chrome WebDriver setup and interactive login helpers.
- `scraper.py`: Search-page navigation, card interaction, scrolling, and pagination.
- `parser.py`: HTML and Selenium element parsing.
- `storage.py`: Incremental CSV persistence, deduplication, and JSON export.
- `tests/test_parser.py`: Parser and search URL unit tests using HTML fixtures.
- `tests/test_scraper.py`: Tests that job detail data matches the selected card.
- `tests/test_driver.py`: Chrome driver smoke test.
- `chrome_profile/`: Persistent browser session data. Treat it as private local state.

Keep the existing module boundaries. Do not introduce a package hierarchy, service layer, database, or web API unless the task requires it.

## Setup and commands

Install the dependencies from the repository root:

```bash
python -m pip install -r requirements.txt
```

Inspect the CLI options:

```bash
python main.py --help
```

Run the unit and driver smoke tests:

```bash
python -m unittest discover tests
```

The driver smoke test launches Chrome and opens `https://example.com`, so it needs Chrome and network access. Parser and scraper tests use local fixtures or mocks and do not require a LinkedIn login.

Common CLI usage:

```bash
python main.py --keywords "Python Developer" --location "Remote" --limit 25
python main.py --login
```

Use `README.md` for the supported filters, arguments, and output options. The CLI accepts either a generated keyword search or a direct URL; when both are supplied, the URL is used as-is. Workplace flags are mutually prioritized by the CLI in this order: remote, hybrid, on-site. Confirm flags and defaults in `main.py` and `config.py` before changing documentation.

## Implementation guidance

- Keep the solution simple and make focused changes related to the request.
- Preserve the existing flow: build or accept a search URL, use Selenium to load and interact with results, parse the rendered HTML, then persist records through `JobStorage`.
- Keep LinkedIn selectors and filter mappings in `config.py`; keep parsing logic in `parser.py`; keep browser interactions in `scraper.py` and `driver_factory.py`.
- Preserve incremental CSV writes and job-ID deduplication unless the task explicitly changes storage behavior.
- Add or update `unittest` cases for changed behavior. Prefer local HTML fixtures and mocked browser interactions over live LinkedIn requests.
- Avoid adding dependencies when the standard library or current dependencies are sufficient. Update `requirements.txt` and README setup instructions when a dependency is necessary.
- Keep logs useful for diagnosing runs. Never log passwords, cookies, session tokens, or other credentials.
- Treat `chrome_profile/` as sensitive local session data. Do not inspect, print, copy, or commit its contents. Never put credentials or generated job exports into source control.
- Do not run authenticated or high-volume scraping as a test. Use small, user-directed runs for manual verification.
- Preserve type hints and clear Google-style docstrings for modules, classes, functions, and methods. Document parameters, return values, and exceptions where applicable.
- Update README usage or project structure only when a code change makes it inaccurate.

## Verification

Before finishing a code change:

1. Run the relevant parser or CLI unit tests with `python -m unittest discover tests` when the environment supports them.
2. For CLI changes, compare `python main.py --help` and README examples with the actual argument parser.
3. For parser changes, cover the affected markup with a local fixture, including a fallback or missing-field case when relevant.
4. For browser changes, verify with a small manual run only when needed; do not claim browser verification unless Chrome was actually exercised.
5. Review the final diff to confirm it contains only changes needed for the request and no session data or generated exports.
