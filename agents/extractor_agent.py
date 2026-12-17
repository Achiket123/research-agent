from clients import vector_store
from llm import call_llm_json
from topic_utils import is_relevant
from pricing_utils import normalize_price


def _build_system(core_subject, aliases=None):
    terms = []

    if core_subject:
        terms.append(core_subject)

    if aliases:
        terms.extend(aliases)

    # Deduplicate while preserving order.
    terms = list(dict.fromkeys([str(term) for term in terms if term]))

    if terms:
        focus = f" specifically relevant to any of: {', '.join(terms)}"
    else:
        focus = ""

    return (
        "You are a senior market research analyst. Extract companies, "
        f"manufacturers, dealers, or suppliers mentioned in the provided "
        f"source excerpts that are{focus}, along with their product "
        "details, location, pricing info, and key features.\n"
        f"Only include an entry if its product or offering is clearly{focus}. "
        "Do not include a company's other products just because they are "
        "mentioned on the same page as the actual subject.\n"
        "IMPORTANT: If a source is a B2B marketplace listing (like IndiaMART, Alibaba, ChemNet) "
        "or a supplier directory, extract the supplier name, product grades, and any "
        "listed pricing. If a page is a massive, unstructured list of hundreds of unrelated "
        "companies, extract only the top 3-5 most relevant ones rather than extracting nothing.\n"
        "Return only JSON matching this schema:\n"
        '{"companies": ['
        '  {"company_name": string, "product_name": string or null, '
        '   "target_customer": string or null, '
        '   "pricing": {'
        '     "value": number or null, '
        '     "currency": string or null, '
        '     "unit_quantity": number or null, '
        '     "unit": string or null, '
        '     "basis": string or null, '
        '     "grade": string or null, '
        '     "min_order_qty": string or null'
        '   }, '
        '   "pricing_note": string or null, '
        '   "key_features": [string], "strengths": [string]}'
        ']}\n'
        "Pricing rules, since the same price written two different ways "
        "(price per kg vs. price for a 25kg drum vs. price for a 5g lab "
        "pack) can look identical as plain text but mean very different "
        "things per unit weight:\n"
        "- value/currency: the numeric price and its currency, as an ISO "
        "code (INR, USD, CNY, EUR, GBP). Infer the code from a symbol or "
        "context only when unambiguous (₹ or Rs. -> INR, $ in a "
        "clearly US/global-catalog context -> USD); otherwise leave both "
        "null.\n"
        "- unit_quantity/unit: exactly what quantity the value is the "
        "price FOR. \"₹15,000 per kg\" is value=15000, "
        "unit_quantity=1, unit=\"kg\". \"$450 for 5g\" is value=450, "
        "unit_quantity=5, unit=\"g\". \"₹2,00,000 for a 25kg drum\" "
        "is value=200000, unit_quantity=25, unit=\"kg\". unit must be a "
        "mass or volume unit (mg, g, kg, ton, ml, litre, gallon, lb) - "
        "never a count like \"per piece\" or \"per bottle\" unless the "
        "exact weight or volume of that piece/bottle is also stated. "
        "Never assume kg when the source does not state a unit at all.\n"
        "- basis: the closest one of \"listed_asking\" (a posted asking "
        "price from a single seller, e.g. a marketplace listing), "
        "\"negotiated_quote\" (an actual quoted or contracted price), "
        "\"quote_on_request\" (page says contact us / negotiable, no "
        "number given), \"retail_catalog\" (small-pack lab/reagent "
        "catalog pricing). Use null if none clearly fits.\n"
        "- grade: purity or grade context if stated (e.g. \"98%\", "
        "\"technical grade\", \"reagent grade\").\n"
        "- min_order_qty: minimum order info if stated, as free text.\n"
        "- pricing_note: any other pricing context that does not fit the "
        "structured fields above (e.g. \"bulk discounts above 100kg\"), "
        "or null.\n"
        "Leave any pricing field null rather than guessing - an absent "
        "field is far less misleading than a wrong one. Never invent "
        "information not supported by the text, for pricing or anything "
        "else. If no specific company name is listed for an excerpt, use "
        "the domain/entity as company_name."
    )


from agents import prompts_manager


def extract(pages, core_subject=None, aliases=None, user_id=None):
    """
    Extracts structured data from scraped pages, batched in chunks of 3
    to reduce LLM calls, and stores raw content in the vector store for
    later evidence verification.

    core_subject and aliases are used two ways:
    1. They are folded into the extraction prompt.
    2. They are checked afterward with alias-aware matching.
    """
    all_companies = []
    dropped_count = 0
    total_pages = len(pages)

    source_types = {
        page["url"]: page.get("source_type", "webpage")
        for page in pages
    }

    base_system = _build_system(core_subject, aliases)
    system = prompts_manager.get_effective_system_prompt("extractor_agent", base_system, user_id=user_id)

    for idx, page in enumerate(pages, 1):
        print(f"  [Extractor] Indexing vector evidence ({idx}/{total_pages}): {page['url']}")
        vector_store.add_evidence(page["url"], page["content"])

    chunk_size = 3
    batches = [pages[i:i + chunk_size] for i in range(0, total_pages, chunk_size)]
    total_batches = len(batches)

    for b_idx, batch in enumerate(batches, 1):
        print(f"  [Extractor] Processing batch ({b_idx}/{total_batches}) covering {len(batch)} pages...")

        combined_text = ""
        for p in batch:
            combined_text += f"\nSOURCE URL: {p['url']}\n{p['content'][:4000]}\n"

        try:
            data = call_llm_json(system, combined_text, max_tokens=2000)
            extracted_list = data.get("companies", [])

            if isinstance(extracted_list, list):
                for comp in extracted_list:
                    if not isinstance(comp, dict) or not comp.get("company_name"):
                        continue

                    if comp["company_name"].lower() in ("null", "unknown", "none"):
                        continue

                    if not comp.get("source_url"):
                        comp["source_url"] = batch[0]["url"]

                    comp["source_type"] = source_types.get(comp["source_url"], "webpage")

                    comp["normalized_price"] = normalize_price(comp.get("pricing"))

                    if not is_relevant(comp, core_subject, aliases):
                        dropped_count += 1
                        print(
                            f"  [Extractor] Dropped off-topic entry: "
                            f"{comp.get('company_name')} | "
                            f"product={comp.get('product_name')} | "
                            f"core_subject={core_subject} | "
                            f"aliases={aliases}"
                        )
                        continue

                    all_companies.append(comp)
                    print(f"  [Extractor] Extracted: {comp['company_name']}")

        except Exception as error:
            print(f"  [Extractor] Extraction batch {b_idx} failed: {error}")

    print(
        f"  [Extractor] Total companies extracted: {len(all_companies)} "
        f"(dropped {dropped_count} off-topic entries)"
    )

    return all_companies