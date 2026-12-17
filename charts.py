import os
import re
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

_PRICE_PATTERN = re.compile(
    r"(?:\u20b9|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)\s*/?\s*(kg|kilogram|litre|liter|ltr)?",
    re.IGNORECASE,
)


def _parse_price(text):
    """
    Legacy best-effort fallback: regex-extracts an INR value from raw
    pricing_model text for company records saved before structured,
    normalized pricing existed. Only recognizes INR and kg/litre units,
    so it is intentionally narrow - new extractions should always have a
    normalized_price field and never need this path. See _get_price.
    """
    if not text:
        return None
    match = _PRICE_PATTERN.search(text)
    if not match:
        return None
    value = float(match.group(1).replace(",", ""))
    unit = (match.group(2) or "unit").lower()
    return value, unit


def _get_price(company):
    """
    Returns (amount, currency, per) for a company if a usable price is
    available, or None. Prefers the normalized_price field computed
    deterministically at extraction time (already converted to a common
    per-kg or per-litre basis regardless of what pack size or quantity
    the source actually quoted). Falls back to regex-parsing the legacy
    pricing_model text for older records saved before normalization was
    added, so a mix of old and new runs still charts instead of going
    blank - consistent with this pipeline's general approach of degrading
    gracefully rather than failing outright.
    """
    normalized = company.get("normalized_price")
    if isinstance(normalized, dict) and normalized.get("amount"):
        return normalized["amount"], normalized.get("currency") or "", normalized.get("per") or "unit"
    parsed = _parse_price(company.get("pricing_model"))
    if parsed:
        value, unit = parsed
        return value, "INR", unit
    return None


def _save(fig, output_path):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def generate_pricing_bar_chart(companies, output_path):
    """
    Horizontal bar chart comparing every company with a parseable price.
    Best for: seeing exactly where each named supplier sits versus the
    others. Returns None if fewer than two companies have a usable price.
    """
    rows = []
    for company in companies:
        priced = _get_price(company)
        if priced:
            amount, currency, per = priced
            name = company.get("company_name") or "Unknown"
            rows.append((f"{name} ({per})", amount, currency))

    if len(rows) < 2:
        return None

    # Mixing currencies on one axis (e.g. an INR price bar next to a USD
    # one) would misrepresent the comparison, so only the most common
    # currency among available prices is charted.
    dominant_currency = Counter(r[2] for r in rows).most_common(1)[0][0]
    rows = [r for r in rows if r[2] == dominant_currency]
    if len(rows) < 2:
        return None

    rows.sort(key=lambda r: r[1])
    labels = [r[0] for r in rows]
    values = [r[1] for r in rows]

    height = max(3, 0.4 * len(rows))
    fig, ax = plt.subplots(figsize=(8, height))
    ax.barh(labels, values, color="#2c3e50")
    ax.set_xlabel(f"Price ({dominant_currency})" if dominant_currency else "Price")
    ax.set_title("Pricing Comparison Across Suppliers")
    return _save(fig, output_path)


def generate_price_histogram(companies, output_path, bins=8):
    """
    Histogram of parsed prices, grouped into buckets. Best for: seeing
    whether pricing across the market is tightly clustered or spread out,
    which a bar chart of named companies does not show at a glance.
    Returns None if fewer than four companies have a usable price, since
    a histogram with very few points is not meaningful.
    """
    priced = [_get_price(c) for c in companies]
    priced = [p for p in priced if p]
    if len(priced) < 4:
        return None

    dominant_currency = Counter(p[1] for p in priced).most_common(1)[0][0]
    values = [p[0] for p in priced if p[1] == dominant_currency]
    if len(values) < 4:
        return None

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.hist(values, bins=min(bins, len(values)), color="#2c3e50", edgecolor="white")
    ax.set_xlabel(f"Price ({dominant_currency})" if dominant_currency else "Price")
    ax.set_ylabel("Number of suppliers")
    ax.set_title("Price Distribution Across the Market")
    return _save(fig, output_path)


def generate_target_customer_pie_chart(companies, output_path, top_n=6):
    """
    Pie chart of how companies are distributed across target customer
    segments. Best for: seeing at a glance which segments dominate the
    market versus which are niche. Groups anything beyond the top_n most
    common segments into an Other slice so the chart stays readable.
    Returns None if fewer than two distinct segments are present.
    """
    values = [
        (c.get("target_customer") or "").strip()
        for c in companies
        if c.get("target_customer")
    ]
    values = [v for v in values if v and v.lower() != "not specified"]
    if len(values) < 2:
        return None

    counts = Counter(values)
    if len(counts) < 2:
        return None

    most_common = counts.most_common(top_n)
    other_count = sum(counts.values()) - sum(c for _, c in most_common)
    labels = [label for label, _ in most_common]
    sizes = [count for _, count in most_common]
    if other_count > 0:
        labels.append("Other")
        sizes.append(other_count)

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.pie(sizes, labels=labels, autopct="%1.0f%%", startangle=90)
    ax.set_title("Market Segmentation by Target Customer")
    return _save(fig, output_path)


