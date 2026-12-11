"""Catalogue lookup over the design reference tables.

Ferrule's prose references are good at explaining a direction and poor at answering a
narrow question quickly. This module is the index: eleven CSV tables copied from the
UI UX Pro Max catalogue, searched lexically so an agent can ask for "fintech dashboard"
and get rows instead of rereading a chapter.

Source: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
Licence: MIT, Copyright (c) 2024 Next Level Builder. The full licence text and the
trimming notes are in ``ferrule/data/README.md``.

Ranking is BM25 over field-weighted token counts, with three additions: a suffix
stemmer for plurals, a small one-hop synonym map, and a phrase bonus when the query
appears verbatim in the row's name or keywords. Ties break on the row's key column,
so the same query returns the same order on every run.

Limits, stated plainly:

* Lexical only. A query whose words never appear in a table, directly or through the
  synonym map, scores zero. There is no embedding model, no fuzzy spelling match and
  no semantic inference. An unknown query returns an empty list, not a guess.
* Synonyms are a fixed map of 29 entries. They are one hop: a synonym is never
  expanded again.
* The stemmer handles plural and common suffix forms only. It does not handle
  irregular verbs ("wrote" to "write") or derivations ("editorial" to "editor").
* The tables are a trimmed copy. Columns not queried are still returned with each row,
  but anything dropped at copy time is gone. Row counts match the upstream files.
* Loading parses and indexes all rows of a domain once, then caches in process. The
  index is read-only; nothing here writes to disk.
"""

from __future__ import annotations

import csv
import math
import os
import re
from dataclasses import dataclass

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

# BM25 constants. k1 controls term frequency saturation, b controls length
# normalisation. These are the usual defaults and no tuning was done beyond a spot
# check of the example queries in the tests.
K1 = 1.2
B = 0.75

# A synonym contributes less than the term the caller typed, so a direct match
# always outranks a row reached only through the map.
EXPANSION_WEIGHT = 0.55

# Multi-term queries are scored by sum, then scaled by coverage so a row matching
# both words beats a row matching one of them very strongly.
COVERAGE_FLOOR = 0.55

# A query term appearing in the row's key column is strong evidence that the row is
# about that term, stronger than a paragraph of supporting prose that mentions it.
# The bonus is scaled by how many query terms reach the key column at all.
KEY_BONUS = 9.0


@dataclass(frozen=True)
class Domain:
    """One searchable table.

    ``fields`` maps a CSV column to a weight. A weight above 2 marks an identifying
    column (name, keywords); below 1 marks supporting prose. Columns absent from
    ``fields`` are not searched but are still returned in each result row.
    """

    name: str
    filename: str
    key: str
    description: str
    fields: tuple[tuple[str, float], ...]


