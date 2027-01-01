"""Feature 005: long lists, features, and projects that have code already."""

from __future__ import annotations

import random

import pytest
from conftest import CLEAR, git

from spec_desk.agent import NoAgent
from spec_desk.codebase import Codebase
from spec_desk.features import Features
from spec_desk.ideas import Ideas
from spec_desk.lists import GROUPS, Lists, NeedsYes, Requirements
from spec_desk.project import Problem

LIST = """Wishes from the workshop:
- Residents must be able to make a visitor pass with a plate number
- A resident must be able to make a visitor pass with their plate number
- a pass must be valid for 12 hours
- a pass must be valid for 24 hours
- the pass must appear quickly
- the guard must find a plate quickly
- expiry messages must go out quickly
- Guards must see the home number and residents must see the end time

# Later ideas
- Every page must work with the keyboard
- The office must get a monthly report of used passes
"""


@pytest.fixture
def desk(person):
    def make(agent=None, **documents):
        one = person(agent=agent, **(documents or {"spec": CLEAR}))
        one.requirements = Requirements(one.desk)
        one.lists = Lists(one.desk, one.requirements)
        one.code = Codebase(one.desk, one.requirements)
        one.features = Features(one.desk, one.requirements, one.code)
        return one

    return make


def adds_up(one, record_id):
    view = one.lists.view(record_id)
    assert sum(view["counts"].values()) == view["total"] and set(view["counts"]) == set(GROUPS)
    return view


def sorted_list(one, text=LIST):
    record = one.lists.bring_in("Workshop", text)
    one.lists.sort(record["id"])
    return record["id"], adds_up(one, record["id"])


def finish(one, identity):
    """Choose something for every pair, answer every question and keep every clear line."""
    while (view := one.lists.view(identity))["pairs"]:
        pair = view["pairs"][0]
        one.lists.choose_pair(identity, pair["id"], "join" if pair["kind"] == "repeat" else "a")
    while (view := one.lists.view(identity))["questions"] or view["later"]:
        if not view["questions"]:
            one.lists.new_sitting(identity)
            continue
        one.lists.answer(identity, view["questions"][0]["id"], 0)
    one.lists.keep(identity, [d["id"] for d in one.lists.view(identity)["clear"]])
    return adds_up(one, identity)


@pytest.mark.parametrize("kind, text, count", [
    ("text", "one wish\r\nanother wish\r\n", 2), ("markdown", "# Head\n\n- a wish\n1. another\n", 4),
    ("csv", 'ID,Requirement,Note\n1,"Residents, guards must sign in",x\n2,The pass must end,\n', 3),
])
def test_scenario1_every_line_is_saved_unchanged(desk, kind, text, count):
    one = desk()
    record = one.lists.bring_in("A list", text, kind)
    assert len(record["lines"]) == count
    if kind != "csv":
        assert [line["raw"] for line in record["lines"]] == text.replace("\r\n", "\n").rstrip("\n").split("\n")
    else:
        assert record["lines"][1]["text"] == "Residents, guards must sign in"
    adds_up(one, record["id"])


def test_scenarios_2_3_4_sorting(desk):
    one = desk()
    identity, view = sorted_list(one)
    double = next(line for line in view["lines"] if "home number" in line["raw"])
    assert len(double["drafts"]) == 2
    kinds = [p["kind"] for p in view["pairs"]]
    assert "repeat" in kinds and "conflict" in kinds
    assert view["counts"]["not a requirement"] == 3  # the heading, the empty line and the first line
    assert view["counts"]["kept"] == 0  # nothing is joined or kept before somebody chooses


def test_scenario5_one_question_for_all_lines_that_share_it(desk):
    one = desk()
    identity, view = sorted_list(one)
    quickly = next(q for q in view["questions"] if q["phrase"].lower() == "quickly")
    assert len(quickly["lines"]) == 3 and all(line["new"][0] != line["words"] for line in quickly["lines"])
    out = quickly["lines"][2]["draft"]
    one.lists.answer(identity, quickly["id"], 0, leave_out=[out])
    words = {d["id"]: d["words"] for line in one.lists.view(identity)["lines"] for d in line["drafts"]}
    assert sum("within 5 seconds" in w for w in words.values()) == 2 and "quickly" in words[out]


def test_scenario6_five_questions_and_the_rest_is_counted(desk):
    one = desk()
    odd = ["quickly", "easily", "securely", "properly", "several times", "regularly", "as needed"]
    nouns = iter(f"{a}{b}" for a in ("apple", "bridge", "candle", "dragon", "engine", "forest") for b in ("maker", "house", "wheel", "stone", "paper"))
    text = "\n".join(f"The {next(nouns)} must {next(iter([v]))} {w}" for i, w in enumerate(odd) for v in [f"move{i}"] * (7 - i))
    _, view = sorted_list(one, text)
    sizes = [len(q["lines"]) for q in view["questions"]]
    assert len(sizes) == 5 and sizes == sorted(sizes, reverse=True) and view["later"] == 2 and view["unclear_lines"] == 28


