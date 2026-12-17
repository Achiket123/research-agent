import re
import os
from datetime import date

import markdown
from weasyprint import HTML


# Matches a whole word made entirely of element-symbol groups, for example
# alphanumeric codes like "Q4" or product IDs are not mistaken for formulas.
_FORMULA_TOKEN = re.compile(r"^(?:[A-Z][a-z]?\d*){2,}$")
_ELEMENT_GROUP = re.compile(r"[A-Z][a-z]?\d*")
_WORD_TOKEN = re.compile(r"\b[A-Za-z0-9]+\b")


def _subscript_formula(token):
    groups = _ELEMENT_GROUP.findall(token)
    if not any(re.search(r"\d", g) for g in groups):
        return token
    parts = []
    for group in groups:
        match = re.match(r"([A-Z][a-z]?)(\d*)", group)
        letters, digits = match.group(1), match.group(2)
        parts.append(letters + (f"<sub>{digits}</sub>" if digits else ""))
    return "".join(parts)


def apply_chemical_subscripts(text):
    """
    Converts chemical formula notation like H2SO4 into properly subscripted
    HTML (H<sub>2</sub>SO<sub>4</sub>) wherever it appears as a standalone
    word. Left alone: plain numbers, packaging units like 50Kg, and short
    alphanumeric codes that only decompose into a single element group.
    HTML tags, tag attributes (e.g. data:image base64 URLs), and embedded tags
    are left untouched to prevent image corruption.
    """
    def replace(match):
        token = match.group(0)
        return _subscript_formula(token) if _FORMULA_TOKEN.match(token) else token

    parts = re.split(r"(<[^>]+>)", text)
    result = []
    for part in parts:
        if part.startswith("<") and part.endswith(">"):
            result.append(part)
        else:
            result.append(_WORD_TOKEN.sub(replace, part))
    return "".join(result)


CSS = """

@page {
    margin: 2.2cm 2cm;
    @bottom-center {
        content: "Page " counter(page) " of " counter(pages);
        font-family: Helvetica, Arial, sans-serif;
        font-size: 8.5pt;
        color: #888;
    }
}

body {
    font-family: Helvetica, Arial, sans-serif;
    font-size: 10pt;
    line-height: 1.5;
    color: #222;
}

h1 {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 24pt;
    color: #1a1a1a;
    border-bottom: 3px solid #2c3e50;
    padding-bottom: 8px;
    margin-bottom: 12px;
    text-align: center;
}

.report-meta {
    font-size: 9.5pt;
    color: #666;
    font-style: italic;
    margin-bottom: 28px;
    text-align: center;
}

h2 {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 14pt;
    color: #1e293b;
    margin-top: 24px;
    margin-bottom: 10px;
    border-bottom: 1.5px solid #0f172a;
    padding-bottom: 4px;
    page-break-after: avoid;
}

h3 {
    font-family: Helvetica, Arial, sans-serif;
    font-size: 11.5pt;
    color: #334155;
    margin-top: 16px;
    margin-bottom: 6px;
    page-break-after: avoid;
}

p { margin: 6px 0 10px 0; text-align: justify; }

table {
    border-collapse: collapse;
    width: 100%;
    margin: 12px 0 20px 0;
    font-size: 8.5pt;
}

th, td {
    border: 1px solid #cbd5e1;
    padding: 6px 8px;
    text-align: left;
    vertical-align: top;
}

th {
    background: #1e293b;
    color: #ffffff;
    font-weight: 600;
}

tr:nth-child(even) td { background: #f8fafc; }
tr { page-break-inside: avoid; }

ul, ol { margin: 4px 0 12px 0; padding-left: 20px; }
li { margin-bottom: 4px; }

sub { font-size: 0.7em; vertical-align: sub; }

figure, .report-figure {
    margin: 16px 0;
    text-align: center;
    page-break-inside: avoid;
}

img, figure img, .report-figure img {
    max-width: 88%;
    max-height: 380px;
    width: auto;
    height: auto;
    display: block;
    margin: 0 auto;
    border: 1px solid #e2e8f0;
    border-radius: 4px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}

figcaption, .figure-caption {
    font-size: 8.5pt;
    color: #475569;
    font-style: italic;
    margin-top: 6px;
    margin-bottom: 12px;
    text-align: center;
}
"""


def render_pdf(report_markdown, output_path, generated_on=None):
    generated_on = generated_on or date.today().isoformat()

    subscripted = apply_chemical_subscripts(report_markdown)

    # insert a generated-on line right under the report title, kept
    # separate from the LLM-written content since this is metadata,
    # not analysis
    lines = subscripted.split("\n", 1)
    if lines and lines[0].startswith("# "):
        title = lines[0]
        rest = lines[1] if len(lines) > 1 else ""
        subscripted = f"{title}\n\n<p class=\"report-meta\">Generated on {generated_on}</p>\n{rest}"

    html_body = markdown.markdown(subscripted, extensions=["tables", "fenced_code"])
    full_html = f"<html><head><style>{CSS}</style></head><body>{html_body}</body></html>"
    base_dir = os.path.abspath(".")
    HTML(string=full_html, base_url=base_dir).write_pdf(output_path)
    return output_path
