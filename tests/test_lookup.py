"""Tests for catalogue search.

The engine returns a list of {domain, score, matched, row} dicts, best first. These
tests assert behaviour a caller depends on: the right row for a real question, a
deterministic order, and an honest empty result rather than an exception on a miss.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import lookup as L


def key_of(domain):
    for d in L.domains():
        if d["domain"] == domain:
            return d["key"]
    raise KeyError(domain)


def labels(domain, query, top=3):
    key = key_of(domain)
    return [h["row"].get(key) for h in L.lookup(domain, query, top=top)]


def test_every_domain_loads_and_reports_its_rows():
    ds = L.domains()
    assert len(ds) >= 8
    for d in ds:
        assert d["rows"] > 0, d["domain"]
        assert L.lookup(d["domain"], "a", top=1) is not None


def test_fintech_dashboard_surfaces_a_financial_style():
    top = labels("style", "fintech dashboard", top=3)
    assert any("financial" in str(x).lower() for x in top), top
    assert "bitcoin" not in str(top[0]).lower(), top


def test_banking_dashboard_surfaces_a_financial_style():
    top = labels("style", "banking dashboard", top=2)
    assert any("financial" in str(x).lower() for x in top), top


def test_bakery_surfaces_the_bakery_palette():
    assert any("bakery" in str(x).lower() for x in labels("colour", "bakery warm", top=3))


def test_editorial_serif_surfaces_an_editorial_pairing():
    top = [str(x).lower() for x in labels("typography", "editorial serif", top=3)]
    assert any("editorial" in x or "serif" in x for x in top), top


def test_ux_query_names_a_real_validation_issue():
    top = [str(x).lower() for x in labels("ux", "form validation error", top=3)]
    assert any("validation" in x or "error" in x for x in top), top


def test_trend_over_time_gets_a_chart():
    top = [str(x).lower() for x in labels("chart", "trend over time", top=3)]
    assert any("trend" in x or "line" in x for x in top), top


def test_unknown_domain_raises_with_the_list():
    try:
        L.lookup("nonsense", "anything")
    except ValueError as exc:
        assert "style" in str(exc)
    else:
        raise AssertionError("an unknown domain must raise ValueError")


def test_unmatched_query_returns_empty():
    assert L.lookup("chart", "zzzqqq xxxyyy") == []


def test_empty_query_returns_empty():
    assert L.lookup("style", "") == []


def test_ranking_is_deterministic():
    a = L.lookup("style", "minimal editorial")
    L.clear_cache()
    b = L.lookup("style", "minimal editorial")
    k = key_of("style")
    assert [h["row"][k] for h in a] == [h["row"][k] for h in b]
    assert [h["score"] for h in a] == [h["score"] for h in b]


def test_top_limits_results():
    assert len(L.lookup("style", "dark", top=2)) <= 2


def test_scores_descend():
    res = L.lookup("style", "premium editorial", top=5)
    scores = [h["score"] for h in res]
    assert scores == sorted(scores, reverse=True)


def test_bad_top_is_rejected():
    try:
        L.lookup("style", "dark", top=0)
    except ValueError:
        pass
    else:
        raise AssertionError("top=0 must be rejected")


def test_data_stays_reasonable_in_size():
    total = sum(os.path.getsize(os.path.join(L.DATA_DIR, f))
                for f in os.listdir(L.DATA_DIR) if f.endswith(".csv"))
    assert total < 2_000_000, f"{total} bytes"
