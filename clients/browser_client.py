import config

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
except ImportError:
    sync_playwright = None
    PlaywrightTimeoutError = TimeoutError


_playwright = None
_browser = None


DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def _get_browser():
    """
    Connects to an already-running Chromium/Playwright browser if configured,
    otherwise launches a local headless Chromium instance.

    Supported env/config values:

    PLAYWRIGHT_BROWSER_WS_URL:
        WebSocket endpoint for a Playwright browser server.
        Example: ws://playwright-server:3000/...

    PLAYWRIGHT_CDP_URL:
        Chrome DevTools Protocol endpoint for an existing Chromium.
        Example: http://localhost:9222
    """
    global _playwright, _browser

    if sync_playwright is None:
        raise RuntimeError("playwright is not installed")

    if _browser is not None:
        try:
            if _browser.is_connected():
                return _browser
        except Exception:
            # Browser connection died; recreate below.
            pass

    _playwright = sync_playwright().start()

    ws_url = getattr(config, "PLAYWRIGHT_BROWSER_WS_URL", "")
    cdp_url = getattr(config, "PLAYWRIGHT_CDP_URL", "")

    if ws_url:
        print(f"  [Browser] Connecting to Playwright browser server: {ws_url}")
        _browser = _playwright.chromium.connect(ws_url)
    elif cdp_url:
        print(f"  [Browser] Connecting to Chromium CDP endpoint: {cdp_url}")
        _browser = _playwright.chromium.connect_over_cdp(cdp_url)
    else:
        print(
            "  [Browser] No PLAYWRIGHT_BROWSER_WS_URL or PLAYWRIGHT_CDP_URL set. "
            "Launching local Chromium."
        )
        _browser = _playwright.chromium.launch(headless=True)

    return _browser


def _looks_like_pdf(body):
    if not body:
        return False

    return body.lstrip().startswith(b"%PDF-")


def _url_is_pdf(url):
    path = (url or "").lower().split("?")[0]
    return path.endswith(".pdf")


def fetch_pdf_bytes(url, timeout_ms=None):
    """
    Downloads PDF/document bytes using Playwright Chromium.

    Handles two common cases:
    1. The server triggers a browser download.
    2. The PDF is rendered inline in the browser.

    Returns bytes on success, None on failure.
    """
    if sync_playwright is None:
        print("  [Browser] playwright is not installed; skipping browser download")
        return None

    timeout_ms = timeout_ms or getattr(config, "BROWSER_DOWNLOAD_TIMEOUT_MS", 60000)
    download_event_timeout = getattr(config, "BROWSER_DOWNLOAD_EVENT_TIMEOUT_MS", 3000)

    expected_pdf = _url_is_pdf(url)

    try:
        browser = _get_browser()
    except Exception as error:
        print(f"  [Browser] could not start/connect browser: {error}")
        return None

    user_agent = getattr(config, "BROWSER_USER_AGENT", "") or DEFAULT_USER_AGENT

    context = browser.new_context(
        accept_downloads=True,
        user_agent=user_agent,
        viewport={"width": 1366, "height": 850},
        locale="en-US",
    )

    page = context.new_page()

    try:
        response = None
        download = None

        # First try to catch a real browser download event.
        #
        # If the PDF is served with Content-Disposition: attachment,
        # Chromium usually emits a download event quickly.
        try:
            with page.expect_download(timeout=download_event_timeout) as download_info:
                response = page.goto(
                    url,
                    timeout=timeout_ms,
                    wait_until="domcontentloaded",
                )
            download = download_info.value
        except PlaywrightTimeoutError:
            # No download event. It may still be an inline PDF.
            pass
        except Exception as error:
            print(f"  [Browser] navigation failed for {url}: {error}")

        # Case 1: browser download event.
        if download is not None:
            try:
                downloaded_path = download.path()

                with open(downloaded_path, "rb") as fh:
                    body = fh.read()

                if expected_pdf and not _looks_like_pdf(body):
                    print(f"  [Browser] downloaded file does not look like a PDF: {url}")
                    return None

                print(f"  [Browser] downloaded via browser download event: {url}")
                return body

            except Exception as error:
                print(f"  [Browser] failed reading download for {url}: {error}")

        # Case 2: inline PDF navigation response.
        if response is not None:
            content_type = (response.headers.get("content-type") or "").lower()
            final_url = response.url or url

            if "pdf" in content_type or _url_is_pdf(final_url):
                try:
                    body = response.body()

                    if expected_pdf and not _looks_like_pdf(body):
                        print(f"  [Browser] response body does not look like a PDF: {url}")
                    else:
                        print(f"  [Browser] fetched PDF from navigation response: {url}")
                        return body

                except Exception as error:
                    print(f"  [Browser] could not read response body for {url}: {error}")

        # Fallback: use the same browser context cookies/session for a direct request.
        #
        # This is useful when the first navigation established cookies or cleared
        # a simple JS-based gate, but the PDF itself can now be fetched directly.
        try:
            api_response = page.request.get(url, timeout=timeout_ms)

            if api_response.ok:
                body = api_response.body()
                content_type = (api_response.headers.get("content-type") or "").lower()

                if _looks_like_pdf(body) or "pdf" in content_type:
                    print(f"  [Browser] fetched PDF via page.request fallback: {url}")
                    return body

                if expected_pdf:
                    print(f"  [Browser] page.request fallback did not return a PDF: {url}")
            else:
                print(
                    f"  [Browser] page.request fallback returned HTTP {api_response.status}: {url}"
                )

        except Exception as error:
            print(f"  [Browser] page.request fallback failed for {url}: {error}")

        return None

    finally:
        try:
            context.close()
        except Exception:
            pass
