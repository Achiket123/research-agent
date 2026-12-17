"""
Deterministic price normalization.

The extractor agent asks the LLM to pull structured pricing fields out of
scraped text: a numeric value, a currency, and the exact quantity/unit
that value is for (e.g. "1 kg", "100 g", "25 kg drum"). Turning that into
one comparable "price per kg" or "price per litre" number is a unit
conversion problem, not a reasoning problem, so it happens here in plain
Python rather than being asked of the LLM a second time.

This mirrors topic_utils.py: the LLM extracts what is on the page, plain
code decides what the numbers mean. Keeping conversion here also means it
is auditable and consistent across every run, rather than depending on
the model doing arithmetic correctly and identically every time.
"""

# Every supported mass unit, expressed as a fraction/multiple of one kg.
_MASS_TO_KG = {
    "mg": 0.000001,
    "milligram": 0.000001,
    "milligrams": 0.000001,
    "g": 0.001,
    "gram": 0.001,
    "grams": 0.001,
    "gm": 0.001,
    "gms": 0.001,
    "kg": 1.0,
    "kilogram": 1.0,
    "kilograms": 1.0,
    "lb": 0.453592,
    "lbs": 0.453592,
    "pound": 0.453592,
    "pounds": 0.453592,
    "ton": 1000.0,
    "tonne": 1000.0,
    "tonnes": 1000.0,
    "metric ton": 1000.0,
    "mt": 1000.0,
}

# Every supported volume unit, expressed as a fraction/multiple of one litre.
_VOLUME_TO_LITRE = {
    "ml": 0.001,
    "millilitre": 0.001,
    "milliliter": 0.001,
    "l": 1.0,
    "litre": 1.0,
    "liter": 1.0,
    "ltr": 1.0,
    "gallon": 3.78541,
    "gallons": 3.78541,
}

# Basis labels that mean "not a firm, comparable transaction price", even
# if a stray number appears in the source text (e.g. a minimum order
# value quoted alongside a "contact us" price). These are excluded from
# normalization entirely rather than normalized into a misleading number.
NON_FIRM_BASES = {"quote_on_request", "negotiable"}


def _unit_kind(unit):
    if not unit:
        return None
    unit = unit.strip().lower()
    if unit in _MASS_TO_KG:
        return "mass"
    if unit in _VOLUME_TO_LITRE:
        return "volume"
    return None


def normalize_price(pricing):
    """
    Converts a structured pricing dict into a per-kg or per-litre price.

    Expects pricing to look like the object the extractor prompt asks
    for: {"value": number, "currency": str, "unit_quantity": number,
    "unit": str, "basis": str or None, ...}. Extra keys are ignored.

    Returns {"amount": float, "currency": str, "per": "kg"|"litre"} on
    success. Returns None if the price cannot be safely normalized:
    a missing field, a non-mass/volume unit (e.g. "per piece" with no
    stated weight), a non-firm basis like "quote_on_request", or a
    non-positive value/quantity.

    Returning None instead of guessing is deliberate: a price that can't
    be normalized is excluded from charts and comparisons rather than
    silently distorting them (the same null-over-invention principle the
    extractor already applies to every other field).
    """
    if not pricing or not isinstance(pricing, dict):
        return None
    if pricing.get("basis") in NON_FIRM_BASES:
        return None

    value = pricing.get("value")
    currency = pricing.get("currency")
    unit = pricing.get("unit")
    unit_quantity = pricing.get("unit_quantity")
    if unit_quantity is None:
        unit_quantity = 1

    if value is None or not currency or not unit:
        return None
    try:
        value = float(value)
        unit_quantity = float(unit_quantity)
    except (TypeError, ValueError):
        return None
    if value <= 0 or unit_quantity <= 0:
        return None

    kind = _unit_kind(unit)
    if kind == "mass":
        base_kg = unit_quantity * _MASS_TO_KG[unit.strip().lower()]
        return {"amount": value / base_kg, "currency": str(currency).upper(), "per": "kg"}
    if kind == "volume":
        base_l = unit_quantity * _VOLUME_TO_LITRE[unit.strip().lower()]
        return {"amount": value / base_l, "currency": str(currency).upper(), "per": "litre"}
    return None


def format_normalized(normalized):
    """Human-readable string for a normalize_price() result, e.g. 'INR 1,500/kg'."""
    if not normalized:
        return None
    return f"{normalized['currency']} {normalized['amount']:,.0f}/{normalized['per']}"
