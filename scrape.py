"""
==========================================================
X.com Scraper (Status + Article -> Markdown)
==========================================================

INSTALL:

1. Install Python dependencies:
   python -m pip install playwright markdownify beautifulsoup4 requests

2. Install Playwright browser:
   python -m playwright install chromium


RUN:

Basic usage:
   python scrape.py "<x_url>"

Examples:
   python scrape.py "https://x.com/username/status/1234567890123456789"
   python scrape.py "https://x.com/username/article/1234567890123456789"


OPTIONAL (for logged-in content):

Set environment variables:

   PowerShell:
   $env:X_PROFILE_DIR="C:\\path\\to\\profile"
   $env:X_HEADLESS="0"

   Then run:
   python scrape.py "<x_url>"

This will open a browser once so you can log in.
Future runs will reuse that session.


OUTPUT:

Creates a folder containing:
- text.md           (Markdown export)
- metadata.json     (basic metadata)
- media/            (downloaded images)
- debug_*.html      (only when extraction fails)

==========================================================
"""

import os
import re
import sys
import json
import time
import hashlib
import requests
from urllib.parse import urlparse, urljoin, urlsplit

from markdownify import markdownify as md
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/123.0.0.0 Safari/537.36"
)

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "*/*",
}

DEFAULT_WAIT_MS = 20000
SCROLL_PAUSE_SEC = 1.2
MAX_SCROLLS = 12


def sanitize_filename(name: str, max_len: int = 80) -> str:
    name = re.sub(r"\s+", " ", name.strip())
    name = re.sub(r'[<>:"/\\|?*]+', "_", name)
    name = name.rstrip(". ")
    return (name or "x_export")[:max_len]


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def is_status_url(url: str) -> bool:
    return "/status/" in url


def is_article_url(url: str) -> bool:
    return "/article/" in url


def normalize_url(url: str) -> str:
    url = url.strip()
    if "twitter.com" in url:
        url = url.replace("twitter.com", "x.com")
    return url


def extract_handle_from_url(url: str) -> str:
    """Extract the @handle from an x.com URL like /username/status/..."""
    parsed = urlparse(url)
    parts = parsed.path.strip("/").split("/")
    return parts[0].lower() if parts else ""


def format_timestamp(iso_str: str) -> str:
    """Convert '2026-03-20T14:30:00.000Z' to 'March 20, 2026'."""
    if not iso_str:
        return ""
    try:
        from datetime import datetime, timezone
        clean = iso_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean)
        return dt.strftime("%B %d, %Y").replace(" 0", " ")
    except (ValueError, TypeError):
        return iso_str


def download_file(url: str, session: requests.Session) -> bytes | None:
    try:
        r = session.get(url, headers=HEADERS, timeout=30)
        if r.status_code != 200:
            return None
        return r.content
    except requests.RequestException:
        return None


def ext_from_url(url: str, default: str = ".jpg") -> str:
    path = urlsplit(url).path
    ext = os.path.splitext(path)[1].lower()

    if ext in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
        return ext

    lower = url.lower()
    if "format=png" in lower:
        return ".png"
    if "format=webp" in lower:
        return ".webp"
    if "format=gif" in lower:
        return ".gif"
    if "format=jpg" in lower or "format=jpeg" in lower:
        return ".jpg"

    return default


def fix_inline_divs(html: str) -> str:
    """Convert sibling text-only divs inside a mixed text+link paragraph to spans.

    x.com wraps inline tokens like $ARGUMENTS and @mentions in block-level divs
    alongside surrounding text divs. markdownify then inserts paragraph breaks between
    them. Converting those child divs to spans makes the content flow inline.
    """
    soup = BeautifulSoup(html, "html.parser")
    block_tags = {
        "h1", "h2", "h3", "h4", "h5", "h6",
        "ul", "ol", "pre", "blockquote", "table", "hr",
        "figure", "img", "code", "video",
    }

    def is_or_wraps_link(tag):
        """True if tag is an <a>, or a single-child div/span wrapping only an <a>."""
        if tag.name == "a":
            return True
        if tag.name in ("div", "span"):
            inner = [c for c in tag.children if c.name is not None]
            if len(inner) == 1 and inner[0].name == "a":
                return True
        return False

    for parent in soup.find_all("div"):
        children = [c for c in parent.children if c.name is not None]
        if not children:
            continue
        # Only process if at least one direct child is an inline link (or link wrapper)
        has_inline_link = any(is_or_wraps_link(c) for c in children)
        if not has_inline_link:
            continue
        # All children must be inline-safe (no block elements inside them)
        all_inline = all(
            c.name in ("div", "span", "a", "em", "strong", "b", "i")
            and not c.find(block_tags)
            and len(c.get_text()) < 500
            for c in children
        )
        if all_inline:
            for child in children:
                if child.name == "div":
                    child.name = "span"

    return str(soup)


