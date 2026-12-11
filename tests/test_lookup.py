"""Tests for catalogue search.

The engine returns a list of {domain, score, matched, row} dicts, best first. These
tests assert what a caller depends on: the right row for a real question, a
deterministic order, quoted CSV fields surviving the round trip, and an honest empty
result rather than an exception on a miss.

The plausibility tests name what a designer would accept, not the exact score. A
change to the ranking is allowed to reshuffle rows within the plausible set; it is
not allowed to put a bakery palette in front of a fintech query.
"""

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import lookup as L


EXPECTED_ROWS = {
    "style": 89,
    "product": 194,
    "colour": 194,
    "typography": 74,
    "reasoning": 194,
    "chart": 25,
    "motion": 20,
    "ux": 141,
    "icon": 105,
    "landing": 34,
    "app": 32,
}


def key_of(domain):
    for d in L.domains():
        if d["domain"] == domain:
            return d["key"]
    raise KeyError(domain)


def labels(domain, query, top=3):
    key = key_of(domain)
    return [hit["row"].get(key, "") for hit in L.lookup(domain, query, top=top)]


def lowered(xs):
    return [str(x).lower() for x in xs]


# --------------------------------------------------------------- the catalogue


def test_every_domain_loads_with_its_expected_row_count():
    counts = {d["domain"]: d["rows"] for d in L.domains()}
    assert counts == EXPECTED_ROWS


def test_domains_reports_key_and_columns():
    for d in L.domains():
        assert d["key"] in d["columns"]
        assert d["description"]
        assert d["file"].endswith(".csv")


