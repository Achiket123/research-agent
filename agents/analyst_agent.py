import json
from llm import call_llm_json
from skills import get_skill
from agents import prompts_manager

SYSTEM = (
    "You are a senior market research analyst. Using only the structured "
    "company data provided, produce JSON matching this schema: "
    '{"pricing_summary": string, "feature_themes": [string], '
    '"market_gaps": [string], "recommendations": [string]}. '
    "Base every statement strictly on the provided data. If the data is too "
    "thin to support a claim, do not include it. Each item in market_gaps "
    "and recommendations should be one clear sentence.\n"
    "Some company records include a normalized_price field with amount, "
    "currency, and per (kg or litre), already converted to a common unit "
    "from whatever pack size or quantity the source actually quoted. "
    "Prefer this over any raw pricing text when comparing suppliers "
    "numerically, since it accounts for differing pack sizes. If "
    "normalized prices for the same product differ by more than roughly "
    "3x across sources, do not silently average them into one figure: "
    "say so explicitly in the pricing_summary, and name the likely reason "
    "if the data suggests one (e.g. one source is a small retail/lab pack "
    "and another is a bulk quote, or the sources differ in stated grade) "
    "rather than presenting one blended number as the market price."
)


def analyze(companies, skill_name=None, user_id=None):
    if not companies:
        return {
            "pricing_summary": (
                "No structured company or pricing records were extracted from "
                "the scraped sources for this run. This should be treated as a "
                "search, scraping, or extraction coverage problem, not as evidence "
                "that the market is niche."
            ),
            "feature_themes": [],
            "market_gaps": [],
            "recommendations": [],
        }

    skill = get_skill(skill_name)

    user = (
        f"Research focus for this run: {skill['analysis_focus']}\n"
        "Structured company data:\n" + json.dumps(companies, indent=2)
    )

    system_prompt = prompts_manager.get_effective_system_prompt("analyst_agent", SYSTEM, user_id=user_id)
    return call_llm_json(system_prompt, user, max_tokens=1500)