def html_to_markdown(html: str) -> str:
    if not html:
        return ""

    text = md(
        html,
        heading_style="ATX",
        bullets="-",
        strip=["script", "style", "nav", "footer", "form"],
    )

    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text + "\n"


def save_debug_html(folder: str, name: str, html: str) -> None:
    try:
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            f.write(html)
    except Exception:
        pass


def page_scroll(page) -> None:
    last_height = 0
    stable_rounds = 0

    for _ in range(MAX_SCROLLS):
        page.mouse.wheel(0, 5000)
        time.sleep(SCROLL_PAUSE_SEC)
        height = page.evaluate("document.body.scrollHeight")
        if height == last_height:
            stable_rounds += 1
        else:
            stable_rounds = 0
        last_height = height
        if stable_rounds >= 2:
            break


def cookie_session_from_context(context) -> requests.Session:
    session = requests.Session()
    session.headers.update(HEADERS)

    try:
        cookies = context.cookies()
        jar = requests.cookies.RequestsCookieJar()
        for c in cookies:
            jar.set(
                c["name"],
                c["value"],
                domain=c.get("domain"),
                path=c.get("path", "/"),
            )
        session.cookies = jar
    except Exception:
        pass

    return session


def first_non_empty(*values):
    for v in values:
        if v and str(v).strip():
            return str(v).strip()
    return ""


def extract_meta(page):
    return {
        "title": first_non_empty(
            page.locator('meta[property="og:title"]').get_attribute("content")
            if page.locator('meta[property="og:title"]').count() else "",
            page.title(),
        ),
        "description": first_non_empty(
            page.locator('meta[property="og:description"]').get_attribute("content")
            if page.locator('meta[property="og:description"]').count() else "",
            page.locator('meta[name="description"]').get_attribute("content")
            if page.locator('meta[name="description"]').count() else "",
        ),
        "image": first_non_empty(
            page.locator('meta[property="og:image"]').get_attribute("content")
            if page.locator('meta[property="og:image"]').count() else ""
        ),
    }


def choose_output_folder(url: str, title_hint: str) -> str:
    parsed = urlparse(url)
    tail = parsed.path.strip("/").split("/")[-1] if parsed.path.strip("/") else "item"
    base = sanitize_filename(title_hint or tail or "x_export", 70)
    folder = os.path.join("output", base)
    i = 2
    while os.path.exists(folder):
        folder = os.path.join("output", f"{base}_{i}")
        i += 1
    ensure_dir(folder)
    return folder


