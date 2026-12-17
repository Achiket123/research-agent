import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

import config


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type((requests.RequestException, ValueError)),
    reraise=False,
)
def _search_http(query, num_results=5, timeout=40):
    endpoint = f"{config.SEARXNG_URL}/search"
    params = {"q": query, "format": "json"}
    response = requests.get(endpoint, params=params, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    results = data.get("results", [])[:num_results]
    return [item["url"] for item in results if "url" in item]


def search(query, num_results=5, timeout=40):
    """
    Queries SearXNG and returns a list of result URLs.
    Retries up to 3 times on transient failures using tenacity exponential backoff.
    Returns an empty list on failure so the calling agent can continue.
    """
    try:
        return _search_http(query, num_results=num_results, timeout=timeout)
    except Exception as error:
        print(f"  [Search] ⚠️ SearXNG query failed after retries for '{query}': {error}")
        return []
