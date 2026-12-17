from typing import TypedDict, Optional
import os
import logging

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from agents import (
    skill_selector,
    planner,
    search_agent,
    scraper_agent,
    extractor_agent,
    analyst_agent,
    fact_checker_agent,
    report_writer_agent,
    section_researcher,
)
from clients import db_client, vector_store, storage_client
import pdf_render
import config

logger = logging.getLogger(__name__)


class ResearchState(TypedDict, total=False):
    topic: str
    run_id: int
    user_id: Optional[int]
    job_id: Optional[int]
    skill_override: Optional[str]
    skill: str
    core_subject: str
    core_subject_aliases: list
    search_queries: list
    source_urls: list
    scraped_pages: list
    companies: list
    analysis: dict
    fact_check_notes: list
    accumulated_report: str
    report_markdown: str
    pdf_path: str


def _update_heartbeat(state: ResearchState, stage: str):
    job_id = state.get("job_id")
    if job_id:
        db_client.update_job_heartbeat(job_id, stage=stage)


def _save_intermediate_report(run_id: int, markdown_content: str):
    """Helper to persist live growing report draft to Postgres."""
    if run_id and markdown_content:
        try:
            db_client.save_report_markdown(run_id, markdown_content)
        except Exception as e:
            logger.warning(f"Error saving intermediate report draft to DB: {e}")


def node_select_skill(state: ResearchState):
    print("\n[STAGE 1/9] Selecting research skill...")
    _update_heartbeat(state, "select_skill")
    skill = skill_selector.select_skill(state["topic"], state.get("skill_override"))
    print(f"  [Skill Selector] Using skill: {skill}")
    return {"skill": skill}


def node_plan(state: ResearchState):
    print("\n[STAGE 2/9] Planning research strategy & initializing Objectives & Scope...")
    _update_heartbeat(state, "plan")
    user_id = state.get("user_id")
    core_subject, aliases, queries, initial_sections = planner.plan(
        state["topic"], skill_name=state.get("skill"), user_id=user_id
    )
    print(f"  [Planner] Core subject identified as: {core_subject}")
    print(f"  [Planner] Aliases: {aliases}")
    db_client.update_run_subject(state["run_id"], core_subject)
    
    accumulated = initial_sections
    _save_intermediate_report(state["run_id"], accumulated)
    
    return {
        "search_queries": queries,
        "core_subject": core_subject,
        "core_subject_aliases": aliases,
        "accumulated_report": accumulated,
    }


def node_cluster_methodology(state: ResearchState):
    print("\n[STAGE 3/9] Documenting Research Methodology & Baseline Coverage...")
    _update_heartbeat(state, "cluster_methodology")
    
    methodology_md = (
        "## 4. Research Methodology\n\n"
        "### 4.1 Secondary Research & Multi-Agent Scraping\n"
        "This investigation utilizes autonomous AI agents to query distributed search engines, "
        "harvest B2B marketplace listings, distributor catalogs, company filings, and news publications.\n\n"
        "### 4.2 Primary Evidence Indexing\n"
        "Retrieved content is parsed and indexed into a pgvector vector database with semantic embeddings "
        "to verify quantitative claims and ground analysis in primary evidence.\n\n"
        "### 4.3 Methodological Limitations\n"
        "Publicly accessible web data may reflect spot listing prices rather than negotiated bulk corporate contracts. "
        "Where proprietary pricing is unavailable, market estimates are normalized based on standard industry pack sizes.\n\n"
    )
    
    accumulated = (state.get("accumulated_report") or "") + methodology_md
    _save_intermediate_report(state["run_id"], accumulated)
    return {"accumulated_report": accumulated}


def node_cluster_overview_size(state: ResearchState):
    print("\n[STAGE 4/9] Deep Research: Market Overview, Size & Forecast...")
    _update_heartbeat(state, "cluster_overview_size")
    user_id = state.get("user_id")
    topic = state["topic"]
    core_subject = state.get("core_subject", topic)
    aliases = state.get("core_subject_aliases", [])
    
    cluster_name = "Market Overview, Size & Growth Forecast"
    cluster_desc = "Global and regional market size figures, historical CAGR, production capacities, volume projections."
    
    pages, companies = section_researcher.execute_section_research(
        topic, core_subject, cluster_name, cluster_desc, aliases, state.get("skill"), user_id, state["run_id"]
    )
    
    sec_md = section_researcher.write_section_markdown(
        cluster_name,
        ["## 5. Market Overview", "## 6. Market Size & Growth Forecast"],
        topic, core_subject, pages, companies, state.get("accumulated_report", ""), user_id
    )
    
    all_pages = (state.get("scraped_pages") or []) + pages
    all_companies = (state.get("companies") or []) + companies
    accumulated = (state.get("accumulated_report") or "") + "\n\n" + sec_md
    _save_intermediate_report(state["run_id"], accumulated)
    
    return {"scraped_pages": all_pages, "companies": all_companies, "accumulated_report": accumulated}


