import re
import unicodedata

_SUBSCRIPT_DIGITS = {
    "₀": "0",
    "₁": "1",
    "₂": "2",
    "₃": "3",
    "₄": "4",
    "₅": "5",
    "₆": "6",
    "₇": "7",
    "₈": "8",
    "₉": "9",
}


def normalize(text):
    """
    Normalizes chemical names, formulas, and CAS numbers for matching.

    Handles:
    - lowercase
    - Unicode normalization
    - subscript digits like H₂SO₄
    - punctuation such as parentheses, commas, slashes, hyphens
    - extra whitespace
    """
    if not text:
        return ""

    text = str(text)
    text = unicodedata.normalize("NFKD", text)
    text = text.lower()

    for sub_digit, normal_digit in _SUBSCRIPT_DIGITS.items():
        text = text.replace(sub_digit, normal_digit)

    # Keep only alphanumeric characters and spaces.
    # This removes parentheses, slashes, hyphens, commas, etc.
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    return text


def _alias_candidates(core_subject, aliases=None):
    """
    Builds a flat list of normalized alias strings.

    Also splits things like:
      "Sulfuric Acid (H2SO4)"
    into:
      "Sulfuric Acid"
      "H2SO4"
    """
    raw_parts = []

    if core_subject:
        raw_parts.append(core_subject)

    if aliases:
        raw_parts.extend(aliases)

    normalized_aliases = []

    for part in raw_parts:
        if not part:
            continue

        part = str(part)

        # Split parentheticals, commas, semicolons, pipes, and "or".
        pieces = re.split(r"[;,|()]|\bor\b", part, flags=re.IGNORECASE)

        for piece in pieces:
            normalized = normalize(piece)
            if normalized:
                normalized_aliases.append(normalized)

    # Deduplicate while preserving order.
    return list(dict.fromkeys(normalized_aliases))


def is_relevant(company, core_subject, aliases=None):
    """
    Checks whether an extracted company record is relevant to the research
    subject using alias-aware matching.

    This is intentionally more forgiving than the previous exact-substring
    check because chemical names appear in many forms:

      H2SO4
      H₂SO₄
      Sulfuric acid
      Sulphuric acid
      7664-93-9
      Sulfuric acid 98%
    """
    subjects = _alias_candidates(core_subject, aliases)

    if not subjects:
        return True

    fields = [
        company.get("company_name"),
        company.get("product_name"),
        company.get("target_customer"),
        company.get("pricing_note"),
        company.get("pricing_model"),
        " ".join(company.get("key_features") or []),
        " ".join(company.get("strengths") or []),
        " ".join(company.get("weaknesses") or []),
        " ".join(company.get("integrations") or []),
    ]

    pricing = company.get("pricing") or {}
    if isinstance(pricing, dict):
        fields.append(pricing.get("grade"))

    haystack = normalize(" ".join(str(field) for field in fields if field))

    if not haystack:
        return False

    haystack_tokens = set(haystack.split())

    for subject in subjects:
        if not subject:
            continue

        # Direct normalized substring match.
        if subject in haystack:
            return True

        # Token containment for multiword aliases.
        # Example: "sulfuric acid" should match "sulfuric acid 98 technical grade".
        subject_tokens = subject.split()
        if len(subject_tokens) > 1 and all(token in haystack_tokens for token in subject_tokens):
            return True

    return False