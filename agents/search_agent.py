import time

from clients import search_client
import config

DENIED_DOMAINS = [
    "zauba.com",
    "volza.com",
    "seair.co.in",
    "cybex.in",
    "eximin.net",
    "exportgenius.in",
    "trademo.com",
    "52wmb.com",
    "importgenius.com",
]


def _is_denied(url):
    url_lower = (url or "").lower()
    return any(domain in url_lower for domain in DENIED_DOMAINS)


def find_sources(search_queries):
    seen = set()
    collected_urls = []

    # Run all search queries and gather candidate URLs across the entire search plan.
    for query in search_queries:
        results = search_client.search(query, num_results=10)
        for url in results:
            if not url or url in seen:
                continue

            if _is_denied(url):
                print(f"  [Search] Excluded denied domain: {url}")
                continue

            seen.add(url)
            collected_urls.append(url)

        time.sleep(0.3)

    # Fallback to simplified broad search if primary queries returned very few results.
    if len(collected_urls) < 3 and search_queries:
        fallback_query = search_queries[0].replace("manufacturers", "").replace("suppliers", "").strip()
        print(f"  [Search] Running fallback broad query: '{fallback_query}'...")
        results = search_client.search(fallback_query, num_results=10)
        for url in results:
            if not url or url in seen:
                continue

            if _is_denied(url):
                print(f"  [Search] Excluded denied domain: {url}")
                continue

            seen.add(url)
            collected_urls.append(url)

    final_urls = collected_urls[:config.MAX_SOURCES]
    print(
        f"  [Search] Selected {len(final_urls)} target URLs out of "
        f"{len(collected_urls)} candidate URLs found."
    )
    return final_urls