def test_scenario7_choices_are_kept(desk):
    one = desk()
    identity, view = sorted_list(one)
    one.lists.choose_pair(identity, view["pairs"][0]["id"], "both")
    again = Lists(one.desk, one.requirements).view(identity)
    assert len(again["pairs"]) == len(view["pairs"]) - 1


def test_scenario8_only_news_when_a_list_comes_in_again(desk):
    one = desk()
    identity, _ = sorted_list(one)
    done = finish(one, identity)
    changed = LIST.replace("monthly report", "weekly report").replace("# Later ideas\n", "").rstrip("\n") + "\n- Guards must print a badge\n"
    record = one.lists.bring_in("Workshop", changed)
    assert record["id"] == identity
    view = adds_up(one, identity)
    assert len(view["news"]["new"]) == 1 and len(view["news"]["changed"]) == 1 and len(view["news"]["removed"]) == 1
    assert view["counts"]["kept"] == done["counts"]["kept"] - 1  # only the changed line is open again
    line = next(line for line in view["lines"] if line.get("was"))
    assert "monthly" in line["was"]["raw"]


def test_every_line_ends_in_one_group(desk):
    one = desk()
    identity, _ = sorted_list(one)
    view = finish(one, identity)
    assert view["counts"]["not sorted yet"] == 0 and view["counts"]["joined with another"] >= 1 and view["counts"]["dropped"] >= 1
    requirements = one.requirements.all()
    assert all(r["origins"] and r["state"] == "agreed" for r in requirements)
    joined = next(r for r in requirements if "make a visitor pass" in r["words"])
    assert len(joined["origins"]) == 2  # both sources are kept


def test_sc001_random_lists_always_add_up(desk):
    one = desk()
    rng = random.Random(7)
    people, things, ends = ["The guard", "A resident", "The office"], ["see a pass", "print a list", "close a spot", "send a note"], ["quickly", "within 5 seconds", "", "etc."]
    for number in range(4):
        lines = [rng.choice(["", "# Heading", f"{rng.choice(people)} must {rng.choice(things)} {rng.choice(ends)}", f"{rng.choice(people)} must wait {rng.randint(1, 9)} minutes"]) for _ in range(40)]
        record = one.lists.bring_in(f"Random {number}", "\n".join([*lines, "last line"]))
        one.lists.sort(record["id"])
        view = adds_up(one, record["id"])
        for pair in view["pairs"][:10]:
            try:
                one.lists.choose_pair(record["id"], pair["id"], rng.choice(["join", "both", "a", "b"]))
            except Problem:
                pass
            adds_up(one, record["id"])
        drafts = [d["id"] for line in one.lists.view(record["id"])["lines"] for d in line["drafts"] if d["state"] == "open"]
        one.lists.put(record["id"], drafts[:3], "later")
        one.lists.put(record["id"], drafts[3:5], "dropped")
        adds_up(one, record["id"])


def test_edge_cases_too_long_secrets_and_no_agent(desk):
    one = desk(agent=NoAgent())
    with pytest.raises(NeedsYes, match="2 parts"):
        one.lists.bring_in("Long", "\n".join(f"wish {n}" for n in range(700)))
    assert len(one.lists.bring_in("Long", "\n".join(f"wish {n}" for n in range(700)), part=2)["lines"]) == 200
    with pytest.raises(NeedsYes, match="password"):
        one.lists.bring_in("Keys", "the password: abc123def!")
    identity, view = sorted_list(one)
    assert "No coding agent" in view["waiting"] and view["sorted"] and view["questions"]  # fixed checks still work


def test_sc003_planted_repeats_and_conflicts(desk):
    one = desk()
    nouns = ["badge", "gate camera", "parking map", "visitor log", "door code", "night shift plan", "bike rack", "charging post", "storage room", "key box",
             "lost item", "noise report", "pool card", "roof terrace", "mail shelf", "moving truck", "garden tool", "water meter", "fire drill", "guest room"]
    lines = [f"The office must be able to change the {n}" for n in nouns] + [f"The office has to be able to change a {n}" for n in nouns]
    lines += [f"The {n} report must arrive within 5 days" for n in nouns[:10]] + [f"The {n} report must arrive within 9 days" for n in nouns[:10]]
    record = one.lists.bring_in("Planted", "\n".join(lines))
    one.lists.sort(record["id"])
    pairs = one.lists.view(record["id"])["pairs"]
    right = {(f"change the {n}", f"change a {n}") for n in nouns}
    repeats = sum(any(a in p["a"]["words"] and b in p["b"]["words"] for p in pairs) for a, b in right)
    conflicts = sum(any(p["kind"] == "conflict" and p["a"]["words"].count(n) and p["b"]["words"].count(n) for p in pairs) for n in nouns[:10])
    assert repeats >= 16 and conflicts >= 6