def clean_html_fragment(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for a in soup.find_all("a"):
        href = a.get("href")
        if href and href.startswith("/"):
            a["href"] = urljoin("https://x.com", href)

    return str(soup)


def remove_noise_from_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup.find_all(["button", "svg", "script", "style", "nav"]):
        tag.decompose()

    noise_selectors = [
        '[aria-hidden="true"]',
        '[role="button"]',
        '[role="toolbar"]',
        '[role="navigation"]',
        '[data-testid="like"]',
        '[data-testid="reply"]',
        '[data-testid="retweet"]',
        '[data-testid="bookmark"]',
        '[data-testid="caret"]',
        '[data-testid="app-bar-close"]',
    ]
    for sel in noise_selectors:
        for elt in soup.select(sel):
            elt.decompose()

    return str(soup)


def collect_images_from_html(html: str):
    soup = BeautifulSoup(html, "html.parser")
    urls = []

    for img in soup.find_all("img"):
        src = img.get("src")
        if not src:
            continue

        lower = src.lower()

        if "profile_images" in lower:
            continue
        if "emoji" in lower:
            continue
        if "abs-0.twimg.com" in lower:
            continue
        urls.append(src)

    return list(dict.fromkeys(urls))


def replace_img_srcs_with_local(html: str, mapping: dict) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for img in soup.find_all("img"):
        src = img.get("src")
        if src in mapping:
            img["src"] = mapping[src]
            if not img.get("alt"):
                img["alt"] = "image"

    return str(soup)


def save_images(folder: str, image_urls, session: requests.Session):
    ensure_dir(os.path.join(folder, "media"))
    mapping = {}

    for url in image_urls:
        if not url:
            continue

        data = download_file(url, session)
        if not data:
            continue

        content_hash = hashlib.sha256(data).hexdigest()[:12]
        ext = ext_from_url(url, ".jpg")
        name = f"{content_hash}{ext}"
        out_path = os.path.join(folder, "media", name)

        if not os.path.exists(out_path):
            with open(out_path, "wb") as f:
                f.write(data)

        mapping[url] = f"media/{name}"

    return mapping


def write_text(path: str, text: str):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def extract_status(page):
    js = """
    () => {
      const articles = Array.from(document.querySelectorAll('article'));
      if (articles.length === 0) return null;

      function extractPost(article) {
        // Author display name and handle from User-Name testid
        const userNameEl = article.querySelector('[data-testid="User-Name"]');
        let displayName = '';
        let handle = '';
        if (userNameEl) {
          const links = Array.from(userNameEl.querySelectorAll('a[role="link"]'));
          if (links.length > 0) {
            displayName = links[0].textContent.trim();
          }
          for (const a of userNameEl.querySelectorAll('a')) {
            const href = a.getAttribute('href') || '';
            const m = href.match(/^\\/([A-Za-z0-9_]+)$/);
            if (m) { handle = m[1].toLowerCase(); break; }
          }
        }

        // Timestamp
        const timeEl = article.querySelector('time[datetime]');
        const timestamp = timeEl ? (timeEl.getAttribute('datetime') || '') : '';

        // Twitter Article posts (twitterArticleReadView) must use the richtext body,
        // NOT tweetText — which may match an embedded tweet inside the article.
        const isArticlePost = !!article.querySelector('[data-testid="twitterArticleReadView"]');

        const articleBodyEl = isArticlePost ? (
          article.querySelector('[data-testid="twitterArticleRichTextView"]') ||
          article.querySelector('[data-testid="longformRichTextComponent"]')
        ) : null;
        const articleTitleEl = article.querySelector('[data-testid="twitter-article-title"]');

        // For regular tweets: tweetText → div[lang] fallback
        const textEl = !isArticlePost && (
          article.querySelector('[data-testid="tweetText"]') ||
          article.querySelector('div[lang]')
        );

        let textHtml, textPlain;
        if (textEl) {
          textHtml = textEl.innerHTML;
          textPlain = (textEl.innerText || '').trim();
        } else if (articleBodyEl) {
          const titleHtml = articleTitleEl
            ? '<h2>' + articleTitleEl.innerHTML + '</h2>'
            : '';
          textHtml = titleHtml + articleBodyEl.innerHTML;
          textPlain = ((articleTitleEl ? articleTitleEl.innerText.trim() + ' ' : '') +
                       (articleBodyEl.innerText || '')).trim();
        } else {
          textHtml = '';
          textPlain = '';
        }

        // Content images from tweetPhoto (not profile pics, not icons)
        const photoImgs = Array.from(
          article.querySelectorAll('[data-testid="tweetPhoto"] img')
        ).map(img => img.src).filter(src => src && !src.includes('emoji'));

        // Video poster thumbnails
        const videoPosters = Array.from(article.querySelectorAll('video[poster]'))
          .map(v => v.poster).filter(Boolean);

        return { displayName, handle, timestamp, textHtml, textPlain,
                 imageUrls: [...photoImgs, ...videoPosters] };
      }

      const first = extractPost(articles[0]);
      const authorHandle = first.handle;
      const posts = [{ ...first, isOriginal: true }];

      // Include subsequent articles by the same author (thread continuation)
      for (let i = 1; i < articles.length; i++) {
        const post = extractPost(articles[i]);
        if (post.handle === authorHandle && post.textPlain) {
          posts.push({ ...post, isOriginal: false });
        }
      }

      return {
        authorDisplayName: first.displayName,
        authorHandle: authorHandle,
        posts: posts
      };
    }
    """

    try:
        return page.evaluate(js)
    except Exception:
        return None


def extract_article(page):
    js = """
    () => {
      // Primary strategy: use the engagement stats bar [role="group"] as a navigation
      // anchor. The article body is the next sibling; the title is in the parent header.
      const statsGroup = document.querySelector('main [role="group"]');

      let bodyEl = null;
      let titleText = '';
      let authorDisplayName = '';
      let authorHandle = '';
      let timestamp = '';

      if (statsGroup) {
        // The stats group is wrapped in a single-child div (statsWrapper).
        // The article body is the NEXT SIBLING of statsWrapper inside the grandparent.
        const statsWrapper = statsGroup.parentElement;
        const grandparent = statsWrapper ? statsWrapper.parentElement : null;

        // Article body = next sibling of the stats wrapper
        bodyEl = statsWrapper ? statsWrapper.nextElementSibling : null;

        // Title and author: siblings of statsWrapper inside grandparent
        // grandparent children: [title, author block, stats wrapper, article body, ...]
        if (grandparent) {
          for (const child of grandparent.children) {
            if (child === statsWrapper || child === bodyEl) break;
            const text = (child.innerText || '').trim();
            // Title: short, meaningful text (not author block which includes newlines)
            if (!titleText && text.length > 5 && text.length < 400
                && !child.querySelector('time')) {
              titleText = text;
            }
            // Author block: contains a time element
            const timeEl = child.querySelector('time[datetime]');
            if (timeEl) {
              timestamp = timeEl.getAttribute('datetime') || '';
              for (const a of child.querySelectorAll('a')) {
                const href = a.getAttribute('href') || '';
                const m = href.match(/^\\/([A-Za-z0-9_]+)$/);
                if (m && !['i', 'search', 'explore', 'login'].includes(m[1])) {
                  if (!authorHandle) authorHandle = m[1];
                  if (!authorDisplayName) {
                    const nameText = (a.textContent || '')
                      .replace(/Verified account/gi, '')
                      .trim().split('\\n')[0].trim();
                    if (nameText.length > 0) authorDisplayName = nameText;
                  }
                  if (authorHandle && authorDisplayName) break;
                }
              }
            }
          }
        }

        // Clean the article body before extracting HTML
        if (bodyEl) {
          // Code block structure: <div wrapper><div header (lang+btn)><pre><code>
          // Remove the header bar = previousElementSibling of <pre>
          bodyEl.querySelectorAll('pre').forEach(preEl => {
            const prev = preEl.previousElementSibling;
            if (prev) prev.remove();
          });
          // Remove remaining interactive noise
          ['[role="button"]', '[role="toolbar"]', 'button', 'nav'].forEach(sel => {
            bodyEl.querySelectorAll(sel).forEach(e => e.remove());
          });
        }
      }

      // Fallback: candidate-scoring if statsGroup not found
      if (!bodyEl) {
        const BLOCK_NOISE = ['[role="button"]','[role="toolbar"]','[role="group"]','button','nav'];
        const candidates = [];
        const tryEl = el => {
          if (!el) return;
          const text = (el.innerText || '').trim();
          if (text.length >= 200) candidates.push({ el, len: text.length });
        };
        ['main article','main [role="article"]','main section','article'].forEach(sel => {
          document.querySelectorAll(sel).forEach(tryEl);
        });
        if (candidates.length > 0) {
          candidates.sort((a, b) => b.len - a.len);
          bodyEl = candidates[0].el;
          BLOCK_NOISE.forEach(sel => bodyEl.querySelectorAll(sel).forEach(e => e.remove()));
          bodyEl.querySelectorAll('pre').forEach(preEl => {
            const prev = preEl.previousElementSibling;
            if (prev) prev.remove();
          });
        }
      }

      // Title fallback: og:title (but "X" is useless — skip it)
      if (!titleText || titleText.length < 3) {
        const ogTitle = document.querySelector('meta[property="og:title"]')?.content || '';
        if (ogTitle && ogTitle !== 'X') titleText = ogTitle;
        else titleText = document.title || '';
      }

      return {
        title: titleText,
        html: bodyEl ? (bodyEl.innerHTML || '') : '',
        text: bodyEl ? (bodyEl.innerText || '').trim() : '',
        authorDisplayName,
        authorHandle,
        timestamp
      };
    }
    """

    try:
        data = page.evaluate(js)
    except Exception:
        data = {"title": page.title(), "html": "", "text": "",
                "authorDisplayName": "", "authorHandle": "", "timestamp": ""}

    return data


def export_status(page, url: str, folder: str, session: requests.Session):
    data = extract_status(page)
    meta = extract_meta(page)

    if not data or not data.get("posts"):
        html = page.content()
        save_debug_html(folder, "debug_status_page.html", html)
        raise RuntimeError(
            "Could not extract tweet/thread content. "
            "Saved debug_status_page.html for inspection."
        )

    posts = data["posts"]
    # Fail loudly if every post has empty text AND no images (silent partial failure)
    if all(not (p.get("textPlain") or "").strip() and not p.get("imageUrls")
           for p in posts):
        html = page.content()
        save_debug_html(folder, "debug_status_page.html", html)
        raise RuntimeError(
            "Extracted posts but every one has empty text and no images. "
            "Saved debug_status_page.html for inspection."
        )
    display_name = data.get("authorDisplayName") or extract_handle_from_url(url)
    handle = data.get("authorHandle") or extract_handle_from_url(url)

    # Header
    author_line = f"# Post by {display_name} (@{handle})" if display_name else f"# @{handle}"
    first_ts = posts[0].get("timestamp", "")
    date_str = format_timestamp(first_ts)

    lines = [author_line, ""]
    lines.append(f"Source: {url}")
    if date_str:
        lines.append(f"Date: {date_str}")
    lines.append("")

    total_images = []

    for idx, post in enumerate(posts):
        if idx > 0:
            lines.append("\n---\n")

        # Convert tweet text HTML to Markdown
        text_html = clean_html_fragment(post.get("textHtml") or "")
        if text_html:
            text_html = remove_noise_from_html(text_html)
            # Collect and download images embedded in the text body (Twitter Articles)
            inline_img_urls = collect_images_from_html(text_html)
            if inline_img_urls:
                inline_mapping = save_images(folder, inline_img_urls, session)
                total_images.extend(inline_mapping.values())
                text_html = replace_img_srcs_with_local(text_html, inline_mapping)
            md_text = html_to_markdown(text_html).strip()
            # Remove external link wrappers around locally-downloaded inline images
            md_text = re.sub(
                r'\[!\[([^\]]*)\]\((media/[^)]+)\)\]\([^)]*\)',
                r'![\1](\2)',
                md_text,
            )
            if md_text:
                lines.append(md_text)
                lines.append("")

        # Download and embed images inline
        img_urls = post.get("imageUrls") or []
        if img_urls:
            mapping = save_images(folder, img_urls, session)
            total_images.extend(mapping.values())
            for local_path in mapping.values():
                lines.append(f"![image]({local_path})")
            lines.append("")

    final_md = "\n".join(lines).rstrip() + "\n"
    md_filename = sanitize_filename(f"Post by {display_name} (@{handle})" if display_name and handle else "post") + ".md"
    write_text(os.path.join(folder, md_filename), final_md)

    with open(os.path.join(folder, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "type": "status",
                "source_url": url,
                "title": meta.get("title", ""),
                "description": meta.get("description", ""),
                "author": f"@{handle}",
                "date": date_str,
                "post_count": len(posts),
                "downloaded_images": total_images,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
    return md_filename


def export_article(page, url: str, folder: str, session: requests.Session):
    data = extract_article(page)
    meta = extract_meta(page)

    if not data.get("html") or not data.get("text"):
        html = page.content()
        save_debug_html(folder, "debug_article_page.html", html)
        raise RuntimeError(
            "Could not extract article content. "
            "Saved debug_article_page.html for inspection."
        )

    title = first_non_empty(data.get("title"), meta.get("title"), "X Article")
    display_name = data.get("authorDisplayName") or ""
    handle = data.get("authorHandle") or ""
    date_str = format_timestamp(data.get("timestamp") or "")

    html = clean_html_fragment(data["html"])
    html = remove_noise_from_html(html)
    html = fix_inline_divs(html)

    image_urls = collect_images_from_html(html)
    mapping = save_images(folder, image_urls, session)

    if mapping:
        html = replace_img_srcs_with_local(html, mapping)

    article_md = html_to_markdown(html)
    # Remove external link wrappers from locally-downloaded images:
    # [![alt](media/img.jpg)](https://x.com/...) → ![alt](media/img.jpg)
    article_md = re.sub(
        r'\[!\[([^\]]*)\]\((media/[^)]+)\)\]\([^)]*\)',
        r'![\1](\2)',
        article_md,
    )

    # Build header
    header_lines = [f"# {title}", ""]
    if display_name and handle:
        header_lines.append(f"By {display_name} (@{handle})")
    elif handle:
        header_lines.append(f"By @{handle}")
    header_lines.append(f"Source: {url}")
    if date_str:
        header_lines.append(f"Date: {date_str}")
    header_lines.append("")

    final_md = "\n".join(header_lines) + "\n" + article_md

    md_filename = sanitize_filename(title) + ".md"
    write_text(os.path.join(folder, md_filename), final_md)

    with open(os.path.join(folder, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "type": "article",
                "source_url": url,
                "title": title,
                "description": meta.get("description", ""),
                "author": f"@{handle}" if handle else "",
                "date": date_str,
                "downloaded_images": list(mapping.values()),
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
    return md_filename


def open_page(context, url: str):
    page = context.new_page()
    page.set_default_timeout(DEFAULT_WAIT_MS)
    page.goto(url, wait_until="domcontentloaded")
    time.sleep(2.0)
    page_scroll(page)
    return page


def launch_context(playwright, profile_dir: str = None, headless: bool = True):
    chromium = playwright.chromium

    if profile_dir:
        ensure_dir(profile_dir)
        context = chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=headless,
            viewport={"width": 1400, "height": 1200},
            user_agent=USER_AGENT,
        )
        return context

    browser = chromium.launch(headless=headless)
    context = browser.new_context(
        viewport={"width": 1400, "height": 1200},
        user_agent=USER_AGENT,
    )
    return context


def main():
    # Ensure stdout/stderr can handle Unicode (emoji, non-Latin chars) on Windows
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    if len(sys.argv) < 2:
        print("Usage:")
        print("  python scrape.py <x_url>")
        print("Optional environment variables:")
        print("  X_PROFILE_DIR=./x_profile   # reuse logged-in browser profile")
        print("  X_HEADLESS=0                # show browser window")
        sys.exit(1)

    url = normalize_url(sys.argv[1])

    if "x.com" not in url:
        print("Error: provide an x.com or twitter.com URL.")
        sys.exit(1)

    page_type = "status" if is_status_url(url) else "article" if is_article_url(url) else "unknown"
    if page_type == "unknown":
        print("Error: URL must contain either /status/ or /article/")
        sys.exit(1)

    profile_dir = os.environ.get("X_PROFILE_DIR", "").strip() or None
    headless = os.environ.get("X_HEADLESS", "1").strip() not in {"0", "false", "False"}

    with sync_playwright() as p:
        context = launch_context(p, profile_dir=profile_dir, headless=headless)

        try:
            page = open_page(context, url)
            meta = extract_meta(page)
            folder = choose_output_folder(url, meta.get("title") or page.title())
            session = cookie_session_from_context(context)

            if page_type == "status":
                md_file = export_status(page, url, folder, session)
            else:
                md_file = export_article(page, url, folder, session)

            write_text(os.path.join(folder, "source_url.txt"), url + "\n")

            print(f"Saved to: {folder}")
            print("Created:")
            print(f"  {folder}\\{md_file}")
            print(f"  {folder}\\metadata.json")
            media_dir = os.path.join(folder, "media")
            if os.path.isdir(media_dir):
                print(f"  {folder}\\media\\")

        except PlaywrightTimeoutError:
            print("Error: page load timed out.")
            sys.exit(2)
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(3)
        finally:
            try:
                context.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()