"""Feature 002: a small team. Every test here has at least two people with their own clones."""

from __future__ import annotations

import random

import pytest
from conftest import CLEAR, PLAN, SPEC, git, write_project

from spec_desk import inbox
from spec_desk.merge import merge_text
from spec_desk.project import Problem

F = "001-visitor-passes"


def body(person, identity):
    return person.project.document(F, "spec.md").by_id(identity).body


def edit(person, identity, new):
    item = person.project.document(F, "spec.md").by_id(identity)
    return person.desk.edit(F, "spec.md", item.key, item.body, new)


def agree(person, record):
    now = person.project.record(F, record["id"])
    return person.desk.agree(F, record["id"], now["wording"], now["example"])


def mine(person, kind=""):
    return [e for e in inbox.entries(person.desk) if e["mine"] and (not kind or e["kind"] == kind)]


def test_story1_each_point_is_in_the_right_inbox(team):
    alex, priya, omar = team("Alex", "Priya", "Omar", spec=CLEAR)
    edit(priya, "FR-005", "A visitor pass MUST end quickly.")
    for one in (priya, alex, omar):
        one.sync()
    assert [e["kind"] for e in mine(priya)] == ["edit"]
    assert not mine(alex, "edit") and not mine(omar)
    waiting = [e for e in inbox.entries(alex.desk) if not e["mine"]]
    assert waiting[0]["who"] == ["Priya"]  # scenario 4: with a name


