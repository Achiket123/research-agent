SKILLS = {
    "competitor_pricing_analysis": {
        "description": (
            "Best for SaaS, software, and subscription products. Focuses on "
            "pricing tiers, plans, and packaging across competitors."
        ),
        "query_hints": ["pricing", "plans", "cost", "packages"],
        "analysis_focus": (
            "Focus heavily on pricing model comparison, plan tiers, and "
            "packaging strategy. The pricing summary should be the most "
            "detailed part of the analysis."
        ),
    },
    "feature_gap_analysis": {
        "description": (
            "Best for comparing feature sets across competing products to "
            "find differentiation opportunities."
        ),
        "query_hints": ["features", "capabilities", "vs", "comparison"],
        "analysis_focus": (
            "Focus heavily on feature-by-feature comparison and identifying "
            "capability gaps that represent differentiation opportunities."
        ),
    },
    "customer_sentiment_analysis": {
        "description": (
            "Best for consumer products, physical goods, or apps with a "
            "large review base. Focuses on what customers like and "
            "complain about."
        ),
        "query_hints": ["reviews", "complaints", "customer feedback", "ratings"],
        "analysis_focus": (
            "Focus heavily on recurring themes in customer sentiment: what "
            "users consistently like, dislike, and request."
        ),
    },
    "market_sizing_and_trends": {
        "description": (
            "Best for evaluating a new market to enter, understanding "
            "market size, growth trends, and emerging players."
        ),
        "query_hints": ["market size", "trends", "growth", "forecast"],
        "analysis_focus": (
            "Focus heavily on market growth trends, size estimates, and "
            "underserved segments rather than individual competitor detail."
        ),
    },
    "chemical_commodity_pricing": {
        "description": (
            "Best for chemicals, raw materials, and industrial commodities "
            "bought by weight or volume. Focuses on price per unit weight "
            "or volume across grades, pack sizes, and supplier tiers."
        ),
        "query_hints": [
            "IndiaMART suppliers", "Alibaba manufacturers", "ChemNet", 
            "price per MT", "bulk price", "technical grade", "wholesale price", "MOQ"
        ],
        "analysis_focus": (
            "Focus on reconciling pricing across sources rather than "
            "reporting a single figure. Normalize every price to a common "
            "unit (per kg or per litre) before comparing suppliers. "
            "Explicitly note when sources differ by grade (e.g. reagent "
            "vs technical), pack size (small lab quantity vs bulk drum or "
            "ton), or quote type. If normalized prices vary wildly, "
            "call that out as a pricing discrepancy worth investigating."
        ),
    },
}

DEFAULT_SKILL = "feature_gap_analysis"


def get_skill(skill_name):
    return SKILLS.get(skill_name, SKILLS[DEFAULT_SKILL])


def list_skills():
    return {name: info["description"] for name, info in SKILLS.items()}