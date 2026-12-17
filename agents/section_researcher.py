import json
import logging
from llm import call_llm, call_llm_json
from agents import search_agent, scraper_agent, extractor_agent, prompts_manager
from clients import vector_store, db_client
from skills import get_skill

logger = logging.getLogger(__name__)

QUERY_GEN_SYSTEM = (
    "You are a specialized market research intelligence agent. Given a research topic, core subject, "
    "and target report section cluster, generate 3 to 5 highly targeted, specific search queries "
    "designed to find empirical data, statistics, company filings, pricing, market size figures, "
    "regulations, or trends for that specific section cluster.\n\n"
    "Strictly avoid customs directory databases like Zauba, Volza, or Seair.\n"
    "Target authoritative industry reports, distributor catalogs, financial disclosures, government policies, "
    "and trade publications.\n\n"
    "Return JSON: {\"queries\": [string]}"
)

SECTION_WRITE_SYSTEM = (
    "You are a senior market analyst at a top management consultancy writing a formal, "
    "highly detailed section for an industry market research report. "
    "Use ONLY the provided scraped evidence, competitor data, and prior section context. "
    "Do NOT make up numbers or invent facts. If certain specific data points are absent in the evidence, "
    "state the observed market state objectively without hallucinating.\n\n"
    "Format with clear Markdown headers (e.g. ### for subsections), bullet points, and data tables where applicable. "
    "Be thorough, analytical, and professional."
)

def generate_section_queries(topic: str, core_subject: str, cluster_name: str, cluster_description: str, skill_name: str = None, user_id: int = None) -> list:
    """Generates 3-5 precision queries tailored specifically for a report section cluster."""
    user = (
        f"Topic: {topic}\n"
        f"Core Subject: {core_subject}\n"
        f"Section Cluster: {cluster_name}\n"
        f"Cluster Focus & Content Needed: {cluster_description}\n"
    )
    system_prompt = prompts_manager.get_effective_system_prompt("section_researcher_query", QUERY_GEN_SYSTEM, user_id=user_id)
    try:
        res = call_llm_json(system_prompt, user, max_tokens=400)
        queries = res.get("queries", [])
        if queries:
            return queries
    except Exception as e:
        logger.warning(f"Error generating section queries for {cluster_name}: {e}")
    
    return [f"{core_subject} {cluster_name} market data", f"{topic} {cluster_name}"]

def execute_section_research(topic: str, core_subject: str, cluster_name: str, cluster_description: str, aliases: list = None, skill_name: str = None, user_id: int = None, run_id: int = None) -> tuple:
    """
    Executes section-targeted search and scraping pass:
    1. Generates targeted search queries for the section.
    2. Searches via SearXNG and scrapes via Firecrawl.
    3. Indexes scraped snippets into pgvector vector_store.
    4. Extracts structured company/pricing data if relevant.
    Returns (scraped_pages, extracted_companies).
    """
    aliases = aliases or [core_subject, topic]
    queries = generate_section_queries(topic, core_subject, cluster_name, cluster_description, skill_name, user_id)
    print(f"  [{cluster_name}] Generated targeted search queries: {queries}")
    
    urls = search_agent.find_sources(queries)
    if not urls:
        print(f"  [{cluster_name}] No URLs found for queries.")
        return [], []
        
    pages = scraper_agent.scrape_sources(urls)
    
    # Store evidence in vector store
    for page in pages:
        url = page.get("url", "")
        content = page.get("content", "")
        if content:
            # Chunk content for vector store
            chunks = [content[i:i+1000] for i in range(0, min(len(content), 4000), 800)]
            for chunk in chunks:
                try:
                    vector_store.add_evidence(source_url=url, content=chunk, topic=topic)
                except Exception as err:
                    logger.warning(f"Error adding vector evidence: {err}")

    # Extract structured company records if any
    companies = extractor_agent.extract(pages, core_subject=core_subject, aliases=aliases, user_id=user_id)
    if companies and run_id:
        for c in companies:
            try:
                db_client.save_company(run_id, c, c.get("source_url"))
            except Exception as err:
                logger.warning(f"Error saving company: {err}")
                
    return pages, companies

def write_section_markdown(cluster_name: str, section_headers: list, topic: str, core_subject: str, evidence_pages: list, companies: list, prior_report_context: str = "", user_id: int = None) -> str:
    """
    Drafts the section Markdown content based strictly on retrieved evidence and prior report context.
    """
    headers_str = "\n".join(section_headers)
    page_snippets = []
    for p in evidence_pages[:6]:
        url = p.get("url", "Source")
        content = (p.get("content") or "")[:800]
        page_snippets.append(f"SOURCE ({url}):\n{content}")
    
    evidence_text = "\n\n".join(page_snippets) if page_snippets else "No section-specific scraped pages found."
    companies_text = json.dumps(companies[:8], indent=2) if companies else "No structured company records."
    
    user_prompt = (
        f"Research Topic: {topic}\n"
        f"Core Subject: {core_subject}\n"
        f"Section Cluster: {cluster_name}\n"
        f"Required Section Headers to Cover:\n{headers_str}\n\n"
        f"Prior Report Draft Context (for continuity):\n{prior_report_context[-2000:] if prior_report_context else 'None (First section)'}\n\n"
        f"Fresh Scraped Evidence for this Section:\n{evidence_text}\n\n"
        f"Structured Competitor/Product Data:\n{companies_text}\n\n"
        "Instructions:\n"
        "Write the Markdown content for the required section headers. Include specific numbers, company names, "
        "trends, and figures present in the evidence. Do NOT include an Executive Summary or overall report title here; "
        "only write the specified sections. Start directly with the first assigned H2 header."
    )
    
    system_prompt = prompts_manager.get_effective_system_prompt("section_writer", SECTION_WRITE_SYSTEM, user_id=user_id)
    section_md = call_llm(system_prompt, user_prompt, max_tokens=1800)
    return section_md.strip()
