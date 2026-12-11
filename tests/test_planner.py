"""Tests for the page planner."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import planner


BRIEFS = [
    ("a cafe in Lisbon with a small bakery", "place"),
    ("a restaurant in Kyoto", "place"),
    ("a hotel with six rooms", "place"),
    ("developer tool for reviewing pull requests", "software"),
    ("an api for payments", "software"),
    ("we sell custom bicycles", "product"),
    ("a bike shop in Portland", "product"),
    ("an online store selling handmade chairs", "product"),
    ("a law firm that handles immigration", "service"),
    ("a drone for surveying farmland", "hardware"),
    ("a blog about typography", "editorial"),
]


def test_classification_accuracy():
    wrong = [(b, planner.plan(b).kind, e) for b, e in BRIEFS if planner.plan(b).kind != e]
    assert not wrong, wrong


def test_place_plan_leads_with_photographs():
    p = planner.plan("a cafe in Lisbon")
    assert "photograph" in p.leads
    assert p.visual_budget["effects"] == "none"


def test_software_plan_allows_one_effect():
    p = planner.plan("developer tool for reviewing pull requests")
    assert "one effect" in p.visual_budget["effects"]


def test_place_plan_puts_visit_early():
    p = planner.plan("a restaurant in Kyoto")
    assert p.sections.index("visit") < p.sections.index("menu")


def test_word_budget_is_tighter_for_a_place_than_for_editorial():
    assert planner.plan("a cafe").word_budget[0] < planner.plan("a blog").word_budget[0]


def test_unknown_brief_defaults_and_says_so():
    p = planner.plan("zzzz qqqq")
    assert p.kind == "software"
    assert p.confidence == 0.0
    assert any("no recognisable kind" in n for n in p.notes)


def test_ambiguous_brief_names_the_alternative():
    p = planner.plan("a software product shop")
    assert p.alternatives
    assert isinstance(p.alternatives[0][0], str)


def test_stemmer_handles_plurals():
    for singular, plural in (("bike", "bikes"), ("cafe", "cafes"), ("chair", "chairs")):
        assert planner._stem(plural) == planner._stem(singular)


def test_plan_is_json_serialisable():
    import json
    json.dumps(planner.plan("a bakery").as_dict())


def test_markdown_names_the_kind_and_the_gates():
    md = planner.render_markdown(planner.plan("a cafe in Lisbon"))
    assert "# Page plan: place" in md
    assert "`f03`" in md


def test_deterministic():
    a = planner.plan("a bakery in Rome").as_dict()
    b = planner.plan("a bakery in Rome").as_dict()
    assert a == b
