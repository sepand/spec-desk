"""The stories of the six specs, played on the real page by two people. Jira and the agent are stand-ins."""

import re

import pytest

from spec_desk.demo import Demo

pytestmark = pytest.mark.browser
VIEWS = ["inbox", "read", "questions", "approve", "history", "idea", "list", "features", "jira", "agents", "words", "team"]


@pytest.fixture(scope="session")
def chromium():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


class Person:
    """One person in front of their own page."""

    def __init__(self, browser, demo, name, **options):
        self.name, self.demo = name, demo
        self.context = browser.new_context(viewport={"width": 1280, "height": 860}, locale="en-US", timezone_id="America/Los_Angeles", **options)
        self.page = self.context.new_page()
        self.page.set_default_timeout(15_000)
        self.troubles: list[str] = []
        self.page.on("pageerror", lambda error: self.troubles.append(str(error)))
        self.page.on("console", lambda message: self.troubles.append(message.text) if message.type == "error" else None)
        self.page.goto(demo.servers[name].start_link())
        self.page.locator("#main h1").wait_for()

    def go(self, view):
        """Use the menu on the left."""
        self.page.locator("nav a", has_text=view).first.click()
        self.page.locator("nav a[aria-current]", has_text=view).wait_for()

    def choose_project(self, name):
        self.page.get_by_label("Project", exact=True).select_option(label=name)

    def press(self, name, exact=True):
        self.page.locator("#main, #dialog[open]").get_by_role("button", name=name, exact=exact).first.click()

    def sees(self, text):
        self.page.locator("body").get_by_text(text).first.wait_for()


@pytest.fixture
def world(chromium, tmp_path):
    """Open the page for a person with world("Alex"). Any error in the browser fails the test."""
    demo = Demo(tmp_path / "demo", 0, look_up=lambda words, article, phrase: "https://en.wikipedia.org/wiki/" + article.replace(" ", "_"))
    demo.serve()
    people = {}

    def person(name, **options):
        if name not in people:
            people[name] = Person(chromium, demo, name, **options)
        return people[name]

    yield person
    troubles = {name: one.troubles for name, one in people.items() if one.troubles}
    for one in people.values():
        one.context.close()
    demo.close()
    assert not troubles


def test_001_unclear_words_are_settled_one_question_at_a_time(world):
    alex = world("Alex")
    alex.go("Questions")
    alex.sees("FR-002")
    alex.sees("This is what changes")
    alex.press("Save this answer")
    alex.sees("FR-002: Within 5 seconds")
    alex.sees("FR-003")
    alex.press("Save this answer")
    alex.sees("FR-003: 2 at a time")
    alex.press("Save this answer")
    alex.sees("Nothing is unclear any more")
    spec = (alex.demo.clone("Alex", "parking-app") / "specs/001-visitor-passes/spec.md").read_text("utf-8")
    assert "Passes MUST be issued within 5 seconds when a resident enters a plate number." in spec
    assert "MUST notify the resident." in spec and "## Clarifications" in spec


def test_001_an_edit_is_a_conversation_until_both_mean_the_same(world):
    alex = world("Alex")
    alex.go("Read and edit")
    row = alex.page.locator(".item.requirement", has_text="FR-001")
    row.get_by_role("button", name="Change FR-001").click()
    row.get_by_role("textbox").first.fill("Residents MUST be able to make a visitor pass quickly.")
    alex.sees("can be read in two ways")
    row.get_by_role("textbox").first.fill("Residents MUST be able to make a visitor pass with a plate number and a date, up to 30 days ahead.")
    alex.press("Save and talk it through")
    alex.sees("What is different:")
    alex.press("I agree to these exact words")
    alex.sees("in a new session that saw only the agreed words")
    alex.page.locator(".agree h3", has_text="Agreed").wait_for()


def test_002_two_people_ask_and_approve(world):
    alex, priya = world("Alex"), world("Priya")
    alex.page.get_by_text("Read and approve the spec of Watering reminders").click()
    alex.press("Approve these exact words")
    alex.sees("The spec is approved")
    alex.demo.apis["Alex"].sync(alex.demo.apis["Alex"].store.projects()[1])
    priya.demo.apis["Priya"].sync(priya.demo.apis["Priya"].store.projects()[1])
    priya.go("Approve")
    priya.choose_project("garden-app")
    priya.sees("Alex said yes to version")