def generate_feature_frequency_chart(companies, output_path, top_n=8):
    """
    Bar chart of the most commonly mentioned key features across all
    companies. Best for: seeing which capabilities are table stakes
    (mentioned by almost everyone) versus which are rare differentiators.
    Returns None if there are fewer than two distinct features mentioned.
    """
    all_features = []
    for c in companies:
        all_features.extend(c.get("key_features") or [])

    if len(set(all_features)) < 2:
        return None

    counts = Counter(f.strip() for f in all_features if f and f.strip())
    most_common = counts.most_common(top_n)
    if not most_common:
        return None

    labels = [label for label, _ in most_common]
    values = [count for _, count in most_common]

    fig, ax = plt.subplots(figsize=(7, max(3, 0.4 * len(labels))))
    ax.barh(labels[::-1], values[::-1], color="#7f8c8d")
    ax.set_xlabel("Number of suppliers mentioning this")
    ax.set_title("Most Common Features Across Suppliers")
    return _save(fig, output_path)


def generate_price_vs_features_scatter(companies, output_path):
    """
    Scatter plot of price against how many key features each company
    lists. Best for: a quick visual check on whether higher-priced
    suppliers tend to advertise more features, or whether price and
    feature count are unrelated in this market. Returns None if fewer
    than three companies have both a parseable price and listed features.
    """
    candidates = []
    for c in companies:
        priced = _get_price(c)
        feature_count = len(c.get("key_features") or [])
        if priced and feature_count > 0:
            amount, currency, _per = priced
            candidates.append((feature_count, amount, currency))

    if len(candidates) < 3:
        return None

    dominant_currency = Counter(c[2] for c in candidates).most_common(1)[0][0]
    points = [(c[0], c[1]) for c in candidates if c[2] == dominant_currency]
    if len(points) < 3:
        return None

    x = [p[0] for p in points]
    y = [p[1] for p in points]

    fig, ax = plt.subplots(figsize=(6.5, 5))
    ax.scatter(x, y, color="#2c3e50", s=60, alpha=0.75)
    ax.set_xlabel("Number of key features listed")
    ax.set_ylabel(f"Price ({dominant_currency})" if dominant_currency else "Price")
    ax.set_title("Price vs. Feature Count")
    return _save(fig, output_path)


def generate_price_trend_line_chart(price_history_rows, output_path):
    """
    Line chart of average parsed price per research run over time, built
    from historical runs on the same core subject stored in research-db.
    Best for: tracking whether a market's pricing is moving up or down
    across repeated research runs, which no single-run chart can show.
    price_history_rows is a list of (run_id, created_at, pricing_model,
    normalized_price) tuples, typically from db_client.get_price_history.
    normalized_price is preferred when present; pricing_model is a
    regex-parsed (INR-only) fallback for rows saved before normalization
    existed. Returns None if fewer than two distinct runs, within the
    same dominant currency, have at least one usable price.
    """
    by_run = {}
    for run_id, created_at, pricing_text, normalized in price_history_rows:
        amount, currency = None, None
        if isinstance(normalized, dict) and normalized.get("amount"):
            amount, currency = normalized["amount"], normalized.get("currency")
        else:
            parsed = _parse_price(pricing_text)
            if parsed:
                amount, currency = parsed[0], "INR"
        if amount is None:
            continue
        entry = by_run.setdefault(run_id, {"date": created_at, "values": [], "currency": currency})
        if entry["currency"] == currency:
            entry["values"].append(amount)

    if len(by_run) < 2:
        return None

    dominant_currency = Counter(info["currency"] for info in by_run.values()).most_common(1)[0][0]
    filtered = {rid: info for rid, info in by_run.items() if info["currency"] == dominant_currency and info["values"]}
    if len(filtered) < 2:
        return None

    points = sorted(
        ((info["date"], sum(info["values"]) / len(info["values"])) for info in filtered.values()),
        key=lambda p: p[0],
    )
    dates = [p[0] for p in points]
    averages = [p[1] for p in points]

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(dates, averages, marker="o", color="#2c3e50")
    ax.set_ylabel(f"Average price across suppliers ({dominant_currency})" if dominant_currency else "Average price across suppliers")
    ax.set_title("Pricing Trend Across Research Runs")
    fig.autofmt_xdate()
    return _save(fig, output_path)


def generate_source_type_chart(scraped_pages, output_path):
    """
    Bar chart of how many sources came from webpages versus documents
    extracted through Tika. Useful as a quick sanity check on where the
    report's evidence actually came from.
    """
    webpage_count = sum(1 for p in scraped_pages if p.get("source_type") != "document")
    document_count = sum(1 for p in scraped_pages if p.get("source_type") == "document")

    if webpage_count + document_count == 0:
        return None

    fig, ax = plt.subplots(figsize=(4, 4))
    ax.bar(["Webpages", "Documents"], [webpage_count, document_count], color=["#2c3e50", "#7f8c8d"])
    ax.set_title("Sources by Type")
    ax.set_ylabel("Count")
    return _save(fig, output_path)