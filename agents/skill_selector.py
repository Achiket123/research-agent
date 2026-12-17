from llm import call_llm_json
from skills import list_skills, DEFAULT_SKILL

SYSTEM = (
    "You are a research strategy classifier. Given a research topic and a "
    "list of available research skills, pick the single best matching "
    "skill for that topic. Return only JSON matching this schema: "
    '{"skill": string, "reasoning": string}. '
    "The skill value must be exactly one of the provided skill names."
)


def select_skill(topic, override=None):
    """
    Picks the research skill to use for this run. An explicit override,
    for example a command line flag, always wins over classification.
    """
    if override:
        return override

    available = list_skills()
    user = (
        f"Research topic: {topic}\n\n"
        f"Available skills:\n"
        + "\n".join(f"- {name}: {desc}" for name, desc in available.items())
    )
    try:
        result = call_llm_json(SYSTEM, user, max_tokens=300)
        skill = result.get("skill")
        if skill in available:
            return skill
    except Exception as error:
        print(f"skill selection failed, falling back to default: {error}")

    return DEFAULT_SKILL