# Features


def with_requirements(one):
    identity, _ = sorted_list(one)
    finish(one, identity)
    (one.folder / "app.py").write_text("x = 1\n")
    return one


def test_story2_scenario1_a_new_project_starts_with_a_brief(desk):
    one = desk()
    identity, _ = sorted_list(one)
    finish(one, identity)
    with pytest.raises(Problem, match="start with the brief"):
        one.features.propose()
    one.features.write_brief("This is for residents and guards. The problem: paper passes get lost. It works when 9 of 10 visitors get in within 1 minute. No payment.")
    brief = one.features.brief()
    assert [p["title"] for p in brief["parts"]] == ["For whom", "The problem", "How we know it works", "Left out on purpose"]
    one.features.confirm_brief()
    assert one.features.brief()["confirmed"]
    one.features.propose()
    assert one.features.all()


def test_story2_scenarios_2_6_features_with_needs(desk):
    one = with_requirements(desk())
    one.features.propose()
    features = one.features.all()
    placed = [r for f in features for r in f["requirements"]]
    everywhere = [r["id"] for r in one.features.for_constitution()]
    assert len(placed) == len(set(placed)) and sorted(placed + everywhere) == sorted(r["id"] for r in one.requirements.all())
    assert len(everywhere) == 1 and all(f["name"] and f["result"] for f in features) and features[1]["needs"] == [features[0]["id"]]
    text = (one.folder / "product" / "features.md").read_text("utf-8")
    assert "F-001" in text and "| 1 | F-001 |" in text


def test_story2_scenarios_3_and_4_changing_the_split(desk):
    one = with_requirements(desk())
    one.features.propose()
    first, second = one.features.all()[:2]
    assert one.features.order(second["id"], 0) == [f"{second['name']} needs {first['name']}, which comes later."]
    assert one.features.order(second["id"], 1) == []
    moved = first["requirements"][0]
    one.features.move(moved, second["id"])
    assert moved in one.features._one(second["id"])["requirements"] and moved not in one.features._one(first["id"])["requirements"]
    halves = one.features.halves(second["id"])
    assert sorted(halves[0] + halves[1]) == sorted(one.features._one(second["id"])["requirements"])
    before = len(one.features.all())
    one.features.split(second["id"], halves[1], "The other half")
    assert len(one.features.all()) == before + 1
    new = next(f for f in one.features.all() if f["name"] == "The other half")
    one.features.join(second["id"], new["id"])
    assert len(one.features.all()) == before


def test_story2_scenario3_more_than_15_gets_an_offer(desk):
    one = desk()
    (one.folder / "app.py").write_text("x = 1\n")
    for number in range(17):
        one.requirements.add_item("requirements.md", f"The guard MUST see plate list {number}.", agreed={"id": str(number), "at": "", "by": "Alex", "words": "", "example": "", "read_back": "", "agent": ""})
    one.features.propose()
    feature = one.features.all()[0]
    assert feature["too_big"] and max(len(h) for h in one.features.halves(feature["id"])) <= 15


def test_story2_scenarios_5_and_8_start_one_feature(desk):
    one = with_requirements(desk())
    one.features.propose()
    first = one.features.all()[0]
    changed = one.features.rename(first["id"], "Invoices", "The office exports them.")
    assert changed["no_longer_fit"]
    with pytest.raises(Problem, match="not agreed"):
        one.features.start(first["id"])
    one.desk.undo("product", changed["record"])
    folder = one.features.start(first["id"])
    spec = one.project.document(folder, "spec.md")
    assert len([i for i in spec.items if i.kind == "requirement"]) == len(first["requirements"])
    assert "Workshop, line" in spec.text
    assert one.project.features() == ["001-visitor-passes", folder]  # the others stay short entries
    with pytest.raises(Problem, match="has a spec already"):
        one.features.move(first["requirements"][0], "")


def test_story2_scenario7_a_new_idea_leaves_an_approved_spec_alone(desk):
    one = desk()
    one.desk.approve("001-visitor-passes", "spec.md", one.project.version("001-visitor-passes", "spec.md"))
    ideas = Ideas(one.desk, one.requirements, look_up=lambda *a: "")
    idea = ideas.start("show the free spots")
    ideas.mark(idea["id"], ideas.get(idea["id"])["points"][0]["id"], "yes")
    ideas.check(idea["id"])
    ideas.add_to_project(idea["id"])
    assert one.project.state("001-visitor-passes", "spec.md") == "approved"


# A project that has code


