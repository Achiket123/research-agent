import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

import config


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(requests.RequestException),
    reraise=False,
)
def _scrape_http(url, timeout=45):
    endpoint = f"{config.FIRECRAWL_API_URL}/v1/scrape"
    payload = {"url": url, "formats": ["markdown"]}
    response = requests.post(endpoint, json=payload, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    return data.get("data", {}).get("markdown")


def scrape(url, timeout=45):
    """
    Scrapes a single URL through the self-hosted Firecrawl API with tenacity retries,
    and returns clean markdown or None if the scrape failed.
    """
    try:
        markdown = _scrape_http(url, timeout=timeout)
        if markdown:
            print(f"  [Scraper] ✅ Successfully scraped ({len(markdown)} chars): {url}")
            return markdown
        else:
            print(f"  [Scraper] ⚠️ Empty content returned for: {url}")
            return None
    except Exception as error:
        print(f"  [Scraper] ⚠️ Skipped unscrapable/blocked URL ({url}): {error}")
        return None