def test_story1_scenario2_unclear_wording_goes_to_its_writer(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    record = edit(priya, "FR-005", "A visitor pass MUST end quickly.")
    now = priya.project.record(F, record["id"])
    now["state"] = "agreed"  # as if they had agreed to it in spite of the question
    now["agreements"] = [{"id": "x", "at": "", "by": "Priya", "words": now["words"], "example": "", "read_back": "", "agent": ""}]
    priya.project.save(F, now)
    for one in (priya, alex):
        one.sync()
    assert mine(priya, "questions") and not mine(alex, "questions")


def test_story2_scenarios_1_and_2_somebody_else_says_yes(team):
    alex, priya, omar = team("Alex", "Priya", "Omar", spec=CLEAR)
    alex.desk.ask_for_approval(F, "spec.md")
    for one in (alex, priya, omar):
        one.sync()
    assert alex.desk.may_approve(F, "spec.md") == (False, "You asked, so somebody else has to say yes.")
    with pytest.raises(Problem):
        alex.desk.approve(F, "spec.md", alex.project.version(F, "spec.md"))
    assert mine(priya, "request") and mine(omar, "request") and not mine(alex, "request")
    priya.desk.approve(F, "spec.md", priya.project.version(F, "spec.md"))
    for one in (priya, alex, omar):
        one.sync()
    assert alex.project.state(F, "spec.md") == omar.project.state(F, "spec.md") == "approved"
    assert not mine(omar, "request")
    row = alex.project.approvals(F)[0]
    assert (row.asked_by, row.approved_by) == ("Alex", "Priya")


def test_nobody_approves_without_a_request(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    with pytest.raises(Problem, match="Nobody has asked"):
        priya.desk.approve(F, "spec.md", priya.project.version(F, "spec.md"))


def test_story2_scenario3_the_next_request_shows_only_what_changed(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    alex.desk.ask_for_approval(F, "spec.md")
    alex.sync(), priya.sync()
    priya.desk.approve(F, "spec.md", priya.project.version(F, "spec.md"))
    priya.sync(), alex.sync()
    agree(alex, edit(alex, "FR-005", "A visitor pass MUST stay valid for 24 hours."))
    alex.sync()
    assert alex.project.state(F, "spec.md") == "changed since approval"
    alex.desk.ask_for_approval(F, "spec.md")
    alex.sync(), priya.sync()
    shown = priya.desk.to_read_before(F, "spec.md")
    assert not shown["first_time"]
    assert [(c["id"], c["old"][-9:], c["new"][-9:]) for c in shown["changed"]] == [("FR-005", "12 hours.", "24 hours.")]


def test_story2_scenario4_one_person_approves_alone(person):
    one = person(spec=CLEAR)
    one.desk.approve(F, "spec.md", one.project.version(F, "spec.md"))
    assert one.project.state(F, "spec.md") == "approved"


def test_a_change_of_words_ends_the_request(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    alex.desk.ask_for_approval(F, "spec.md")
    alex.sync(), priya.sync()
    edit(priya, "FR-005", "A visitor pass MUST stay valid for 24 hours.")
    priya.sync(), alex.sync()
    assert alex.desk.request_of(F, "spec.md") is None


def test_edge_case_a_request_can_be_taken_back(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    alex.desk.ask_for_approval(F, "spec.md")
    alex.sync(), priya.sync()
    with pytest.raises(Problem):
        priya.desk.take_back(F, "spec.md")
    alex.desk.take_back(F, "spec.md")
    alex.sync(), priya.sync()
    assert not mine(priya, "request")


def test_story3_scenario1_a_teammate_sees_a_change_with_its_writer(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    edit(alex, "FR-005", "A visitor pass MUST stay valid for 24 hours.")
    alex.sync(), priya.sync()
    item = priya.project.document(F, "spec.md").by_id("FR-005")
    assert item.body.endswith("24 hours.")
    assert priya.project.writer(F, "spec.md", item) == "Alex"


def test_story3_scenario2_different_lines_are_joined(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    edit(alex, "FR-004", "Guards MUST be able to look up a plate and see one answer within 2 seconds: valid, expired or not found.")
    edit(priya, "FR-005", "A visitor pass MUST stay valid for 24 hours.")  # the line right below
    alex.sync(), priya.sync(), alex.sync()
    for one in (alex, priya):
        assert "2 seconds" in body(one, "FR-004") and "24 hours" in body(one, "FR-005")
        assert one.desk.clashes(F) == []


def test_story3_scenario3_two_versions_of_one_line(team):
    alex, priya, omar = team("Alex", "Priya", "Omar", spec=CLEAR)
    edit(priya, "FR-005", "A visitor pass MUST stay valid for 24 hours.")
    edit(omar, "FR-005", "A visitor pass MUST stay valid for 48 hours.")
    priya.sync(), omar.sync(), alex.sync(), priya.sync()
    for one in (alex, priya, omar):
        clash, = one.desk.clashes(F)
        assert body(one, "FR-005").endswith("12 hours.")  # the last agreed words stay until somebody chooses
        assert {(v["by"], v["text"][-9:]) for v in clash["versions"]} == {("Priya", "24 hours."), ("Omar", "48 hours.")}
    assert mine(alex, "clash") and not mine(priya, "clash")  # Alex started the feature
    assert any(b["kind"] == "clash" for b in alex.desk.in_the_way(F, "spec.md"))
    index = next(i for i, v in enumerate(clash["versions"]) if v["by"] == "Omar")
    alex.desk.choose(F, clash["id"], index)
    alex.sync(), priya.sync(), omar.sync()
    for one in (alex, priya, omar):
        assert one.desk.clashes(F) == [] and body(one, "FR-005").endswith("48 hours.")


def test_story3_scenario4_work_goes_on_without_a_network(team, tmp_path):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    server = tmp_path / "server.git"
    server.rename(tmp_path / "gone")
    edit(alex, "FR-005", "A visitor pass MUST stay valid for 24 hours.")
    status = alex.sync()
    assert status.state == "waiting" and "saved here" in status.message
    (tmp_path / "gone").rename(server)
    assert alex.sync().state == "shared"
    priya.sync()
    assert body(priya, "FR-005").endswith("24 hours.")


def test_story4_scenario1_a_question_to_a_teammate(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    record = edit(alex, "FR-005", "A visitor pass MUST end quickly.")
    alex.desk.ask_teammate(F, record["id"], "Priya", "How long do guests stay?")
    alex.sync(), priya.sync()
    assert mine(priya, "team question") and not mine(alex, "edit")
    with pytest.raises(Problem, match="waits for an answer"):
        agree(alex, record)
    priya.desk.say(F, record["id"], "within 1 working day")
    priya.sync(), alex.sync()
    now = alex.project.record(F, record["id"])
    assert now["question_to"] == "" and not mine(priya, "team question")
    assert {m["who"] for m in now["messages"]} >= {"Alex", "Priya"}  # scenario 3: names


def test_story4_scenario2_a_teammate_reads_it_differently(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    agree(alex, edit(alex, "FR-005", "A visitor pass MUST stay valid for 24 hours."))
    alex.sync(), priya.sync()
    priya.desk.read_differently(F, "spec.md", "fr-005", "I think it ends at midnight")
    priya.sync(), alex.sync()
    assert mine(alex, "edit") and not mine(priya, "edit")
    assert any("midnight" in m["text"] for m in alex.project.record(F, "spec-fr-005")["messages"])


def test_two_people_talk_about_one_line_at_once(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    record = edit(alex, "FR-005", "A visitor pass MUST end quickly.")
    alex.sync(), priya.sync()
    alex.desk.say(F, record["id"], "within 1 minute")
    priya.desk.say(F, record["id"], "I would say 5 seconds")
    alex.sync(), priya.sync(), alex.sync()
    texts = [m["text"] for m in alex.project.record(F, record["id"])["messages"]]
    assert "within 1 minute" in texts and "I would say 5 seconds" in texts
    assert texts == [m["text"] for m in priya.project.record(F, record["id"])["messages"]]


# The person's own work in Git


def test_unfinished_code_is_never_touched(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    git(alex.folder, "switch", "-qc", "my-work")
    (alex.folder / "code.py").write_text("half = 'done'\n")
    (alex.folder / "staged.py").write_text("x = 1\n")
    git(alex.folder, "add", "staged.py")
    head, index = git(alex.folder, "rev-parse", "HEAD"), git(alex.folder, "diff", "--cached")
    alex.project.share.go_on_with_branch()
    edit(alex, "FR-005", "A visitor pass MUST stay valid for 24 hours.")
    alex.sync(), priya.sync()
    assert git(alex.folder, "rev-parse", "HEAD") == head and git(alex.folder, "diff", "--cached") == index
    assert git(alex.folder, "branch", "--show-current").strip() == "my-work"
    shared = git(priya.folder, "ls-tree", "-r", "--name-only", "origin/spec-desk")
    assert "code.py" not in shared and "staged.py" not in shared
    assert "my-work" not in git(priya.folder, "ls-remote", "origin")
    assert "branch" in git(alex.folder, "branch") or "spec-desk" not in git(alex.folder, "branch")


def test_an_own_commit_is_not_published_with_the_specs(team):
    alex, _ = team("Alex", "Priya", spec=CLEAR)
    (alex.folder / "secret.py").write_text("x = 1\n")
    git(alex.folder, "add", "secret.py")
    git(alex.folder, "commit", "-qm", "Not pushed yet")
    edit(alex, "FR-005", "A visitor pass MUST stay valid for 24 hours.")
    alex.sync()
    assert "Not pushed yet" not in git(alex.folder, "log", "--format=%s", "origin/spec-desk")


def test_another_branch_pauses_sharing(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    edit(alex, "FR-005", "A visitor pass MUST stay valid for 24 hours.")
    alex.sync(), priya.sync()
    git(alex.folder, "stash", "-q")
    git(alex.folder, "switch", "-qc", "other")
    (alex.folder / "specs" / F / "spec.md").write_text(CLEAR, "utf-8")
    assert alex.sync().state == "paused"
    priya.sync()
    assert body(priya, "FR-005").endswith("24 hours.")  # nothing was taken back
    assert alex.project.share.go_on_with_branch().state == "shared"
    alex.project.forget()
    assert body(alex, "FR-005").endswith("24 hours.")


def test_a_new_teammate_with_an_older_folder_changes_nothing(team, tmp_path):
    from conftest import Person

    alex, _ = team("Alex", "Priya", spec=CLEAR)
    edit(alex, "FR-005", "A visitor pass MUST stay valid for 24 hours.")
    alex.sync()
    folder = tmp_path / "omar"
    git(tmp_path, "clone", "-q", str(tmp_path / "server.git"), str(folder))  # main still has 12 hours
    omar = Person("Omar", folder, tmp_path / "home-omar")
    omar.sync(), alex.sync()
    assert body(omar, "FR-005").endswith("24 hours.") and body(alex, "FR-005").endswith("24 hours.")
    omar.store.close()


def test_windows_line_endings_do_not_look_like_changes(team):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    path = priya.folder / "specs" / F / "spec.md"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    edit(alex, "FR-005", "A visitor pass MUST stay valid for 24 hours.")
    alex.sync(), priya.sync()
    data = path.read_bytes()
    assert b"24 hours.\r\n" in data and b"\r\r\n" not in data and data.count(b"\n") == data.count(b"\r\n")
    assert priya.project.people.writers(f"specs/{F}/spec.md")[0] == "Alex"


def test_a_read_only_person_can_read_and_not_approve(team, monkeypatch):
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    alex.desk.ask_for_approval(F, "spec.md")
    alex.sync(), priya.sync()
    monkeypatch.setattr(priya.project.people, "about", lambda: {"count": 2, "can_write": False})
    with pytest.raises(Problem, match="does not let you write"):
        priya.desk.approve(F, "spec.md", priya.project.version(F, "spec.md"))
    assert body(priya, "FR-005")


def test_two_projects_do_not_mix(person):
    alex = person(spec=CLEAR)
    write_project(alex.folder, CLEAR, feature="002-other")
    alex.desk.approve(F, "spec.md", alex.project.version(F, "spec.md"))
    assert alex.project.state("002-other", "spec.md") == "not approved"


@pytest.mark.parametrize("base, one, two, result, clashes", [
    ("a\nb\nc", "a\nB\nc", "a\nb\nC", "a\nB\nC", 0),
    ("a\nb\nc", "x\na\nb\nc", "a\nb\nc\ny", "x\na\nb\nc\ny", 0),
    ("a\nb\nc", "a\nB\nc", "a\nB\nc", "a\nB\nc", 0),
    ("a\nb\nc", "a\nB\nc", "a\nX\nc", "a\nb\nc", 1),
    ("a\nb\nc", "a\nc", "a\nX\nc", "a\nb\nc", 1),
    ("a\nc", "a\nb1\nc", "a\nb2\nc", "a\nb1\nb2\nc", 0),
    ("a\nb", "a", "a\nb\nc", "a\nc", 0),
])
def test_joining_lines(base, one, two, result, clashes):
    merged, found = merge_text(base, one, two)
    assert merged == result and len(found) == clashes


def test_sc003_random_changes_lose_no_words():
    """Two people change the same text 300 times. Every new line is in the result or in a clash."""
    for seed in range(300):
        rng = random.Random(seed)
        base = [f"line {n}" for n in range(12)]

        def change(who):
            lines = list(base)
            for n in range(rng.randint(1, 4)):
                at = rng.randrange(len(lines))
                what = rng.choice(["change", "add", "remove"])
                if what == "change":
                    lines[at] = f"{who} changed {seed}-{n}"
                elif what == "add":
                    lines.insert(at, f"{who} added {seed}-{n}")
                elif len(lines) > 2:
                    del lines[at]
            return lines

        one, two = change("one"), change("two")
        merged, clashes = merge_text("\n".join(base), "\n".join(one), "\n".join(two))
        kept = set(merged.split("\n")) | {line for c in clashes for line in c.ours + c.theirs}
        new = {line for line in one + two if line not in base}
        assert new <= kept, seed


@pytest.mark.parametrize("seed", range(4))
def test_sc003_real_clones_lose_no_words(team, seed):
    """Two people edit one spec in turns that overlap, through real Git."""
    alex, priya = team("Alex", "Priya", spec=CLEAR)
    rng, written = random.Random(seed), []
    for turn in range(5):
        for one in (alex, priya):
            identity = rng.choice(["FR-001", "FR-003", "FR-004", "FR-005", "SC-001"])
            text = f"{one.name} wrote this in turn {turn}: the pass MUST end after {rng.randint(1, 99)} minutes."
            edit(one, identity, text)
            written.append(text)
        rng.choice([alex, priya]).sync()
    for _ in range(3):
        alex.sync(), priya.sync()
    assert alex.project.document(F, "spec.md").text == priya.project.document(F, "spec.md").text
    everything = "\n".join([alex.project.document(F, "spec.md").text] + [str(r) for r in alex.project.records(F)])
    assert all(text in everything for text in written)