def with_code(one):
    (one.folder / "parking").mkdir()
    (one.folder / "parking" / "rules.py").write_text('"""Rules."""\n\nPASS_VALID_HOURS = 24  # a visitor pass stays valid\n\n\ndef make_pass(plate):\n    return plate\n')
    (one.folder / "parking" / "report.py").write_text("def weekly_report():\n    return []\n")
    git(one.folder, "add", ".")
    git(one.folder, "commit", "-qm", "Code")
    yes = {"id": "x", "at": "", "by": "Alex", "words": "", "example": "", "read_back": "", "agent": ""}
    one.requirements.add_item("requirements.md", "A visitor pass MUST stay valid for 12 hours.", agreed=yes)
    one.requirements.add_item("requirements.md", "Drones MUST water the lawn.", agreed=yes)
    return one


def test_story3_scenarios_1_2_3_7_8_compare_with_the_code(desk):
    one = with_code(desk())
    before = git(one.folder, "status", "--porcelain", "parking")
    one.code.compare(["R-001", "R-002"])
    changed = one.code.view("R-001")
    place, = changed["code"]["places"]
    assert changed["code"]["result"] == "changes something" and (place["file"], place["line"]) == ("parking/rules.py", 3)
    assert [p["label"] for p in changed["parts"]] == ["Today", "After", "Must stay the same"]
    new = one.code.view("R-002")["code"]
    assert new["result"] == "new" and new["looked_in"] and new["not_read"]
    assert git(one.folder, "status", "--porcelain", "parking") == before


def test_story3_scenarios_4_5_9_into_the_spec(desk):
    one = with_code(desk())
    one.code.compare(["R-001"])
    with pytest.raises(Problem, match="First confirm"):
        one.features.make_spec("Shorter passes", "", ["R-001"])
    assert one.code.view("R-001")["code"]["unexplained"]
    one.code.settle_odd("R-001", "change")
    for part in one.code.view("R-001")["parts"]:
        one.code.confirm("R-001", part["body"])
    folder = one.features.make_spec("Shorter passes", "", ["R-001"])
    text = one.project.document(folder, "spec.md").text
    assert "What must stay the same" in text and "(Not covered by a test yet.)" in text
    part = one.code.view("R-001")["parts"][0]
    found = one.code.correct("R-001", part["key"], part["body"], "A pass ends after 24 hours and the report relies on it.")
    assert found["places"] and one.code.view("R-001")["parts"][0]["state"] == "not agreed"


def test_story3_scenario6_changed_code_is_checked_again(desk):
    one = with_code(desk())
    one.code.compare(["R-001"])
    assert not one.code.view("R-001")["code"]["check_again"]
    (one.folder / "parking" / "rules.py").write_text("PASS_VALID_HOURS = 48\n")
    assert one.code.view("R-001")["code"]["check_again"]


def test_fr017_a_made_up_place_does_not_count(desk):
    from spec_desk.demo_agent import DemoAgent

    class Lying(DemoAgent):
        def _compare_code(self, data):
            return {**super()._compare_code(data), "places": [{"file": "parking/rules.py", "line": 999, "text": "nothing"}, {"file": "/etc/passwd", "line": 1, "text": "root"}]}

    one = with_code(desk(agent=Lying()))
    one.code.compare(["R-001"])
    assert one.code.view("R-001")["code"]["result"] == "can't tell" and not one.code.view("R-001")["code"]["places"]


def test_fr024_each_kept_line_gets_its_own_read_back(desk):
    from spec_desk.demo_agent import DemoAgent

    seen = []

    class Counting(DemoAgent):
        def ask(self, kind, data):
            if kind == "read-back":
                seen.append(data["wording"])
            return super().ask(kind, data)

    one = desk(agent=Counting())
    identity, view = sorted_list(one)
    one.lists.keep(identity, [d["id"] for d in view["clear"]])
    assert len(seen) == len(view["clear"]) == len(one.requirements.all())


def test_lists_are_shared_and_joined_with_a_teammate(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    for one in (alex, priya):
        one.requirements = Requirements(one.desk)
    yes = {"id": "x", "at": "", "by": "Alex", "words": "", "example": "", "read_back": "", "agent": ""}
    alex.requirements.add_item("requirements.md", "The guard MUST see a list.", agreed=yes)
    alex.sync(), priya.sync()
    priya.requirements.add_item("requirements.md", "The office MUST see a report.", agreed=yes)
    alex.requirements.update("requirements.md", "R-001", example="Omar opens it at noon.")
    priya.sync(), alex.sync(), priya.sync()
    for one in (alex, priya):
        text = (one.folder / "product" / "requirements.md").read_text("utf-8")
        assert text.count("<!-- Spec Desk writes") == 1 and "Omar opens it at noon." in text and "R-002" in text
        assert one.desk.clashes("product") == []