DOMAINS: tuple[Domain, ...] = (
    Domain(
        "style", "styles.csv", "Style Category",
        "Visual directions: keywords, colour, effects, best fit and CSS vocabulary.",
        (
            ("Style Category", 3.0), ("Keywords", 2.5), ("Aliases", 2.0),
            ("Style ID", 1.5), ("Type", 1.5), ("Best For", 1.5),
            ("AI Prompt Keywords", 1.0), ("Effects & Animation", 0.7),
            ("Primary Colors", 0.5), ("CSS/Technical Keywords", 0.4),
        ),
    ),
    Domain(
        "product", "products.csv", "Product Type",
        "Product categories with a recommended style, landing pattern and palette.",
        (
            ("Product Type", 3.0), ("Keywords", 2.5),
            ("Primary Style Recommendation", 1.2), ("Secondary Styles", 1.0),
            ("Landing Page Pattern", 1.0), ("Dashboard Style (if applicable)", 1.0),
            ("Color Palette Focus", 0.7), ("Key Considerations", 0.6),
        ),
    ),
    Domain(
        "colour", "colors.csv", "Product Type",
        "Semantic colour tokens per product type, with hex values for each role.",
        (("Product Type", 3.0), ("Notes", 1.5)),
    ),
    Domain(
        "typography", "typography.csv", "Font Pairing Name",
        "Heading and body font pairings with mood, fit and Google Fonts import code.",
        (
            ("Font Pairing Name", 3.0), ("Mood/Style Keywords", 2.5),
            ("Heading Font", 1.5), ("Body Font", 1.0), ("Category", 1.5),
            ("Best For", 1.5), ("Notes", 0.8),
        ),
    ),
    Domain(
        "reasoning", "ui-reasoning.csv", "UI_Category",
        "UI category to pattern, style priority, colour and typography mood, plus "
        "decision rules and anti-patterns.",
        (
            ("UI_Category", 3.0), ("Style_Priority", 2.0),
            ("Recommended_Pattern", 1.5), ("Color_Mood", 1.2),
            ("Typography_Mood", 1.2), ("Key_Effects", 1.0),
            ("Reasoning", 1.0), ("Anti_Patterns", 0.8),
            ("Decision_Rules", 0.6),
        ),
    ),
    Domain(
        "chart", "charts.csv", "Data Type",
        "Chart selection by data type: when to use, when not to, accessibility and "
        "library advice.",
        (
            ("Data Type", 3.0), ("Keywords", 2.5), ("Best Chart Type", 2.0),
            ("Secondary Options", 1.5), ("When to Use", 0.8),
            ("Library Recommendation", 0.8), ("Accessibility Notes", 0.5),
        ),
    ),
    Domain(
        "motion", "motion.csv", "Category",
        "Motion patterns by intensity: trigger, duration, easing and GSAP snippet.",
        (
            ("Category", 3.0), ("Keywords", 2.5), ("Intensity Tier", 1.5),
            ("Trigger", 1.2), ("Do", 0.8), ("Easing", 0.8),
            ("Performance Notes", 0.5), ("Don't", 0.4),
        ),
    ),
    Domain(
        "ux", "ux-guidelines.csv", "Issue",
        "Interface guideline rows: the issue, the do and don't, and code examples.",
        (
            ("Issue", 3.0), ("Category", 2.0), ("Platform", 1.5),
            ("Description", 1.2), ("Do", 0.8), ("Don't", 0.4),
        ),
    ),
    Domain(
        "icon", "icons.csv", "Icon Name",
        "Phosphor icon names by category, with keywords, usage and import code.",
        (
            ("Icon Name", 3.0), ("Keywords", 2.5), ("Category", 2.0),
            ("Best For", 1.5), ("Usage", 1.2), ("Style", 1.0),
            ("Semantic Role", 0.8),
        ),
    ),
    Domain(
        "landing", "landing.csv", "Pattern Name",
        "Landing page patterns: section order, CTA placement and conversion notes.",
        (
            ("Pattern Name", 3.0), ("Keywords", 2.5), ("Pattern ID", 1.5),
            ("Aliases", 1.5), ("Section Order", 1.0),
            ("Primary CTA Placement", 1.0), ("Color Strategy", 0.8),
            ("Recommended Effects", 0.7),
        ),
    ),
    Domain(
        "app", "app-interface.csv", "Issue",
        "Native app interface rules for iOS, Android and React Native.",
        (
            ("Issue", 3.0), ("Keywords", 2.5), ("Category", 2.0),
            ("Platform", 1.5), ("Description", 1.2), ("Do", 0.8),
        ),
    ),
)

_BY_NAME = {d.name: d for d in DOMAINS}

# Generic nouns that name a container, not a domain. They match many rows and carry
# almost no discriminating power, so they must not earn the name bonus and should not
# count toward coverage when a specific term also matched.
GENERIC = frozenset({"shop", "store", "site", "app", "page", "tool", "product", "brand",
                     "platform", "service", "thing", "company", "business", "example"})

STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "but", "by", "can", "do",
    "does", "for", "from", "had", "has", "have", "how", "if", "in", "into", "is",
    "it", "its", "me", "my", "no", "not", "of", "on", "or", "our", "out", "over",
    "should", "so", "than", "that", "the", "their", "them", "then", "there",
    "these", "they", "this", "to", "up", "use", "using", "via", "was", "we",
    "were", "what", "when", "where", "which", "who", "will", "with", "you", "your",
})

# One-hop expansions into the catalogue's own vocabulary. Keys are stemmed forms.
# This is deliberately short: every entry is a claim about the vocabulary of these
# tables, and an entry that is wrong quietly dilutes precision.
SYNONYMS = {
    "fintech": ("finance", "financial", "banking", "payment", "trading", "money"),
    "finance": ("fintech", "financial", "banking", "payment", "money"),
    "financial": ("finance", "fintech", "banking", "payment"),
    "banking": ("finance", "fintech", "payment"),
    "dashboard": ("analytics", "kpi", "monitoring", "reporting", "chart"),
    "analytics": ("dashboard", "kpi", "metric", "reporting"),
    "crypto": ("blockchain", "web3", "bitcoin", "wallet", "defi"),
    "ecommerce": ("commerce", "shop", "store", "retail", "checkout"),
    "saas": ("software", "b2b", "subscription", "cloud"),
    "login": ("authentication", "password", "auth", "sign-in"),
    "signup": ("registration", "onboarding", "auth"),
    "checkout": ("payment", "cart", "purchase", "form"),
    "mobile": ("app", "ios", "android"),
    "app": ("mobile", "application"),
    "chart": ("graph", "plot", "diagram", "visualization"),
    "graph": ("chart", "plot"),
    "motion": ("animation", "transition", "easing"),
    "animation": ("motion", "transition", "easing"),
    "accessibility": ("a11y", "contrast", "keyboard"),
    "a11y": ("accessibility", "contrast", "keyboard"),
    "kpi": ("metric", "dashboard", "stat", "target"),
    "onboarding": ("signup", "walkthrough"),
    "healthcare": ("health", "medical", "clinic", "patient"),
    "education": ("learning", "course", "school", "student"),
    "travel": ("booking", "trip", "flight", "hotel"),
    "food": ("restaurant", "recipe", "delivery", "menu"),
    "coffee": ("cafe", "bakery", "food", "roastery", "espresso"),
    "cafe": ("coffee", "bakery", "restaurant", "food"),
    "bakery": ("cafe", "coffee", "food", "pastry"),
    "restaurant": ("food", "menu", "dining", "cafe"),
    "bar": ("cocktail", "food", "drinks"),
    "ai": ("artificial-intelligence", "machine-learning", "chatbot", "llm"),
    "table": ("grid", "data-table"),
    "dark": ("night", "dim"),
}

_WORD_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _tokens(text: str) -> list[str]:
    """Lowercase word tokens. Hyphenated compounds yield the whole and its parts.

    Both forms are indexed, so "time-series" is reachable from "time-series" and from
    either half. Tokens shorter than two characters are dropped as noise.
    """
    out = []
    for raw in _WORD_RE.findall((text or "").lower()):
        parts = [raw] + [p for p in raw.split("-") if 2 <= len(p)]
        for part in parts:
            if 2 <= len(part) <= 40 and part not in STOPWORDS:
                out.append(part)
    return out


def _stem(token: str) -> str:
    """A small suffix stripper, not a linguistic stemmer.

    It handles the plural and participle forms that differ between a query and a
    table, and nothing else. Compounds are stemmed on their last part only.
    """
    if "-" in token:
        head, _, tail = token.rpartition("-")
        return f"{head}-{_stem(tail)}"
    if len(token) > 5 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 6 and token.endswith("ing"):
        return token[:-3]
    if len(token) > 5 and token.endswith("ed"):
        return token[:-2]
    if len(token) > 4 and token.endswith("s") and not token.endswith(("ss", "us", "is", "as", "os")):
        return token[:-1]
    return token