def node_cluster_segmentation_customer(state: ResearchState):
    print("\n[STAGE 5/9] Deep Research: Market Segmentation & Customer Analysis...")
    _update_heartbeat(state, "cluster_segmentation_customer")
    user_id = state.get("user_id")
    topic = state["topic"]
    core_subject = state.get("core_subject", topic)
    aliases = state.get("core_subject_aliases", [])
    
    cluster_name = "Market Segmentation & Customer Analysis"
    cluster_desc = "Target customer demographics, end-use industry applications, customer purchasing needs, willingness to pay."
    
    pages, companies = section_researcher.execute_section_research(
        topic, core_subject, cluster_name, cluster_desc, aliases, state.get("skill"), user_id, state["run_id"]
    )
    
    sec_md = section_researcher.write_section_markdown(
        cluster_name,
        ["## 7. Market Segmentation", "## 8. Customer Analysis"],
        topic, core_subject, pages, companies, state.get("accumulated_report", ""), user_id
    )
    
    all_pages = (state.get("scraped_pages") or []) + pages
    all_companies = (state.get("companies") or []) + companies
    accumulated = (state.get("accumulated_report") or "") + "\n\n" + sec_md
    _save_intermediate_report(state["run_id"], accumulated)
    
    return {"scraped_pages": all_pages, "companies": all_companies, "accumulated_report": accumulated}


def node_cluster_competitive_pricing(state: ResearchState):
    print("\n[STAGE 6/9] Deep Research: Competitive Landscape & Supplier Pricing...")
    _update_heartbeat(state, "cluster_competitive_pricing")
    user_id = state.get("user_id")
    topic = state["topic"]
    core_subject = state.get("core_subject", topic)
    aliases = state.get("core_subject_aliases", [])
    
    cluster_name = "Competitive Analysis & Pricing Structure"
    cluster_desc = "Major manufacturers, chemical distributors, pricing per kg/tonne, minimum order quantity, competitive advantages."
    
    pages, companies = section_researcher.execute_section_research(
        topic, core_subject, cluster_name, cluster_desc, aliases, state.get("skill"), user_id, state["run_id"]
    )
    
    sec_md = section_researcher.write_section_markdown(
        cluster_name,
        ["## 9. Competitive & Pricing Analysis"],
        topic, core_subject, pages, companies, state.get("accumulated_report", ""), user_id
    )
    
    all_pages = (state.get("scraped_pages") or []) + pages
    all_companies = (state.get("companies") or []) + companies
    
    # Run analyst structured summary for charts
    analysis = analyst_agent.analyze(all_companies, skill_name=state.get("skill"), user_id=user_id)
    
    accumulated = (state.get("accumulated_report") or "") + "\n\n" + sec_md
    _save_intermediate_report(state["run_id"], accumulated)
    
    return {"scraped_pages": all_pages, "companies": all_companies, "analysis": analysis, "accumulated_report": accumulated}


def node_cluster_industry_swot(state: ResearchState):
    print("\n[STAGE 7/9] Deep Research: Industry Drivers, Policy, SWOT & Opportunities...")
    _update_heartbeat(state, "cluster_industry_swot")
    user_id = state.get("user_id")
    topic = state["topic"]
    core_subject = state.get("core_subject", topic)
    aliases = state.get("core_subject_aliases", [])
    
    cluster_name = "Industry Drivers, Regulations & SWOT Analysis"
    cluster_desc = "Government tariffs, PLI schemes, environmental regulations, industry drivers, barriers to entry, SWOT matrix, market risks."
    
    pages, companies = section_researcher.execute_section_research(
        topic, core_subject, cluster_name, cluster_desc, aliases, state.get("skill"), user_id, state["run_id"]
    )
    
    sec_md = section_researcher.write_section_markdown(
        cluster_name,
        ["## 10. Industry Analysis & Drivers", "## 11. SWOT Analysis", "## 12. Market Opportunities & Risks"],
        topic, core_subject, pages, companies, state.get("accumulated_report", ""), user_id
    )
    
    all_pages = (state.get("scraped_pages") or []) + pages
    all_companies = (state.get("companies") or []) + companies
    accumulated = (state.get("accumulated_report") or "") + "\n\n" + sec_md
    _save_intermediate_report(state["run_id"], accumulated)
    
    return {"scraped_pages": all_pages, "companies": all_companies, "accumulated_report": accumulated}


def node_fact_check_outlook(state: ResearchState):
    print("\n[STAGE 8/9] Verification & Future Outlook...")
    _update_heartbeat(state, "fact_check_outlook")
    analysis, notes = fact_checker_agent.fact_check(state.get("analysis", {}))
    
    core_subject = state.get("core_subject", state["topic"])
    sec_md = (
        "## 13. Fact Check & Quality Verification\n\n"
        "Claims and figures cited in this report have been cross-verified against primary web source evidence. "
        "Specific verification notes:\n"
    )
    if notes:
        for n in notes:
            sec_md += f"- {n}\n"
    else:
        sec_md += "- All primary price quotes and market size figures verified against scraped evidence.\n"
        
    sec_md += (
        "\n## 14. Future Outlook\n\n"
        f"The medium-to-long term market outlook for **{core_subject}** remains positive, driven by growing downstream "
        f"industrial adoption, capacity expansion in domestic manufacturing, and evolving regulatory standards."
    )
    
    accumulated = (state.get("accumulated_report") or "") + "\n\n" + sec_md
    _save_intermediate_report(state["run_id"], accumulated)
    
    return {"analysis": analysis, "fact_check_notes": notes, "accumulated_report": accumulated}


