# LinkedIn Job Scraper

A Python command-line tool that uses Selenium and Chrome to browse LinkedIn job search results, extract available job details, and save them incrementally to CSV. It can optionally export the saved CSV data to JSON.

## Features

- Search by keywords and location, or provide a LinkedIn job search URL.
- Build searches with workplace type, posting date, experience level, job type, Easy Apply, and sort filters.
- Use a persistent Chrome profile for saved browser sessions, or run Chrome headless.
- Scroll and paginate through search results, select job cards, and read the matching detail pane when it loads.
- Extract available fields such as title, company, location, posting date, job URL, description, employment and workplace details, and applicant count. Fields depend on what LinkedIn renders.
- Append results to a UTF-8-with-BOM CSV, flush each new record immediately, and skip job IDs already present in the output file.
- Optionally export all rows in the CSV to a JSON file.

## Project Structure

```text
linkedin_scraper/
├── config.py             # LinkedIn URLs, selectors, filter mappings, and defaults
├── driver_factory.py     # Chrome setup and interactive login helpers
├── main.py               # Command-line arguments and application flow
├── parser.py             # HTML and Selenium element parsing
├── requirements.txt      # Python dependencies
├── scraper.py            # Search navigation, card selection, scrolling, pagination
├── storage.py            # Incremental CSV storage, deduplication, and JSON export
├── README.md             # Setup and usage
└── tests/
    ├── test_driver.py    # Chrome driver smoke test
    ├── test_parser.py    # Parser and search URL tests
    └── test_scraper.py   # Job detail selection and merge tests
```

## Setup

Use Python and Google Chrome, then install the dependencies:

```bash
python -m pip install -r requirements.txt
```

The project uses `webdriver-manager` to obtain a compatible ChromeDriver, with Selenium Manager as a fallback. Chrome must be installed and available to Selenium.

## Usage

Run an interactive login flow to save a session in `./chrome_profile`:

```bash
python main.py --login
```

Run a keyword search with filters:

```bash
python main.py \
  --keywords "Data Engineer" \
  --location "United States" \
  --remote \
  --date-posted past-week \
  --experience mid-senior \
  --job-type full-time \
  --limit 50 \
  --output data_engineers.csv
```

Pass a LinkedIn search URL directly:

```bash
python main.py \
  --url "https://www.linkedin.com/jobs/search/?keywords=Golang&f_WT=2&f_TPR=r604800" \
  --limit 50 \
  --output golang_jobs.csv
```

Export the complete CSV contents to a matching JSON file, for example `jobs.csv` to `jobs.json`:

```bash
python main.py --keywords "Backend Engineer" --export-json
```

The default profile directory is `./chrome_profile`; treat it as private browser session data. The default output is `jobs.csv`. The limit applies to newly saved jobs in a run, and an existing output file is appended to while known job IDs are skipped.

## Command-line options

| Option | Description | Default |
|---|---|---|
| `--login` | Open Chrome for interactive login and save the session | Off |
| `--keywords` | Search keywords | None |
| `--location` | Search location | None |
| `--url` | Use a direct LinkedIn search URL | None |
| `--remote`, `--hybrid`, `--on-site` | Workplace type filter | Off |
| `--date-posted` | `past-24h`, `past-week`, or `past-month` | None |
| `--experience` | `internship`, `entry`, `associate`, `mid-senior`, `director`, or `executive` | None |
| `--job-type` | `full-time`, `part-time`, `contract`, or `internship` | None |
| `--easy-apply` | Restrict to Easy Apply jobs | Off |
| `--sort` | `recent` or `relevance` | `recent` |
| `--limit` | Maximum number of new jobs to save | `25` |
| `--output` | CSV output path | `jobs.csv` |
| `--export-json` | Also export the CSV contents to JSON | Off |
| `--profile-dir` | Chrome user-data directory | `./chrome_profile` |
| `--headless` | Run Chrome headless | Off |
| `--delay-min` | Minimum random pause between job actions, in seconds | `2.0` |
| `--delay-max` | Maximum random pause between job actions, in seconds | `4.0` |

If both `--url` and search filters are provided, the supplied URL is used as-is. Workplace flags are handled in the order remote, hybrid, then on-site, so only the first enabled flag is applied.

## Tests

Run the unit and smoke tests with:

```bash
python -m unittest discover tests
```

Parser and scraper tests use local fixtures or mocks. The driver smoke test launches Chrome and accesses `https://example.com`, so it requires an installed browser and network access.
