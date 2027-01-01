"""Feature 003: from rough words to clear requirements."""

from __future__ import annotations

import pytest
from conftest import CLEAR

from spec_desk.agent import NoAgent
from spec_desk.demo_agent import DemoAgent
from spec_desk.drafts import next_folder
from spec_desk.codebase import Codebase
from spec_desk.features import Features
from spec_desk.ideas import Ideas
from spec_desk.lists import NeedsYes, Requirements
from spec_desk.project import Problem
from spec_desk.secrets_check import find_secret
from spec_desk.sources import check_source

IDEA = "delivery drivers circle the block because nobody knows what is free. show the free spots somehow. the garden should be able to close one. keep it quick."


@pytest.fixture
def desk(person):
    def make(agent=None, **documents):
        one = person(agent=agent, **(documents or {"spec": CLEAR}))
        one.requirements = Requirements(one.desk)
        one.ideas = Ideas(one.desk, one.requirements, look_up=lambda word, article, private: f"https://en.wikipedia.org/wiki/{article}" if word != "Overstay" else "")
        one.features = Features(one.desk, one.requirements, Codebase(one.desk, one.requirements))
        return one

    return make


def confirm_all(one, idea):
    for point in one.ideas.get(idea["id"])["points"]:
        if not point["odd_word"]["word"]:
            one.ideas.mark(idea["id"], point["id"], "yes")


def test_scenario1_points_show_words_meaning_example_and_state(desk):
    one = desk()
    idea = one.ideas.get(one.ideas.start(IDEA)["id"])
    assert idea["text"] == IDEA and len(idea["points"]) == 3
    for point in idea["points"]:
        assert point["quote"] in IDEA and "MUST" in point["wording"] and point["example"]
        assert point["state"] in ("understood", "guessed", "not understood")


def test_scenarios_2_and_4_a_wrong_word_is_marked_and_remembered(desk):
    one = desk()
    idea = one.ideas.start(IDEA)
    now = one.ideas.get(idea["id"])
    odd = next(p for p in now["points"] if p["odd_word"]["word"])
    assert odd["odd_word"] == {"word": "garden", "likely": "guard"} and "garden" in odd["wording"].lower()
    with pytest.raises(Problem, match="garden"):
        one.ideas.mark(idea["id"], odd["id"], "yes")
    one.ideas.say(idea["id"], "Yes, guard")
    assert "guard MUST" in next(p for p in one.ideas.get(idea["id"])["points"] if p["id"] == odd["id"])["wording"]
    second = one.ideas.get(one.ideas.start("the garden should see a list of passes")["id"])
    assert "guard" in second["points"][0]["wording"] and not second["points"][0]["odd_word"]["word"]


def test_scenario3_a_correction_leaves_confirmed_points_alone(desk):
    one = desk()
    idea = one.ideas.start(IDEA)
    points = one.ideas.get(idea["id"])["points"]
    one.ideas.mark(idea["id"], points[2]["id"], "yes")
    one.ideas.say(idea["id"], "The system MUST show the free spots on a screen at the entrance.", about=points[0]["id"])
    now = one.ideas.get(idea["id"])["points"]
    assert "screen at the entrance" in now[0]["wording"] and not now[0]["confirmed"]
    assert now[2]["wording"] == points[2]["wording"] and now[2]["confirmed"]


def test_scenarios_5_6_and_12_private_until_added_with_the_original_words(desk):
    one = desk()
    idea = one.ideas.start(IDEA)
    one.ideas.say(idea["id"], "Yes, guard")
    assert not (one.folder / "product").exists()  # scenario 12: nothing in the project yet
    with pytest.raises(Problem):
        one.ideas.add_to_project(idea["id"])
    confirm_all(one, idea)
    one.ideas.check(idea["id"])
    assert all(p["read_back"].startswith("I would build") for p in one.ideas.get(idea["id"])["points"])
    made = one.ideas.add_to_project(idea["id"])
    assert made == ["R-001", "R-002", "R-003"]
    first = one.requirements.all()[0]
    assert first["state"] == "agreed" and first["origins"][0]["text"] in IDEA
    kept, = (one.folder / "product" / "ideas").glob("*.md")
    assert IDEA in kept.read_text("utf-8")
    assert "R-001" in (one.folder / "product" / "requirements.md").read_text("utf-8")