def test_every_csv_parses_with_the_csv_module():
    # A quoted field holding a comma must come back as one value, not two.
    for d in L.domains():
        with open(os.path.join(L.DATA_DIR, d["file"]), newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        assert len(rows) == d["rows"]
        assert all(isinstance(v, str) for row in rows for v in row.values())


def test_quoted_commas_survive():
    m = [r for r in L.lookup("style", "minimalism", top=5)
         if r["row"]["Style Category"] == "Minimalism & Swiss Style"]
    assert m, "Minimalism & Swiss Style should be findable"
    assert "," in m[0]["row"]["Best For"], m[0]["row"]["Best For"]


def test_columns_dropped_at_copy_time_are_absent():
    d = {x["domain"]: x for x in L.domains()}["style"]
    assert "Design System Variables" not in d["columns"]
    assert "Style Category" in d["columns"]


def test_data_stays_under_the_size_budget():
    total = sum(os.path.getsize(os.path.join(L.DATA_DIR, f))
                for f in os.listdir(L.DATA_DIR) if f.endswith(".csv"))
    assert total < 600_000, f"{total} bytes"


# --------------------------------------------------------------- plausibility


def test_fintech_dashboard_surfaces_a_plausible_style():
    top = labels("style", "fintech dashboard", top=4)
    joined = " ".join(lowered(top))
    assert "dashboard" in joined or "financial" in joined, top
    assert not any(word in lowered(top)[0] for word in ("bakery", "clay", "sketch")), top


def test_fintech_dashboard_surfaces_a_plausible_chart():
    hits = L.lookup("chart", "fintech dashboard", top=3)
    types = lowered([h["row"]["Best Chart Type"] for h in hits])
    assert hits, "a fintech dashboard query must return at least one chart"
    assert any(w in " ".join(types) for w in ("candle", "line", "bullet", "bar")), types


def test_fintech_surfaces_the_fintech_product():
    top = lowered(labels("product", "fintech", top=3))
    assert any("fintech" in x or "financial" in x or "finance" in x for x in top), top


def test_banking_dashboard_surfaces_a_financial_style():
    top = lowered(labels("style", "banking dashboard", top=3))
    assert any("financial" in x or "dashboard" in x for x in top), top


def test_bakery_surfaces_the_bakery_palette():
    assert "Bakery/Cafe" in labels("colour", "bakery warm", top=3)


def test_editorial_serif_surfaces_an_editorial_pairing():
    top = lowered(labels("typography", "editorial serif", top=3))
    assert any("editorial" in x or "serif" in x for x in top), top


def test_ux_query_names_a_real_validation_issue():
    top = lowered(labels("ux", "form validation error", top=3))
    assert any("validation" in x or "error" in x for x in top), top


def test_trend_over_time_gets_a_line_chart():
    assert labels("chart", "trend over time", top=1) == ["Trend Over Time"]


def test_exact_chart_type_is_the_first_row_for_its_name():
    assert labels("chart", "line chart", top=1) == ["Trend Over Time"]


def test_sticky_navigation_is_found_by_its_own_words():
    assert labels("ux", "sticky navigation", top=1) == ["Sticky Navigation"]


def test_hamburger_finds_the_list_icon():
    assert labels("icon", "hamburger menu", top=1) == ["list"]


def test_motion_query_finds_a_hover_pattern():
    top = lowered(labels("motion", "hover button", top=3))
    assert any("hover" in x for x in top), top


def test_social_proof_lands_on_a_landing_pattern():
    top = lowered(labels("landing", "social proof", top=3))
    assert any("testimonial" in x or "social" in x or "trust" in x for x in top), top


def test_app_query_finds_an_accessible_label_rule():
    top = lowered(labels("app", "icon button label", top=3))
    assert any("label" in x for x in top), top


# --------------------------------------------------------------- ranking


def test_matched_terms_are_reported():
    hits = L.lookup("style", "fintech dashboard", top=1)
    assert hits[0]["matched"] == ["fintech", "dashboard"]


def test_scores_are_positive_and_descending():
    hits = L.lookup("style", "premium editorial", top=5)
    scores = [h["score"] for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert all(s > 0 for s in scores)


def test_multi_term_query_prefers_a_row_matching_both():
    # A row with both query words must outrank a row with one, however strong.
    hits = L.lookup("typography", "elegant luxury", top=5)
    both = [h for h in hits if len(h["matched"]) == 2]
    one = [h for h in hits if len(h["matched"]) == 1]
    if both and one:
        assert min(h["score"] for h in both) > max(h["score"] for h in one)


def test_direct_match_outranks_a_synonym_only_match():
    # "trash" appears verbatim in an icon name; "delete" is a synonym elsewhere.
    hits = L.lookup("icon", "trash delete", top=3)
    assert hits[0]["row"]["Icon Name"] == "trash"
    assert hits[0]["score"] > hits[1]["score"]


def test_top_limits_and_defaults():
    assert len(L.lookup("style", "dark mode", top=2)) == 2
    assert len(L.lookup("style", "dark mode")) <= 5
    assert len(L.lookup("style", "dark mode", top=100)) > 5


def test_plurals_reach_the_singular_row():
    assert "Executive Dashboard" in labels("style", "dashboards", top=5)


# --------------------------------------------------------------- determinism


def test_ranking_is_deterministic_across_a_cache_reset():
    first = L.lookup("style", "minimal editorial")
    L.clear_cache()
    second = L.lookup("style", "minimal editorial")
    key = key_of("style")
    assert [h["row"][key] for h in first] == [h["row"][key] for h in second]
    assert [h["score"] for h in first] == [h["score"] for h in second]


def test_every_domain_is_deterministic():
    for d in L.domains():
        name = d["domain"]
        a = L.lookup(name, "modern clean", top=3)
        b = L.lookup(name, "modern clean", top=3)
        assert [(h["row"], h["score"]) for h in a] == [(h["row"], h["score"]) for h in b]


def test_row_dicts_are_copies():
    # A caller editing its result must not corrupt the cached index.
    hit = L.lookup("chart", "trend over time", top=1)[0]
    hit["row"]["Data Type"] = "mutated"
    again = L.lookup("chart", "trend over time", top=1)[0]
    assert again["row"]["Data Type"] == "Trend Over Time"


# --------------------------------------------------------------- misses


def test_unknown_words_return_an_empty_list():
    assert L.lookup("chart", "zzzqqq xxxyyy") == []


def test_empty_and_stopword_queries_return_empty():
    assert L.lookup("style", "") == []
    assert L.lookup("style", "   ") == []
    assert L.lookup("style", "the and of") == []


def test_unknown_domain_raises_and_names_the_real_ones():
    try:
        L.lookup("nonsense", "anything")
    except ValueError as exc:
        assert "style" in str(exc) and "chart" in str(exc)
    else:
        raise AssertionError("an unknown domain must raise ValueError")


def test_bad_top_is_rejected():
    for bad in (0, -1, 1.5, True):
        try:
            L.lookup("style", "dark", top=bad)
        except ValueError:
            continue
        raise AssertionError(f"top={bad!r} must be rejected")


def test_a_miss_is_not_an_error_for_any_domain():
    for d in L.domains():
        assert L.lookup(d["domain"], "zzzqqq", top=3) == []


def test_a_generic_noun_does_not_outrank_a_specific_one():
    # "shop" appears in many product names and in almost no prose; "coffee" is the
    # term that carries meaning. Before the generic-noun rule, Florist/Plant Shop won
    # this query on the word "shop" alone.
    top = labels("product", "coffee shop", top=2)
    assert any("bakery" in str(x).lower() or "cafe" in str(x).lower() for x in top), top


def test_a_specific_noun_still_reaches_its_own_row():
    top = labels("product", "an online store for plants", top=2)
    assert any("florist" in str(x).lower() for x in top), top


def test_unknown_query_word_does_not_zero_a_synonym():
    # "roastery" appears in no row; its synonyms must still reach the cafe archetype.
    top = labels("product", "coffee roastery", top=2)
    assert any("bakery" in str(x).lower() or "cafe" in str(x).lower() for x in top), top
