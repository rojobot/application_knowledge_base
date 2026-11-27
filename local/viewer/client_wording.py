"""Wording that must not reach published text: anything that says the client is a city, a municipality or in Ontario.

One definition for both sides: test_no_client_city_wording scans the sources the site is built from, and rex_export
scans every text file it stages for the Hub. Imports only the standard library.

Vendor and generic text is allowed: Oracle product and guide wording (Oracle Municipal Code Officer, Brazil Municipal
Inscription, Oracle's Ontario payroll examples), Oracle worked-example cities, and City as an address or tax field.
"""
import re

# Client-describing patterns (matched after whitespace is folded to single spaces).
PATTERNS = [
    re.compile(r"\b(?:the|this|any|a|an|our)\s+City\b(?!\s+(?:of|Tax|Map|map|link|page|Name))"),
    re.compile(r"\bCity'?s\b"),
    re.compile(r"\bCITY\s+(?:DECISION|CHECK)\b"),
    re.compile(r"\bCity[- ](?:policy|policies|design|use|staff|outputs?|decisions?|review|requests|award|practice"
               r"|mapping|process|processes|core|benefit|option|RFP|service page|category|specific)\b"),
    re.compile(r"\bthe city\b|\bcity staff\b|\bcity-wide\b", re.I),
    re.compile(r"\bmunicipal(?:ity|ities)?\b", re.I),
    re.compile(r"\bOntario\b", re.I),
    re.compile(r"\bcouncil(?:lors?|s)?\b", re.I),
    re.compile(r"\bHamilton\b", re.I),
]

# Vendor or generic phrases that may stay. Removed from the text before the patterns run.
ALLOWED = [
    "Oracle Municipal Code Officer",
    "Vision City",                       # Oracle's worked-example company in the Financials guides
    "Municipal Code Officer setup complete",
    "Brazil Municipal Inscription",
    "many municipal regions",
    "federal, state and municipal taxes",
    "Category (Code Enforcement, Council,",
    "For Ontario use the 'ON' suffix",
    "Oracle's example ticks it for Ontario",
    "a person working in Ontario",
    "the Ontario EHT section",
    "Manitoba, Ontario and Quebec",
    "for Ontario employment",
    "subject to Ontario tax",
    "lives in Ontario",
    "semi-monthly in Ontario",
    "Add a City",
    "works council",          # PeopleSoft Recruiting's works council approval and spokesperson (ps-rec.yaml)
]


def find_hits(text: str) -> list:
    """Each disallowed phrase in the text, with some context around it. Empty list = the text may be published."""
    flat = re.sub(r"\s+", " ", text)
    for phrase in ALLOWED:
        flat = flat.replace(phrase, " ")
    hits = []
    for pat in PATTERNS:
        for m in pat.finditer(flat):
            hits.append(flat[max(0, m.start() - 60):m.end() + 40])
    return hits
