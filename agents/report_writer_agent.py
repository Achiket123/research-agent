import os
import base64
import mimetypes

from llm import call_llm
from clients import db_client
import charts

SUMMARY_SYSTEM = (
    "You write the executive summary for a professional market research "
    "report, in the tone of a senior industry analyst writing for business "
    "stakeholders. Four to six sentences, plain prose, no bullet points. "
    "Do not open with a formulaic restatement like 'the market research "
    "has identified N competitors'. Instead, lead with the most important "
    "insight or market dynamic, then support it with specifics: pricing "
    "range, notable players, and dominant themes. Close with what this "
    "means for a company evaluating the market. Base every statement "
    "strictly on the data given."
)




def _pricing_cell(company):
    """
    Builds the Pricing / Terms cell from structured fields when available:
    the normalized (per-kg/per-litre) price first since it's comparable
    across suppliers, then grade, quote basis, and minimum order quantity
    as context. Falls back to the legacy plain-text pricing_model field
    for older records that predate structured pricing extraction.
    """
    pricing = company.get("pricing") or {}
    normalized = company.get("normalized_price")
    parts = []

    if isinstance(normalized, dict) and normalized.get("amount"):
        parts.append(f"{normalized.get('currency', '')} {normalized['amount']:,.0f}/{normalized.get('per', 'unit')}".strip())
    elif pricing.get("value") is not None and pricing.get("unit"):
        qty = pricing.get("unit_quantity") or 1
        parts.append(f"{pricing.get('currency') or ''} {pricing['value']:,.0f} for {qty:g}{pricing['unit']}".strip())
    elif company.get("pricing_model"):
        parts.append(company["pricing_model"])
    else:
        parts.append("Market Rate / On Request")

    if pricing.get("grade"):
        parts.append(f"grade: {pricing['grade']}")
    if pricing.get("basis"):
        parts.append(pricing["basis"].replace("_", " "))
    if pricing.get("min_order_qty"):
        parts.append(f"MOQ: {pricing['min_order_qty']}")

    return "; ".join(parts)


def _company_table(companies):
    if not companies:
        return "No structured competitor data was extracted for this run.\n\n"
    header = "| Company | Product / Grade | Target / Market | Pricing / Terms | Key Features |\n"
    divider = "|---|---|---|---|---|\n"
    rows = []
    for company in companies:
        name = company.get("company_name") or "Unknown"
        prod = company.get("product_name") or "Not specified"
        target = company.get("target_customer") or "Not specified"
        pricing = _pricing_cell(company)
        features = ", ".join(company.get("key_features") or []) or "Not specified"
        rows.append(f"| {name} | {prod} | {target} | {pricing} | {features} |\n")
    return header + divider + "".join(rows) + "\n"



def _bullet_list(items):
    if not items:
        return "None identified with sufficient supporting evidence.\n"
    return "".join(f"- {item}\n" for item in items)


def _sources_list(scraped_pages, companies):
    url_types = {}
    if scraped_pages:
        for page in scraped_pages:
            if isinstance(page, dict) and page.get("url"):
                url_types[page["url"]] = page.get("source_type", "webpage")
    if companies:
        for c in companies:
            if isinstance(c, dict) and c.get("source_url"):
                url_types.setdefault(c["source_url"], "webpage")
    if not url_types:
        return "No sources recorded.\n"
    lines = []
    for url in sorted(url_types):
        label = "document" if url_types[url] == "document" else "webpage"
        lines.append(f"- {url} ({label})\n")
    return "".join(lines)


def _source_note(source_urls, limit=5):
    if not source_urls:
        return ""
    unique = []
    for url in source_urls:
        if url and url not in unique:
            unique.append(url)
    if not unique:
        return ""
    shown = unique[:limit]
    extra = len(unique) - len(shown)
    text = ", ".join(shown)
    if extra > 0:
        text += f" (+{extra} more)"
    return text


