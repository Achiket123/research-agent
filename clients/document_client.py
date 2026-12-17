import requests

import config
from clients import browser_client


DOCUMENT_EXTENSIONS = (
    ".pdf",
    ".doc",
    ".docx",
    ".ppt",
    ".pptx",
    ".xls",
    ".xlsx",
)


def is_document_url(url):
    """
    Checks the URL path for a known document extension. This is a fast
    first pass; some document links do not carry a file extension, so the
    scraper also falls back to this path when a normal web scrape fails.
    """
    path = url.lower().split("?")[0]
    return path.endswith(DOCUMENT_EXTENSIONS)


def is_pdf_url(url):
    path = (url or "").lower().split("?")[0]
    return path.endswith(".pdf")


def _download_with_requests(url, timeout=60):
    """
    Normal requests-based download. Kept as a fallback and also used for
    non-PDF document types unless browser fallback is enabled.
    """
    headers = {
        "User-Agent": getattr(config, "BROWSER_USER_AGENT", "")
        or browser_client.DEFAULT_USER_AGENT,
        "Accept": "application/pdf,application/octet-stream,*/*",
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=timeout,
            allow_redirects=True,
        )
        response.raise_for_status()
        return response.content

    except requests.RequestException as error:
        print(f"  [Download] requests failed for {url}: {error}")
        return None


def download(url, timeout=60):
    """
    Downloads document bytes.

    Preferred behavior:
    - For obvious .pdf URLs, use Playwright Chromium first.
    - Fall back to requests if browser download fails.
    - If requests fails for any document URL, optionally retry with browser.

    The returned bytes are still passed to Tika exactly as before.
    """
    browser_timeout_ms = getattr(
        config,
        "BROWSER_DOWNLOAD_TIMEOUT_MS",
        timeout * 1000,
    )

    browser_attempted = False

    # Prefer browser for PDF URLs because many sites block plain requests.
    if is_pdf_url(url) and getattr(config, "USE_BROWSER_FOR_PDF", True):
        body = browser_client.fetch_pdf_bytes(
            url,
            timeout_ms=browser_timeout_ms,
        )
        browser_attempted = True

        if body:
            print(f"  [Download] browser downloaded {len(body)} bytes: {url}")
            return body

        print(f"  [Download] browser PDF download failed, falling back to requests: {url}")

    # Normal HTTP fallback.
    body = _download_with_requests(url, timeout=timeout)
    if body:
        print(f"  [Download] requests downloaded {len(body)} bytes: {url}")
        return body

    # If requests failed, optionally try browser as a general fallback.
    #
    # This helps when the URL does not end in .pdf but still returns a PDF,
    # or when the document is behind a basic JS/browser check.
    if (
        not browser_attempted
        and getattr(config, "USE_BROWSER_FALLBACK_ON_REQUEST_FAILURE", True)
    ):
        body = browser_client.fetch_pdf_bytes(
            url,
            timeout_ms=browser_timeout_ms,
        )

        if body:
            print(f"  [Download] browser fallback downloaded {len(body)} bytes: {url}")
            return body

    return None