def _variants(term: str) -> list[tuple[str, float, str]]:
    """Query term, its stem and its synonyms, each with a weight and an idf key.

    A synonym carries the idf of the word the caller typed, not its own. Otherwise a
    rare synonym would outrank a common direct hit: "line chart" sends "chart" to
    "diagram", and "diagram" is rarer than "chart", so without this a Sankey row
    would beat the row whose chart type is literally "Line Chart".
    """
    out = [(term, 1.0, term)]
    stemmed = _stem(term)
    if stemmed != term:
        out.append((stemmed, 1.0, stemmed))
    for synonym in SYNONYMS.get(stemmed, ()):
        out.append((synonym, EXPANSION_WEIGHT, stemmed))
        synonym_stem = _stem(synonym)
        if synonym_stem != synonym:
            out.append((synonym_stem, EXPANSION_WEIGHT, stemmed))
    return out


@dataclass
class _Index:
    """Loaded table plus the statistics BM25 needs."""

    domain: Domain
    rows: list[dict]
    vectors: list[dict[str, float]]
    lengths: list[float]
    avg_length: float
    idf: dict[str, float]
    haystacks: list[str]
    names: list[frozenset[str]]


_CACHE: dict[str, _Index] = {}


def _build(domain: Domain) -> _Index:
    path = os.path.join(DATA_DIR, domain.filename)
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames or []
        missing = [name for name, _ in domain.fields if name not in header]
        if missing:
            raise LookupError(f"{domain.filename} lacks columns: {', '.join(missing)}")
        if domain.key not in header:
            raise LookupError(f"{domain.filename} lacks the key column {domain.key!r}")
        rows = [row for row in reader]

    vectors: list[dict[str, float]] = []
    lengths: list[float] = []
    document_frequency: dict[str, int] = {}
    haystacks: list[str] = []
    names: list[frozenset[str]] = []
    for row in rows:
        frequencies: dict[str, float] = {}
        for column, weight in domain.fields:
            for token in _tokens(row.get(column) or ""):
                term = _stem(token)
                frequencies[term] = frequencies.get(term, 0.0) + weight
        vectors.append(frequencies)
        lengths.append(sum(frequencies.values()))
        for term in frequencies:
            document_frequency[term] = document_frequency.get(term, 0) + 1
        haystacks.append(" ".join(
            (row.get(column) or "").lower() for column, _ in domain.fields
        ))
        names.append(frozenset(_stem(t) for t in _tokens(row.get(domain.key) or "")))

    count = len(rows)
    avg_length = sum(lengths) / count if count else 0.0
    idf = {
        term: math.log(1 + (count - df + 0.5) / (df + 0.5))
        for term, df in document_frequency.items()
    }
    return _Index(domain, rows, vectors, lengths, avg_length, idf, haystacks, names)


def _index(name: str) -> _Index:
    domain = _BY_NAME.get(name)
    if domain is None:
        known = ", ".join(d.name for d in DOMAINS)
        raise ValueError(f"unknown domain {name!r}; available: {known}")
    cached = _CACHE.get(name)
    if cached is None:
        cached = _build(domain)
        _CACHE[name] = cached
    return cached


def clear_cache() -> None:
    """Drop parsed tables. Only useful to a test that wants to time a cold load."""
    _CACHE.clear()


def domains() -> list[dict]:
    """Every searchable domain, in definition order, with its row count.

    The count is read from the file, not declared, so a truncated or over-copied
    table shows up immediately.
    """
    out = []
    for domain in DOMAINS:
        index = _index(domain.name)
        out.append({
            "domain": domain.name,
            "description": domain.description,
            "file": domain.filename,
            "rows": len(index.rows),
            "key": domain.key,
            "columns": list(index.rows[0].keys()) if index.rows else [],
        })
    return out