def test_002_a_line_with_two_versions_waits_for_a_choice(world):
    alex = world("Alex")
    alex.page.get_by_text("Choose between two versions of a line").click()
    alex.sees("Two versions of one line")
    alex.press("Take Omar's version")
    alex.sees("within 2 seconds")
    alex.page.get_by_text("Two versions of one line").wait_for(state="detached")


def test_003_a_rough_idea_becomes_agreed_requirements(world):
    alex = world("Alex")
    alex.go("New idea")
    alex.page.get_by_label("Your idea").fill("delivery drivers circle the block because nobody knows what is free. show the free spots somehow. the garden should be able to close one. keep it quick.")
    alex.press("Talk it through")
    alex.press("Yes, guard")
    alex.sees("Good.")
    for done in range(3):
        alex.press("Yes, that is it")
        alex.sees(f"{done + 1} of 3 points agreed")
    alex.press("Let a new session read them back")
    alex.press("Add 3 points to the project")
    alex.sees("From requirements to features")
    alex.sees("The guard MUST be able to close a visitor spot.")


def test_004_a_suggestion_of_an_agent_waits_for_a_person(world):
    alex = world("Alex")
    alex.page.get_by_text("Look at a suggestion for FR-006").click()
    alex.sees("Claude Code of Priya")
    alex.press("Accept")
    alex.sees("and MUST show its end time to the resident")


def test_005_a_long_list_keeps_every_line(world):
    alex = world("Alex")
    alex.go("Long list")
    alex.page.get_by_label("A name for this list").fill("Residents' meeting")
    alex.page.get_by_label("The lines").fill((alex.demo.clone("Alex", "parking-app") / "wishes.txt").read_text("utf-8"))
    alex.press("Bring it in")
    alex.sees("17 lines, and each one is in one place")
    alex.sees("Cannot both be true")
    alex.press("Join them as line 2")
    alex.sees("1 pair to look at")
    alex.press(re.compile("^Yes to these"), exact=False)
    alex.page.get_by_role("button", name=re.compile("^Yes to these")).wait_for(state="detached")
    alex.go("Features")
    alex.sees("The office MUST get a monthly report of passes for each home.")


def test_006_approved_words_go_to_jira_after_a_look(world):
    alex = world("Alex")
    alex.page.get_by_text("Read and approve the spec of Watering reminders").click()
    alex.press("Approve these exact words")
    alex.sees("The spec is approved")
    alex.go("Jira")
    alex.sees("Jira and the approved spec")
    alex.choose_project("garden-app")
    alex.page.get_by_label("The Jira project for new items").fill("PARK")
    alex.press("Show what would be sent")
    alex.sees("This would be written")
    assert not alex.demo.jira.writes()
    alex.press("Write it to Jira")
    alex.sees("Linked items")
    assert alex.demo.jira.writes()


@pytest.mark.parametrize("width, height", [(1280, 860), (390, 800)])
def test_every_screen_fits_and_has_names_for_its_controls(world, width, height):
    alex = world("Alex")
    alex.page.set_viewport_size({"width": width, "height": height})
    for view in VIEWS:
        alex.page.evaluate("view => { location.hash = '#/' + view }", view)
        alex.page.wait_for_timeout(500)
        alex.page.locator("#main h1").wait_for()
        assert alex.page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{view} is wider than {width}"
        nameless = alex.page.evaluate("""() => [...document.querySelectorAll('button, a[href], input, select, textarea')].filter((e) => e.offsetParent &&
            !(e.textContent.trim() || e.getAttribute('aria-label') || e.labels?.length || e.title)).map((e) => e.outerHTML.slice(0, 120))""")
        assert not nameless, f"{view}: {nameless}"


def test_the_keyboard_is_enough(world):
    alex = world("Alex")
    alex.page.keyboard.press("Tab")
    assert alex.page.evaluate("document.activeElement.className") == "skip"
    alex.page.keyboard.press("Enter")
    alex.page.locator("#main a").first.focus()
    alex.page.keyboard.press("Enter")
    alex.page.wait_for_timeout(300)
    assert "#/" in alex.page.url
