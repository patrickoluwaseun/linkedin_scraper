# LinkedIn Job Web Crawler (Selenium & ChromeDriver)

A powerful, modular LinkedIn job scraper built with Python and Selenium WebDriver. Designed to scrape all job postings for any search query or custom LinkedIn URL with advanced filters, full job descriptions, and real-time CSV checkpointing.

---

## Features

- **Headed Chrome Browser**: Uses a real, visible Google Chrome window by default to avoid anti-bot detection flags common with headless browsers.
- **Dedicated Account & Persistent Profile (`chrome_profile/`)**: Saves cookies, tokens, and browser state so you only log in once. Subsequent scraping runs automatically reuse your authenticated session.
- **Advanced Search Filters**:
  - Workplace Type: Remote, Hybrid, On-site
  - Date Posted: Past 24 hours, past week, past month
  - Experience Level: Internship, Entry, Associate, Mid-Senior, Director, Executive
  - Job Type: Full-time, Part-time, Contract, Internship
  - Easy Apply filter
  - Sort by Most Recent (`DD`) or Most Relevant (`R`)
- **Direct Search URL Support**: Configure any complex search on LinkedIn in your browser and pass the URL directly to `--url`.
- **Comprehensive Data Extraction**:
  - Job ID
  - Title
  - Company name & Company profile URL
  - Location
  - Workplace Type (Remote / Hybrid / On-site)
  - Date Posted
  - Employment Type (Full-time / Contract)
  - Seniority Level
  - Job Function & Industries
  - Number of applicants
  - Easy Apply availability
  - Direct Job URL
  - Full Job Description
- **Real-Time CSV Export**: Scraped jobs are flushed immediately to `jobs.csv` with `utf-8-sig` encoding (ready for Excel/Sheets) and in-memory deduplication.

---

## Project Structure

```
agy-demo/
├── requirements.txt         # Dependencies (selenium, webdriver-manager, beautifulsoup4)
├── config.py                # Selectors, URL builders, and filter mappings
├── driver_factory.py        # Chrome WebDriver setup with persistent profile and stealth masks
├── parser.py                # Resilient DOM & HTML parsing engine with fallbacks
├── storage.py               # Real-time CSV writer with instant disk flush
├── scraper.py               # Feed scrolling, modal handling, card clicking, pagination
├── main.py                  # CLI command line interface
├── README.md                # Documentation & usage guide
└── tests/
    ├── test_parser.py       # Unit tests for parsing logic
    └── test_driver.py       # Driver initialization and stealth check
```

---

## Getting Started

### 1. Install Dependencies

Activate your virtual environment and install the required packages:

```bash
pip install -r requirements.txt
```

*(Note: Chrome 115+ uses Selenium's built-in Selenium Manager to automatically match and manage ChromeDriver for your installed Google Chrome version).*

---

### 2. One-Time Login (Recommended for Advanced Filters)

To log into your dedicated scraping account:

```bash
python main.py --login
```

1. A Google Chrome window will open to `https://www.linkedin.com/login`.
2. Enter your credentials, solve any 2FA/CAPTCHA naturally.
3. Once you see your LinkedIn feed, return to the terminal and press `[ENTER]`.
4. Your session is now saved in `./chrome_profile/` and will be reused for all future crawler runs!

---

### 3. Running the Scraper

#### Basic Search
```bash
python main.py --keywords "Python Developer" --location "Remote" --limit 25
```

#### Advanced Filter Search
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

#### Using a Pre-Configured LinkedIn Search URL
If you customized complex filters directly on LinkedIn in your browser:
```bash
python main.py \
  --url "https://www.linkedin.com/jobs/search/?keywords=Golang&f_WT=2&f_TPR=r604800" \
  --limit 50 \
  --output golang_jobs.csv
```

#### Exporting to JSON as well
Add `--export-json` to generate both `.csv` and `.json`:
```bash
python main.py --keywords "Backend Engineer" --location "Remote" --limit 20 --export-json
```

---

## Command Line Arguments

| Argument | Description | Default |
|---|---|---|
| `--login` | Open Chrome to log into your account and save session | `False` |
| `--keywords` | Job search keyword(s) | `None` |
| `--location` | Target location or city | `None` |
| `--url` | Custom/pre-filtered LinkedIn search URL | `None` |
| `--remote` | Filter for Remote positions | `False` |
| `--hybrid` | Filter for Hybrid positions | `False` |
| `--on-site` | Filter for On-site positions | `False` |
| `--date-posted` | `past-24h`, `past-week`, `past-month` | `None` |
| `--experience` | `internship`, `entry`, `associate`, `mid-senior`, `director`, `executive` | `None` |
| `--job-type` | `full-time`, `part-time`, `contract`, `internship` | `None` |
| `--easy-apply` | Easy Apply jobs only | `False` |
| `--sort` | `recent` or `relevance` | `recent` |
| `--limit` | Maximum number of jobs to scrape | `25` |
| `--output` | CSV output file path | `jobs.csv` |
| `--export-json` | Also export data to JSON | `False` |
| `--profile-dir` | Directory for Chrome profile / cookies | `./chrome_profile` |
| `--delay-min` | Minimum random delay between jobs (seconds) | `2.0` |
| `--delay-max` | Maximum random delay between jobs (seconds) | `4.0` |
| `--headless` | Run in headless mode (not recommended for LinkedIn) | `False` |

---

## Running the Tests

To run the automated unit and sanity test suite:

```bash
python -m unittest discover tests
```