def lookup(domain: str, query: str, top: int = 5) -> list[dict]:
    """Rank rows in ``domain`` against ``query``.

    Returns at most ``top`` dicts, best first, each shaped::

        {"domain": str, "score": float, "matched": [str, ...], "row": {...}}

    ``matched`` holds the query terms that hit, in query order, whether directly or
    through a synonym. ``score`` is a BM25 sum, so it is comparable within one call
    and not meaningful across domains.

    An empty or all-stopword query returns an empty list, as does a query whose every
    term is absent from the table. An unknown domain raises ValueError because that
    is a caller mistake, not a miss.
    """
    if not isinstance(top, int) or isinstance(top, bool) or top < 1:
        raise ValueError("top must be a positive integer")
    index = _index(domain)
    terms = list(dict.fromkeys(_tokens(query or "")))
    if not terms or not index.rows:
        return []

    # Variants and stems are computed once per query, not once per row.
    planned = [(term, [(_stem(variant), weight, idf_key)
                       for variant, weight, idf_key in _variants(term)])
               for term in terms]
    phrase = " ".join(terms)
    wants_phrase = len(terms) > 1
    raw_query = " ".join((query or "").split()).lower()
    key = index.domain.key
    results = []
    for position, frequencies in enumerate(index.vectors):
        total = 0.0
        matched = []
        name_weight = 0.0
        norm = index.lengths[position] / index.avg_length if index.avg_length else 0.0
        for term, variants in planned:
            best = 0.0
            hit = False
            for term_key, weight, idf_key in variants:
                frequency = frequencies.get(term_key, 0.0)
                if not frequency:
                    continue
                hit = True
                # Prefer the typed term's idf so a rare synonym cannot outrank a direct
                # hit. When the typed term appears in no document at all (a word the
                # catalogue never uses, such as "coffee"), its idf is zero and every
                # variant would score zero; fall back to the variant's own idf so the
                # synonym still reaches the row it means.
                score = index.idf.get(idf_key, 0.0) or index.idf.get(term_key, 0.0)
                score *= frequency * (K1 + 1) / (frequency + K1 * (1 - B + B * norm))
                score *= weight
                if score > best:
                    best = score
                if term_key in index.names[position]:
                    # Weight the name bonus by how rare the term is. "shop" appears in
                    # many names and is a weak claim; "falconry" would be decisive. A
                    # common word matching a name should not outrank a rare word
                    # matching the prose.
                    commonness = index.idf.get(term_key, 1.0) / (max(index.idf.values()) or 1.0)
                    if term_key in GENERIC:
                        commonness *= 0.2
                    name_weight = max(name_weight, weight * max(0.35, commonness))
            if hit:
                matched.append(term)
                # A generic noun adds almost nothing on its own; without a specific
                # term beside it, it must not carry a row over a better match.
                total += best * (0.15 if _stem(term) in GENERIC else 1.0)
        if total <= 0:
            continue

        specific = [m for m in matched if _stem(m) not in GENERIC]
        coverage = (len(specific) / len(terms)) if specific else (len(matched) / len(terms))
        total *= COVERAGE_FLOOR + (1 - COVERAGE_FLOOR) * coverage

        # A query term that appears in the row's own name is a stronger claim than the
        # same term in its prose. "fintech dashboard" should reach Financial Dashboard
        # rather than a DeFi style that merely mentions finance somewhere.
        if name_weight:
            total += KEY_BONUS * name_weight * coverage

        row = index.rows[position]
        key_text = (row.get(key) or "").strip().lower()
        if raw_query and raw_query == key_text:
            total += 2.0
        elif wants_phrase and phrase in key_text:
            total += 1.0
        elif wants_phrase and phrase in index.haystacks[position]:
            total += 0.5

        results.append({
            "domain": index.domain.name,
            "score": round(total, 4),
            "matched": matched,
            "row": dict(row),
        })

    # Ties break on the key column so the order is stable across runs and machines.
    results.sort(key=lambda item: (
        -item["score"], (item["row"].get(key) or "").lower()
    ))
    return results[:top]
