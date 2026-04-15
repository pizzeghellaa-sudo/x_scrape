# x_scrape

A Python scraper for [x.com](https://x.com) that exports tweets, threads, and Twitter Articles to Markdown. Uses Playwright to render the fully-loaded React DOM, then downloads media locally and converts everything to a clean `.md` file.

## Features

- Scrapes regular tweets and threads (`/status/` URLs)
- Scrapes long-form Twitter Articles (both `/article/` URLs and articles embedded in `/status/` URLs)
- Downloads images into a local `media/` folder with content-hash filenames — safe to share a common folder across multiple scrapes, identical images are deduplicated automatically
- Exports to Markdown with embedded image references
- Saves `metadata.json` and `source_url.txt` alongside the Markdown
- Authenticated scraping via a persistent Chromium profile (required for gated content and Twitter Articles)

## Requirements

- Python 3.13+
- [Playwright](https://playwright.dev/python/) with Chromium

```powershell
python -m pip install playwright markdownify beautifulsoup4 requests
python -m playwright install chromium
```

## Usage

### Basic (unauthenticated)

Works for public tweets and images, but Twitter Articles and some posts require login.

```powershell
python scrape.py "https://x.com/username/status/1234567890123456789"
python scrape.py "https://x.com/username/article/1234567890123456789"
```

### Authenticated (recommended)

Set `X_PROFILE_DIR` to a persistent Chromium profile directory. On first run, log in manually; subsequent runs reuse the saved session.

```powershell
$env:X_PROFILE_DIR="C:\Data\Developers\x_scrape\x_profile"
python scrape.py "https://x.com/username/status/1234567890123456789"
```

### First-time login setup

```powershell
$env:X_PROFILE_DIR="C:\Data\Developers\x_scrape\x_profile"
$env:X_HEADLESS="0"
python scrape.py "https://x.com/home"
```

A browser window opens — log in manually, then close it. The session is saved to `x_profile/` and reused automatically.

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `X_PROFILE_DIR` | _(none)_ | Path to a persistent Chromium profile for authenticated scraping |
| `X_HEADLESS` | `1` | Set to `0` to show the browser window (useful for first-time login or debugging) |

## Output

Each scrape creates a folder under `output/` named after the page title:

```
output/
└── <Page Title>/
    ├── <Page Title>.md     # Markdown export
    ├── metadata.json       # Title, author, date, source URL, image list
    ├── source_url.txt      # Original URL
    └── media/
        ├── a3f9b2c1d4e5.jpg   # Content-hash named images
        └── ...
```

On extraction failure a `debug_status_page.html` or `debug_article_page.html` is saved in the same folder for inspection.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | Usage error or unsupported URL |
| `2` | Page load timed out |
| `3` | Extraction failed or other runtime error |

## Notes

- **Twitter Articles via `/status/` URLs**: Long-form posts embedded in a status URL are detected automatically via the `twitterArticleReadView` DOM marker and extracted in full.
- **Authentication**: Many Twitter Articles and some posts silently omit body text when rendered without a logged-in session. Always set `X_PROFILE_DIR` when in doubt.
- **Shared media folder**: Because images are named by SHA-256 content hash, you can point multiple scrape outputs at the same `media/` folder without collisions.

## Project layout

```
scrape.py        # Main scraper (single-file)
CLAUDE.md        # Guidance for Claude AI sessions
x_profile/       # Persistent Chromium profile (not committed)
```
