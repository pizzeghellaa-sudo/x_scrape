# CLAUDE.md

## Project overview
This project is a Python scraper for `x.com` that exports both post/thread pages and article pages to Markdown. The current implementation uses Playwright to render dynamic pages, then extracts content and downloads media locally.

Primary goals:
- Support `x.com/.../status/...` URLs (regular tweets, threads, and Twitter Articles)
- Support `x.com/.../article/...` URLs
- Convert extracted content to a Markdown file
- Download referenced media into a local `media/` folder and embed them into the created md file
- Keep the script practical for Windows PowerShell usage

> **Important:** Many posts — especially Twitter Articles (long-form posts embedded in status URLs) — require a logged-in session to render body content. Always set `X_PROFILE_DIR` to your persistent profile when scraping. Without auth, images download but post text is silently missing.

## Working agreement for Claude
When working on this repository, follow these rules:

1. Prefer small, reversible edits.
2. Preserve Windows compatibility.
3. Do not remove existing CLI behavior unless replacing it with a clearly better version.
4. Keep the project as a single-file script unless modularization is explicitly requested.
5. When changing selectors or scraping logic, add fallbacks rather than assuming one DOM shape.
6. Prefer clear failures with actionable error messages over silent partial corruption.
7. Avoid adding heavy dependencies unless they materially improve extraction quality.
8. Keep output deterministic where possible.

## Commands

Basic usage (unauthenticated — images only for some posts):
```powershell
python scrape.py "<x_url>"
```

Recommended usage (authenticated — required for Twitter Articles and gated content):
```powershell
$env:X_PROFILE_DIR="C:\Data\Developers\x_scrape\x_profile"
python scrape.py "<x_url>"
```

Examples:
```powershell
python scrape.py "https://x.com/username/status/1234567890123456789"
python scrape.py "https://x.com/username/article/1234567890123456789"
```

Environment variables:
```powershell
$env:X_PROFILE_DIR="C:\path\to\profile"  # reuse a persistent Chrome profile (required for full text extraction)
$env:X_HEADLESS="0"                       # show browser window (useful for first-time login)
```

### First-time login setup
If `x_profile/` does not yet exist or your session has expired:
```powershell
$env:X_PROFILE_DIR="C:\Data\Developers\x_scrape\x_profile"
$env:X_HEADLESS="0"
python scrape.py "https://x.com/home"
```
Log in manually in the browser window that opens, then close it. The session is saved to `x_profile/` and reused on future runs.

Exit codes:
- `1` — usage error or unsupported URL
- `2` — Playwright page load timeout
- `3` — other runtime error (extraction failed, I/O error, etc.)

## Architecture

Extraction pipeline:

1. **URL classification** — `is_status_url` / `is_article_url` checks for `/status/` or `/article/` in the path. `twitter.com` URLs are rewritten to `x.com` automatically.
2. **Browser launch** — Playwright opens Chromium (headless by default). If `X_PROFILE_DIR` is set, a persistent context is used so cookies survive between runs.
3. **Page load + scroll** — navigates to the URL, waits for `domcontentloaded`, then scrolls up to 12 times to trigger lazy-loaded content.
4. **JS-based extraction** — content is extracted by evaluating JavaScript in the live browser context (not static HTML parsing), giving access to the fully-rendered React DOM:
   - *Status/thread*: queries `article` elements. Selector priority chain for text:
     1. `[data-testid="tweetText"]` — standard tweet text
     2. `div[lang]` — fallback for alternate DOM shapes
     3. `[data-testid="twitterArticleRichTextView"]` / `[data-testid="longformRichTextComponent"]` — Twitter Article (long-form post embedded in a status URL). Title from `[data-testid="twitter-article-title"]`.
   - *Article*: tries semantic selectors in priority order (`main article`, `main [role="article"]`, `main section`, etc.), then falls back to the largest text-rich div.
5. **Cookie forwarding** — Playwright session cookies are copied into a `requests.Session` so media downloads are authenticated.
6. **HTML cleaning** — relative links are made absolute; `button` and `svg` elements are stripped.
7. **Media download** — images are saved to `media/`, skipping profile images and emoji. `img src` attributes in the HTML are rewritten to local paths before markdown conversion.
8. **Markdown conversion** — cleaned HTML → Markdown via `markdownify`.
9. **Output** — writes `text.md`, `metadata.json`, and `source_url.txt` into a sanitized folder named after the page title.

Key design decisions:
- **JS evaluation over static selectors**: x.com is a React SPA; the DOM is not in the raw HTML. `page.evaluate()` runs after full rendering.
- **Cookie forwarding**: authenticated browser sessions carry cookies that media CDNs require. Forwarding them to `requests` avoids separate auth logic.
- **Fallback selector chains**: x.com changes its DOM frequently; multiple selector candidates sorted by text length make extraction resilient to those changes.
- **Twitter Article detection**: status URLs can embed long-form Twitter Articles (DraftJS-rendered). The extractor detects `twitterArticleRichTextView` and processes the HTML through the same `remove_noise_from_html` + inline image download pipeline as the article extractor.
- **Fail-loud guard**: if extracted posts all have empty text AND no images, the scraper dumps `debug_status_page.html` and exits with code 3 rather than producing a silent empty-text markdown.
- **Debug HTML dumps**: on extraction failure, the raw page HTML is saved as `debug_status_page.html` or `debug_article_page.html` for inspection.

## Dependencies

No `requirements.txt` currently exists. Install manually:

```powershell
python -m pip install playwright markdownify beautifulsoup4 requests
python -m playwright install chromium
```

| Package | Purpose |
|---|---|
| `playwright` | Headless Chromium automation |
| `markdownify` | HTML → Markdown conversion |
| `beautifulsoup4` | HTML parsing and cleaning |
| `requests` | Media file downloads |

## Expected repository layout
Typical layout:

- `scrape.py` — main scraper
- `CLAUDE.md` — project guidance for Claude
- `x_profile/` — persistent Chromium profile for authenticated scraping (not committed to git)
- generated output folders created by the scraper

If the project grows, prefer:

- `scrape.py`
- `requirements.txt`
- `README.md`
- `tests/`
- `fixtures/`

## Environment and setup
Target runtime:
- Python 3.13+
- Windows PowerShell first, but code should stay cross-platform