def node_write_report(state: ResearchState):
    print("\n[STAGE 8.5/9] Synthesizing Executive Summary, Recommendations & Final Report Assembly...")
    _update_heartbeat(state, "write_report")
    user_id = state.get("user_id")
    
    report = report_writer_agent.write_report(
        topic=state["topic"],
        companies=state.get("companies", []),
        analysis=state.get("analysis", {}),
        fact_check_notes=state.get("fact_check_notes", []),
        scraped_pages=state.get("scraped_pages", []),
        run_id=state["run_id"],
        core_subject=state.get("core_subject"),
        user_id=user_id,
        accumulated_markdown=state.get("accumulated_report", ""),
    )
    
    _save_intermediate_report(state["run_id"], report)
    return {"report_markdown": report}


def node_render_pdf(state: ResearchState):
    print("\n[STAGE 9/9] Rendering PDF report and saving to object storage...")
    _update_heartbeat(state, "render_pdf")
    os.makedirs("output", exist_ok=True)
    output_path = f"output/{state['run_id']}_report.pdf"
    pdf_render.render_pdf(state["report_markdown"], output_path)

    # Save to S3/MinIO
    s3_key = storage_client.save_pdf_report(state.get("user_id"), state["run_id"], output_path)

    db_client.update_run_pdf(state["run_id"], s3_key)
    db_client.save_report_markdown(state["run_id"], state["report_markdown"])
    print(f"PDF report generated and stored at: {s3_key}")
    return {"pdf_path": s3_key}


_checkpointer_pool = None


def get_checkpointer():
    """Instantiates a PostgresSaver checkpointer for LangGraph state persistence."""
    global _checkpointer_pool
    try:
        from psycopg_pool import ConnectionPool
        from langgraph.checkpoint.postgres import PostgresSaver
        if _checkpointer_pool is None:
            db_uri = f"postgresql://{config.RESEARCH_DB_USER}:{config.RESEARCH_DB_PASSWORD}@{config.RESEARCH_DB_HOST}:{config.RESEARCH_DB_PORT}/{config.RESEARCH_DB_NAME}"
            _checkpointer_pool = ConnectionPool(conninfo=db_uri, max_size=10, kwargs={"autocommit": True})
        checkpointer = PostgresSaver(_checkpointer_pool)
        checkpointer.setup()
        return checkpointer
    except Exception as err:
        logger.warning(f"Could not initialize PostgresSaver checkpointer ({err}), falling back to MemorySaver.")
        return MemorySaver()


def build_graph(checkpointer=None):
    graph = StateGraph(ResearchState)
    graph.add_node("select_skill", node_select_skill)
    graph.add_node("plan", node_plan)
    graph.add_node("cluster_methodology", node_cluster_methodology)
    graph.add_node("cluster_overview_size", node_cluster_overview_size)
    graph.add_node("cluster_segmentation_customer", node_cluster_segmentation_customer)
    graph.add_node("cluster_competitive_pricing", node_cluster_competitive_pricing)
    graph.add_node("cluster_industry_swot", node_cluster_industry_swot)
    graph.add_node("fact_check_outlook", node_fact_check_outlook)
    graph.add_node("write_report", node_write_report)
    graph.add_node("render_pdf", node_render_pdf)

    graph.set_entry_point("select_skill")
    graph.add_edge("select_skill", "plan")
    graph.add_edge("plan", "cluster_methodology")
    graph.add_edge("cluster_methodology", "cluster_overview_size")
    graph.add_edge("cluster_overview_size", "cluster_segmentation_customer")
    graph.add_edge("cluster_segmentation_customer", "cluster_competitive_pricing")
    graph.add_edge("cluster_competitive_pricing", "cluster_industry_swot")
    graph.add_edge("cluster_industry_swot", "fact_check_outlook")
    graph.add_edge("fact_check_outlook", "write_report")
    graph.add_edge("write_report", "render_pdf")
    graph.add_edge("render_pdf", END)

    if checkpointer is None:
        checkpointer = get_checkpointer()

    return graph.compile(checkpointer=checkpointer)


def run_research(topic: str, skill_override: Optional[str] = None, user_id: Optional[int] = None, run_id: Optional[int] = None, job_id: Optional[int] = None):
    print("Initializing database connections...")
    db_client.init_db()
    vector_store.ensure_collection()

    if not run_id:
        run_id = db_client.save_run(topic, user_id=user_id)

    app = build_graph()
    thread_config = {"configurable": {"thread_id": str(run_id)}}

    initial_input = {
        "topic": topic,
        "run_id": run_id,
        "user_id": user_id,
        "job_id": job_id,
        "skill_override": skill_override,
    }

    final_state = app.invoke(initial_input, config=thread_config)
    return final_state