def test_fr010_a_guess_never_becomes_a_requirement(desk):
    one = desk()
    idea = one.ideas.start(IDEA)
    points = one.ideas.get(idea["id"])["points"]
    one.ideas.mark(idea["id"], points[0]["id"], "yes")
    one.ideas.mark(idea["id"], points[2]["id"], "unknown")
    one.ideas.check(idea["id"])
    assert one.ideas.add_to_project(idea["id"]) == ["R-001"]


def test_scenario6_a_read_back_that_differs_is_marked(desk):
    one = desk()
    idea = one.ideas.start("we want to send the pass quickly")
    point = one.ideas.get(idea["id"])["points"][0]
    one.ideas.mark(idea["id"], point["id"], "yes")
    one.ideas.check(idea["id"])
    assert one.ideas.get(idea["id"])["points"][0]["differs"]
    with pytest.raises(Problem):
        one.ideas.add_to_project(idea["id"])


def test_scenario7_only_a_problem_gets_directions(desk):
    one = desk()
    idea = one.ideas.get(one.ideas.start("nobody knows where the delivery people are parked")["id"])
    assert len(idea["directions"]) in (2, 3) and idea["points"] == []
    assert all(d["gives"] and d["costs"] for d in idea["directions"])
    one.ideas.say(idea["id"], "Send a message")
    assert one.ideas.get(idea["id"])["points"]


def test_scenario9_a_new_wish_is_added_and_the_question_asked_again(desk):
    one = desk()
    idea = one.ideas.start(IDEA)
    before = one.ideas.get(idea["id"])
    one.ideas.say(idea["id"], "also send a report to the office every month")
    now = one.ideas.get(idea["id"])
    assert len(now["points"]) == len(before["points"]) + 1 and now["question"] == before["question"]


def test_scenario10_a_changed_requirement_is_talked_through_before_a_spec(desk):
    one = desk()
    idea = one.ideas.start("show the free spots")
    confirm_all(one, idea)
    one.ideas.check(idea["id"])
    one.ideas.add_to_project(idea["id"])
    item = one.requirements.item("requirements.md", "R-001")
    record = one.desk.edit("product", "requirements.md", item.key, item.body, "The system MUST show the free spots quickly.")
    with pytest.raises(Problem, match="R-001"):
        one.features.make_spec("Free spots", "", ["R-001"])
    one.desk.say("product", record["id"], "within 5 seconds")
    now = one.project.record("product", record["id"])
    one.desk.agree("product", record["id"], now["wording"], now["example"])
    assert one.requirements.all()[0]["state"] == "agreed"
    assert one.requirements.all()[0]["origins"]  # the original words are still linked


def test_scenario11_a_draft_spec_from_picked_requirements(desk):
    one = desk()
    idea = one.ideas.start(IDEA)
    one.ideas.say(idea["id"], "Yes, guard")
    confirm_all(one, idea)
    one.ideas.check(idea["id"])
    one.ideas.add_to_project(idea["id"])
    folder = one.features.make_spec("Free visitor spots", "Drivers see what is free.", ["R-001", "R-002"])
    assert folder == "002-free-visitor-spots"
    document = one.project.document(folder, "spec.md")
    assert document.title == "Free visitor spots"
    assert document.by_id("FR-002").body == "The guard MUST be able to close a visitor spot."
    assert len([i for i in document.items if i.kind == "scenario"]) == 2
    assert "show the free spots somehow" in document.text and "product/ideas/" in document.text
    assert one.project.changes(folder, "spec.md") == []
    assert next_folder(one.project, "x").startswith("003")


