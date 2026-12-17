from clients import firecrawl_client, tika_client, document_client


def scrape_sources(urls):
    """
    Scrapes every URL and returns a list of {url, content, source_type}
    dicts. Web pages go through Firecrawl. Documents (PDF, Word, Excel,
    PowerPoint) are downloaded directly and extracted through the
    self-hosted Tika server instead, since Firecrawl's scraping is tuned
    for HTML, not office document formats.

    Downstream stages (extraction, vector storage, fact-checking) only
    ever see url and content, so a source being a webpage or a document
    makes no difference past this point.
    """
    pages = []
    for url in urls:
        if document_client.is_document_url(url):
            content, source_type = _scrape_as_document(url)
        else:
            content = firecrawl_client.scrape(url)
            source_type = "webpage"
            if not content:
                # some document links do not carry a file extension,
                # so retry as a document before giving up on this url
                content, source_type = _scrape_as_document(url)

        if content:
            pages.append({"url": url, "content": content, "source_type": source_type})

    return pages


def _scrape_as_document(url):
    file_bytes = document_client.download(url)
    if not file_bytes:
        return None, "document"
    text = tika_client.extract_text(file_bytes)
    return text, "document"