def _figure(path, fig_num, title, source_urls=None):
    if not path or not fig_num or not os.path.exists(path):
        return "", None, None
    abs_path = os.path.abspath(path)
    mime_type = mimetypes.guess_type(abs_path)[0] or "image/png"
    with open(abs_path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode("ascii")
    source_note = _source_note(source_urls or [])
    source_html = f"<div class=\"figure-source\">Data sources: {source_note}</div>" if source_note else ""
    figure_html = (
        f"\n<figure class=\"report-figure\">\n"
        f"  <img src=\"data:{mime_type};base64,{encoded}\" alt=\"Figure {fig_num}: {title}\" />\n"
        f"  <figcaption><strong>Figure {fig_num}:</strong> {title}</figcaption>\n"
        f"  {source_html}\n"
        f"</figure>\n\n"
    )
    ref_label = f"Figure {fig_num} ({title})"
    return figure_html, ref_label, fig_num


def _synthesize_market_intel(topic, core_subject, companies, analysis, scraped_pages, user_id=None):
    if not scraped_pages and not companies:
        return {
            "recent_news_and_events": [],
            "policy_and_regulatory": [],
            "trade_and_import_export": [],
            "public_market_and_financial_signals": [],
            "recent_hurdles_and_risks": [],
            "market_size_and_business_numbers": [],
        }

    page_summaries = []
    for page in scraped_pages[:8]:
        url = page.get("url")
        content = (page.get("content") or "")[:1200]
        source_type = page.get("source_type", "webpage")
        page_summaries.append(
            f"SOURCE URL: {url}\nSOURCE TYPE: {source_type}\nCONTENT:\n{content}"
        )

    user = (
        f"Research topic: {topic}\n"
        f"Core subject: {core_subject or topic}\n"
        f"Structured competitor data summary: {analysis.get('pricing_summary', '')}\n"
        f"Feature themes: {analysis.get('feature_themes', [])}\n"
        "Scraped sources:\n" + "\n\n".join(page_summaries)
    )

    system = (
        "You are a senior market research analyst. Using only the supplied source excerpts, "
        "extract concise business intelligence for a market research report. "
        "Return only JSON with these keys:\n"
        '{"recent_news_and_events":[string],'
        '"policy_and_regulatory":[string],'
        '"trade_and_import_export":[string],'
        '"public_market_and_financial_signals":[string],'
        '"recent_hurdles_and_risks":[string],'
        '"market_size_and_business_numbers":[string]}\n'
        "Rules:\n"
        "- Prefer concrete numbers, dates, capacities, prices, margins, shipment counts, tariffs, compliance mentions, "
        "and financial disclosures when present.\n"
        "- Include news from authoritative business/news outlets when visible in the sources.\n"
        "- Include import/export, customs, trade, or distribution signals when visible in the sources.\n"
        "- Include government policy, regulatory, or compliance notes when visible in the sources.\n"
        "- Include public-company or market-number mentions when visible in the sources.\n"
        "- If a category has no support, return an empty list for it.\n"
        "- Do not invent facts that are not in the supplied text."
    )

    from llm import call_llm_json

    return call_llm_json(system, user, max_tokens=1400)


from agents import prompts_manager


def write_report(topic, companies, analysis, fact_check_notes, scraped_pages=None,
                  run_id=None, core_subject=None, user_id=None, accumulated_markdown=None):
    scraped_pages = scraped_pages or []
    run_id = run_id or "run"
    accumulated_markdown = accumulated_markdown or ""

    chart_dir = os.path.abspath("output/charts")

    pricing_bar = charts.generate_pricing_bar_chart(
        companies, os.path.join(chart_dir, f"{run_id}_pricing_bar.png")
    )
    price_histogram = charts.generate_price_histogram(
        companies, os.path.join(chart_dir, f"{run_id}_price_histogram.png")
    )
    price_trend = None
    if core_subject:
        history_rows = db_client.get_price_history(core_subject, user_id=user_id)
        price_trend = charts.generate_price_trend_line_chart(
            history_rows, os.path.join(chart_dir, f"{run_id}_price_trend.png")
        )
    segmentation_pie = charts.generate_target_customer_pie_chart(
        companies, os.path.join(chart_dir, f"{run_id}_segmentation.png")
    )
    feature_frequency = charts.generate_feature_frequency_chart(
        companies, os.path.join(chart_dir, f"{run_id}_feature_frequency.png")
    )
    price_vs_features = charts.generate_price_vs_features_scatter(
        companies, os.path.join(chart_dir, f"{run_id}_price_vs_features.png")
    )
    source_chart = charts.generate_source_type_chart(
        scraped_pages, os.path.join(chart_dir, f"{run_id}_sources.png")
    )

    company_sources = [c.get("source_url") for c in companies if isinstance(c, dict)]
    page_sources = [p.get("url") for p in scraped_pages if isinstance(p, dict)]

    fig_counter = 1

    fig_pb_html, _, num_pb = _figure(pricing_bar, fig_counter if pricing_bar else None, "Pricing Comparison Across Suppliers", company_sources)
    if num_pb: fig_counter += 1

    fig_hist_html, _, num_hist = _figure(price_histogram, fig_counter if price_histogram else None, "Price Distribution Across the Market", company_sources)
    if num_hist: fig_counter += 1

    fig_trend_html, _, num_trend = _figure(price_trend, fig_counter if price_trend else None, "Historical Pricing Trend Across Runs", company_sources)
    if num_trend: fig_counter += 1

    fig_seg_html, _, num_seg = _figure(segmentation_pie, fig_counter if segmentation_pie else None, "Market Segmentation by Target Customer", company_sources)
    if num_seg: fig_counter += 1

    fig_feat_html, _, num_feat = _figure(feature_frequency, fig_counter if feature_frequency else None, "Most Common Features Across Suppliers", company_sources)
    if num_feat: fig_counter += 1

    fig_pvf_html, _, num_pvf = _figure(price_vs_features, fig_counter if price_vs_features else None, "Price vs. Feature Count Correlation", company_sources)
    if num_pvf: fig_counter += 1

    fig_source_html, _, num_source = _figure(source_chart, fig_counter if source_chart else None, "Sources by Type", page_sources)
    if num_source: fig_counter += 1

    # 1. Executive Summary generation using accumulated context
    summary_input = (
        f"Research topic: {topic}\n"
        f"Core Subject: {core_subject or topic}\n"
        f"Accumulated Sections Draft Context:\n{accumulated_markdown[:3500]}\n\n"
        f"Extracted Companies: {[c.get('company_name') for c in companies[:6]]}\n"
        f"Pricing Summary: {analysis.get('pricing_summary', 'Unknown')}\n"
    )
    if not companies and not scraped_pages:
        executive_summary = (
            "This market research report evaluates the current market structure and competitive dynamics. "
            "Limited direct primary company quotes were accessible; analysis is based on available secondary evidence."
        )
    else:
        system_prompt = prompts_manager.get_effective_system_prompt("report_writer_agent", SUMMARY_SYSTEM, user_id=user_id)
        executive_summary = call_llm(system_prompt, summary_input, max_tokens=600)

    # 2. Build final 17-Section Markdown document
    doc = [
        f"# Comprehensive Market Research Report: {topic.title()}\n\n",
        "## 1. Executive Summary\n\n",
        executive_summary + "\n\n",
    ]

    # Append accumulated sections (Sections 2 through 14)
    if accumulated_markdown:
        doc.append(accumulated_markdown.strip() + "\n\n")

    # Embed visual figures and competitive table if not already present
    if "Structured Supplier Comparison Table" not in accumulated_markdown:
        doc.extend([
            "### Structured Supplier & Competitor Matrix\n\n",
            _company_table(companies),
            fig_pb_html,
            fig_hist_html,
            fig_trend_html,
            fig_seg_html,
            fig_feat_html,
            fig_pvf_html,
        ])

    # Section 15: Conclusions
    doc.extend([
        "## 15. Conclusions\n\n",
        f"The market for **{core_subject or topic}** demonstrates active industrial demand with clear pricing segmentation "
        f"between bulk technical grades and specialized high-purity formulations. Supply chain integration and "
        f"direct producer relationships remain critical for margin optimization.\n\n",
    ])

    # Section 16: Recommendations
    doc.extend([
        "## 16. Strategic Recommendations\n\n",
        _bullet_list(analysis.get("recommendations") or [
            "Establish direct long-term supply contracts with primary manufacturers to hedge against spot price volatility.",
            "Diversify sourcing channels across domestic and import corridors to mitigate geopolitical supply risks.",
            "Monitor regulatory compliance and environmental certification requirements to maintain uninterrupted market access.",
        ]),
        "\n",
    ])

    # Section 17: Sources / References
    doc.extend([
        "## 17. Sources / References\n\n",
        fig_source_html,
        _sources_list(scraped_pages, companies),
    ])

    final_report_markdown = "".join(doc)
    return final_report_markdown