def test_story2_scenarios_2_4_6_terms_with_checked_sources(desk):
    one = desk()
    idea = one.ideas.start(IDEA)
    one.ideas.find_words(idea["id"])
    better = one.ideas.get(idea["id"])["better"]
    assert 8 <= len(better["terms"]) <= 12 and len(better["fields"]) in (2, 3) and better["leaves_out"]
    assert all(t["meaning"] and t["names"] and t["lets_you_ask"] for t in better["terms"])
    assert next(t for t in better["terms"] if t["word"] == "Overstay")["source"] == ""
    assert len(better["problems"]) in (2, 3)  # scenario 3


def test_story2_scenario5_only_marked_words_and_only_after_a_yes(desk):
    one = desk()
    idea = one.ideas.start(IDEA)
    one.ideas.find_words(idea["id"])
    one.ideas.rewrite(idea["id"], ["Occupancy"])
    now = one.ideas.get(idea["id"])
    assert "occupancy" in now["better"]["rewritten"] and "quota" not in now["better"]["rewritten"].lower()
    assert now["text_now"] == IDEA
    one.ideas.accept_rewrite(idea["id"])
    now = one.ideas.get(idea["id"])
    assert "occupancy" in now["text_now"] and now["text"] == IDEA
    assert "**Occupancy**" in (one.folder / "GLOSSARY.md").read_text("utf-8")


def test_fr018_only_a_general_title_leaves_the_computer():
    asked = []

    def read(title):
        asked.append(title)
        return {"title": title, "extract": "A quota is a limit.", "type": "standard"}

    assert check_source("Quota", "Quota", ["garden app"], read).endswith("/wiki/Quota")
    assert check_source("Quota", "Garden app quota for our homes", ["garden app"], read) == ""
    assert check_source("Quota", "a long title with many of the words of the owner", [], read) == ""
    assert check_source("Grace period", "Quota", [], read) == ""  # the article does not use the word
    assert asked == ["Quota", "Quota"]
    assert check_source("Quota", "Quota", [], lambda title: None) == ""


@pytest.mark.parametrize("text, found", [
    ("use password: hunter2secret!", True), ("the key is AKIAABCDEFGHIJKLMNOP", True), ("ghp_" + "a1B2" * 9, True),
    ("people forget their password", False), ("the secret is to be kind", False), ("a pass for 7ABC123", False),
])
def test_fr019_text_that_looks_like_a_secret(text, found):
    assert bool(find_secret(text)) is found


def test_fr019_the_app_warns_before_it_saves(desk):
    one = desk()
    with pytest.raises(NeedsYes, match="Nothing was saved or sent"):
        one.ideas.start("log in with password: hunter2secret!")
    assert one.ideas.all() == []
    one.ideas.start("log in with password: hunter2secret!", sure=True)
    assert len(one.ideas.all()) == 1


def test_edge_cases_no_agent_and_i_dont_know(desk):
    one = desk(agent=NoAgent())
    idea = one.ideas.get(one.ideas.start(IDEA)["id"])
    assert idea["text"] == IDEA and "waits" in idea["waiting"]
    one.project.agent = DemoAgent()
    one.ideas.try_again(idea["id"])
    for _ in range(3):
        one.ideas.say(idea["id"], "I don't know" if False else "idk")
    assert all(not p["confirmed"] for p in one.ideas.get(idea["id"])["points"])


def test_a_made_up_quote_is_only_a_guess(desk):
    class Inventing(DemoAgent):
        def _idea(self, data):
            turn = super()._idea(data)
            turn["points"][0]["quote"] = "the owner never said this"
            return turn

    one = desk(agent=Inventing())
    assert one.ideas.get(one.ideas.start(IDEA)["id"])["points"][0]["state"] == "guessed"
