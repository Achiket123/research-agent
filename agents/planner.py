from llm import call_llm_json
from skills import get_skill
from agents import prompts_manager

SYSTEM = (
    "You are an expert B2B market research planner specializing in chemical supply chains, "
    "industrial commodities, and manufacturing. Given a research topic, do three things.\n\n"

    "First, identify the core subject. The core_subject must be the most common "
    "human-readable chemical or product name, for example 'Sulfuric acid'. "
    "Do not use a CAS number as core_subject if a common name exists. "
    "Do not use only a formula like H2SO4 as core_subject if the common name is known.\n\n"

    "Second, create aliases for the subject. aliases must include:\n"
    "- common name\n"
    "- alternative spellings, such as sulfuric/sulphuric\n"
    "- chemical formula, including normal digits where possible\n"
    "- CAS number if known\n"
    "- common grade-based names if relevant, such as technical grade or reagent grade\n\n"

    "Third, break the topic into 8 to 12 highly specific web search queries. "
    "CRITICAL: You must target sources that actually contain supplier names, pricing, "
    "business numbers, regulatory context, or trade signals. "
    "Strictly AVOID HS code lookup tools, tariff databases, and customs portals "
    "like Zauba, Volza, or Seair because they are usually gated directories and do not "
    "contain readable market data.\n\n"

    "Instead, generate queries that target:\n"
    "1. B2B chemical marketplaces, for example '[chemical] suppliers IndiaMART', "
    "'[chemical] Alibaba manufacturers', '[chemical] ChemNet'\n"
    "2. Chemical distributor catalogs, for example '[chemical] Brenntag', "
    "'[chemical] Univar Solutions catalog'\n"
    "3. Industry producer lists and company filings, for example 'top [chemical] manufacturers globally', "
    "'[chemical] production capacity by company', '[chemical] annual report'\n"
    "4. Technical data sheets and pricing pages, for example '[chemical] technical grade price per MT', "
    "'[chemical] MSDS supplier'\n"
    "5. Business news and market intelligence, for example 'Reuters [chemical] market', "
    "'Bloomberg [chemical] supply shortage', '[chemical] industry news'\n"
    "6. Government policy, customs, and trade resources, for example '[chemical] import export policy', "
    "'[chemical] tariff duty India', '[chemical] trade ministry'\n"
    "7. Public market and financial context for named competitors, for example '[company] stock price', "
    "'[company] earnings', '[company] investor relations'\n\n"

    "Use both the common name and formula/CAS variants across the queries.\n\n"

    "Return only JSON matching this schema:\n"
    '{"core_subject": string, "aliases": [string], "search_queries": [string]}'
)


def plan(topic, skill_name=None, user_id=None):
    skill = get_skill(skill_name)
    hints = ", ".join(skill["query_hints"])

    user = (
        f"Research topic: {topic}\n"
        f"Research focus for this run: {skill['description']}\n"
        f"Bias the queries toward these angles where relevant: {hints}"
    )

    system_prompt = prompts_manager.get_effective_system_prompt("planner", SYSTEM, user_id=user_id)
    result = call_llm_json(system_prompt, user, max_tokens=900)

    core_subject = (result.get("core_subject") or topic).strip()
    aliases = result.get("aliases") or []
    search_queries = result.get("search_queries", [])

    # Safety: make sure the topic and core_subject are always included as aliases.
    if core_subject and core_subject not in aliases:
        aliases.append(core_subject)

    if topic and topic not in aliases:
        aliases.append(topic)

    # Generate initial report Markdown (Section 2 & Section 3)
    initial_sections_md = (
        f"## 2. Research Objective & Scope\n\n"
        f"### 2.1 Problem Statement\n"
        f"This market research report evaluates the supply chain, competitive dynamics, pricing structure, "
        f"and market outlook for **{core_subject}** ({topic}). The analysis addresses critical business "
        f"questions regarding market sizing, major suppliers, technical specifications, and strategic opportunities.\n\n"
        f"### 2.2 Key Research Questions\n"
        f"- What is the current market size, historical growth, and projected forecast for {core_subject}?\n"
        f"- Who are the primary manufacturers, producers, and distributors operating in this sector?\n"
        f"- What are the baseline pricing models, per-unit costs, and minimum order quantities (MOQ)?\n"
        f"- What regulatory policies, tariffs, and industry drivers shape participation in global value chains?\n\n"
        f"### 2.3 Research Scope\n"
        f"- **Subject Commodity:** {core_subject}\n"
        f"- **Aliases / Technical Identifiers:** {', '.join(aliases[:6])}\n"
        f"- **Focus Area:** {skill['description']}\n\n"
        f"## 3. Market Definition\n\n"
        f"### 3.1 Product & Commodity Definition\n"
        f"**{core_subject}** is defined within the scope of this study to include technical grade, reagent grade, "
        f"and industrial bulk formulations. The report covers commercial product specifications, chemical grades, "
        f"and downstream industrial applications.\n\n"
        f"### 3.2 Geographic Scope\n"
        f"Primary emphasis is placed on regional manufacturing hubs, major import/export corridors, domestic production "
        f"capacity, and international trade value chains.\n\n"
        f"### 3.3 Customer Segment Definition\n"
        f"Target customer segments encompass B2B industrial buyers, commercial formulation units, compounding facilities, "
        f"and institutional procurement managers.\n\n"
    )

    return core_subject, aliases, search_queries, initial_sections_md
