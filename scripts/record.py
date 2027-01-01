"""Take the pictures of the README and record the film from the running app, with the made-up team of the demo.

    uv run --group browser python scripts/record.py media-out

It writes PNG pictures, and for the film one JPEG for each change on the screen with the time it was shown.
scripts/film.py puts those together with the captions.
"""

from __future__ import annotations

import base64
import json
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from spec_desk.demo import Demo  # noqa: E402

WIDE, HIGH = 1280, 760
POINTER = """() => {
  const dot = document.createElement('div'); dot.id = 'film-pointer'; dot.setAttribute('aria-hidden', 'true');
  Object.assign(dot.style, { position: 'fixed', left: '0', top: '0', width: '26px', height: '26px', margin: '-13px 0 0 -13px', borderRadius: '50%', background: 'rgba(200,55,30,.35)',
    border: '2px solid #c8371e', zIndex: '99', pointerEvents: 'none', transform: 'translate(640px, 380px)', transition: 'transform .45s cubic-bezier(.3,.7,.3,1)' });
  document.documentElement.append(dot);
}"""


class Film:
    """Frames of a page whenever it changes, and captions with the time they start."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.frames: list[dict] = []
        self.captions: list[dict] = []
        self.started = time.time()
        self.session = None

    def watch(self, page) -> None:
        if self.session:
            self.session.send("Page.stopScreencast")
        self.session = page.context.new_cdp_session(page)
        self.session.on("Page.screencastFrame", self._frame)
        self.session.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": WIDE, "maxHeight": HIGH})

    def _frame(self, event) -> None:
        name = f"{len(self.frames):05}.jpg"
        (self.folder / name).write_bytes(base64.b64decode(event["data"]))
        self.frames.append({"file": name, "at": round(time.time() - self.started, 3)})
        event_session = self.session
        try:
            event_session.send("Page.screencastFrameAck", {"sessionId": event["sessionId"]})
        except Exception:  # the page was switched while this frame was on its way
            pass

    def say(self, text: str) -> None:
        self.captions.append({"text": text, "at": round(time.time() - self.started, 3)})

    def end(self) -> None:
        (self.folder / "film.json").write_text(json.dumps({"frames": self.frames, "captions": self.captions, "end": round(time.time() - self.started, 3)}, indent=1), "utf-8")


class Hand:
    """Move, press and type at a speed that a person can follow."""

    def __init__(self, page):
        self.page = page

    def rest(self, seconds: float) -> None:
        self.page.wait_for_timeout(seconds * 1000)

    def point(self, target) -> None:
        for left in (2, 1, 0):
            try:  # the page draws itself again after each step, and the button can be a new one then
                target.scroll_into_view_if_needed(timeout=4000)
                break
            except Error:
                if not left:
                    raise
                self.rest(0.4)
        box = target.bounding_box()
        x, y = box["x"] + min(box["width"] / 2, 260), box["y"] + box["height"] / 2
        self.page.evaluate("([x, y]) => { document.getElementById('film-pointer').style.transform = `translate(${x}px, ${y}px)` }", [x, y])
        self.rest(0.6)

    def press(self, name, rest: float = 1.2, scope: str = "#main") -> None:
        self.click(self.page.locator(scope).get_by_role("button", name=name, exact=isinstance(name, str)).first, rest)

    def click(self, target, rest: float = 1.2) -> None:
        self.point(target)
        target.click()
        self.rest(rest)

    def menu(self, name: str, rest: float = 1.4) -> None:
        self.click(self.page.locator("nav a", has_text=name).first, rest)

    def type(self, target, text: str) -> None:
        self.point(target)
        target.click()
        target.fill("")
        target.press_sequentially(text, delay=24)
        self.rest(0.5)


def person(browser, demo: Demo, name: str, scale: float = 1, dark: bool = False, wide: int = WIDE, high: int = HIGH):
    context = browser.new_context(viewport={"width": wide, "height": high}, device_scale_factor=scale, color_scheme="dark" if dark else "light", locale="en-US", timezone_id="America/Los_Angeles")
    page = context.new_page()
    page.set_default_timeout(15_000)
    page.goto(demo.servers[name].start_link())
    page.locator("#main h1").wait_for()
    return page


IDEA = "delivery drivers circle the block because nobody knows what is free. show the free spots somehow. the garden should be able to close one. keep it quick."


def film(browser, demo: Demo, folder: Path) -> None:
    reel = Film(folder)
    page = person(browser, demo, "Alex")
    page.evaluate(POINTER)
    hand = Hand(page)
    reel.watch(page)
    reel.say("The real app with made-up data. Jira and the agent are stand-ins")
    hand.rest(2.6)
    reel.say("Your inbox fills itself: everything that waits on you, from all projects")
    hand.rest(3.6)

    reel.say("Unclear words are marked, with two ways to build them")
    hand.click(page.get_by_text("Settle 3 unclear requirements"), 2.6)
    hand.point(page.locator(".preview"))
    hand.rest(1.6)
    reel.say("One question at a time. You see the change before you save it")
    for _ in range(3):
        hand.press("Save this answer", 1.5)
    hand.rest(0.8)

    reel.say("Two people changed one line at the same time. Nothing is lost")
    hand.menu("Inbox", 1)
    hand.click(page.get_by_text("Choose between two versions of a line"), 1.8)
    hand.press("Take Omar's version", 1.8)

    reel.say("Change a line in any words, and the agent says what it would build")
    row = page.locator(".item.requirement", has_text="FR-001")
    hand.click(row.get_by_role("button", name="Change FR-001"), 0.6)
    box = row.get_by_role("textbox").first
    hand.type(box, "Residents MUST be able to make a visitor pass with a plate number and a date, up to 30 days ahead.")
    hand.press("Save and talk it through", 3)
    reel.say("A new session reads only the agreed words. The line counts when both match")
    hand.press("I agree to these exact words", 3.4)

    reel.say("A rough idea becomes clear points in a conversation")
    hand.menu("New idea", 0.8)
    hand.type(page.get_by_label("Your idea"), IDEA)
    hand.press("Talk it through", 2.6)
    reel.say("It asks when a word does not fit: garden, or guard?")
    hand.press("Yes, guard", 2)
    for _ in range(3):
        hand.press("Yes, that is it", 0.8)
    hand.press("Let a new session read them back", 2)

    reel.say("An agent can suggest a change. Only a person can take it")
    hand.menu("Inbox", 1)
    suggestion = page.get_by_text("Look at a suggestion for FR-006")
    if suggestion.count():
        hand.click(suggestion, 1)
        hand.press("Accept", 1.6)
    reel.say("One click asks the team for a yes")
    hand.menu("Approve", 1.6)
    hand.press("Ask for approval", 1.8)
    passes, garden = demo.apis["Alex"].store.projects()
    demo.apis["Alex"].sync(passes)
    demo.apis["Priya"].sync(demo.apis["Priya"].store.projects()[0])

    other = person(browser, demo, "Priya")
    other.evaluate(POINTER)
    second = Hand(other)
    reel.watch(other)
    reel.say("Priya has a page and an inbox too. One yes from a teammate is enough")
    second.rest(2)
    second.click(other.get_by_text("Read and approve the spec of Visitor parking passes").first, 2)
    second.press("Approve these exact words", 2.6)
    demo.apis["Priya"].sync(demo.apis["Priya"].store.projects()[0])
    demo.apis["Alex"].sync(passes)

    reel.say("Approved words go to Jira, after you have seen each one")
    page.bring_to_front()
    reel.watch(page)
    hand.menu("Jira", 1.4)
    hand.type(page.get_by_label("The Jira project for new items"), "PARK")
    hand.press("Show what would be sent", 2.4)
    hand.press("Write it to Jira", 2.6)
    reel.say("Spec Desk: read, clarify and approve specs as a small team")
    hand.rest(2.5)
    reel.end()


def pictures(browser, demo: Demo, folder: Path) -> None:
    """Still pictures, each one of a real state of the app."""
    page = person(browser, demo, "Alex", scale=2)
    hand = Hand(page)

    def shot(name: str, top: bool = True) -> None:
        if top:
            page.evaluate("scrollTo(0, 0)")
        page.evaluate("document.activeElement?.blur()")
        page.mouse.move(2, 2)
        hand.rest(0.5)
        page.screenshot(path=folder / f"{name}.png")

    def press(name) -> None:
        page.locator("#main").get_by_role("button", name=name, exact=isinstance(name, str)).first.click()
        hand.rest(1)

    def menu(name: str) -> None:
        page.locator("nav a", has_text=name).first.click()
        hand.rest(1)

    shot("inbox")
    menu("Read and edit")
    page.locator(".item.requirement", has_text="FR-002").evaluate("e => e.scrollIntoView({ block: 'start' })")
    page.evaluate("scrollBy(0, -90)")
    shot("read", top=False)
    menu("Questions")
    shot("questions")
    menu("Read and edit")
    shot("clash")
    menu("New idea")
    page.get_by_label("Your idea").fill(IDEA)
    press("Talk it through")
    hand.rest(1)
    shot("idea")
    menu("Long list")
    page.get_by_label("A name for this list").fill("Residents' meeting")
    page.get_by_label("The lines").fill((demo.clone("Alex", "parking-app") / "wishes.txt").read_text("utf-8"))
    press("Bring it in")
    hand.rest(4)
    shot("list")
    press("Join them as line 2")
    press("Line 4 counts") if page.get_by_role("button", name="Line 4 counts").count() else None
    page.get_by_role("button", name="Yes to these").first.click()
    hand.rest(2)
    menu("Features")
    if page.get_by_role("button", name="into features").count():
        page.get_by_role("button", name="into features").first.click()
        hand.rest(2)
    hand.rest(3)
    shot("features")
    menu("Word list")
    shot("words")
    menu("Team")
    shot("team")
    menu("Inbox")
    page.get_by_text("Read and approve the spec of Watering reminders").click()
    hand.rest(1)
    shot("approve")
    press("Approve these exact words")
    menu("Jira")
    page.get_by_label("Project", exact=True).select_option(label="garden-app")
    hand.rest(1)
    page.get_by_label("The Jira project for new items").fill("PARK")
    press("Show what would be sent")
    page.get_by_role("button", name="Write it to Jira").scroll_into_view_if_needed()
    shot("jira")
    menu("History")
    shot("history")
    menu("Read and edit")
    page.get_by_label("Project", exact=True).select_option(label="parking-app")
    hand.rest(1)
    row = page.locator(".item.requirement", has_text="FR-001")
    row.get_by_role("button", name="Change FR-001").click()
    row.get_by_role("textbox").first.fill("Residents MUST be able to make a visitor pass with a plate number and a date, up to 30 days ahead.")
    press("Save and talk it through")
    hand.rest(1)
    page.locator(".item.open").evaluate("e => e.scrollIntoView({ block: 'center' })")
    shot("conversation", top=False)
    press("I agree to these exact words")
    hand.rest(2)
    page.locator(".item.open").evaluate("e => e.scrollIntoView({ block: 'center' })")
    shot("read-back", top=False)

    dark = person(browser, demo, "Alex", scale=2, dark=True)
    dark.wait_for_timeout(600)
    dark.screenshot(path=folder / "inbox-dark.png")
    phone = person(browser, demo, "Alex", scale=2, wide=390, high=800)
    phone.wait_for_timeout(600)
    phone.screenshot(path=folder / "narrow.png")


def main() -> int:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "media-out").resolve()
    target.mkdir(parents=True, exist_ok=True)
    failed = 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for job in (film, pictures):
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
                demo = Demo(Path(place), 0)
                demo.serve()
                try:
                    job(browser, demo, target / "film" if job is film else target)
                except Exception as error:
                    failed = 1
                    print(f"{job.__name__}: {error}", file=sys.stderr)
                    for number, context in enumerate(browser.contexts):
                        for page in context.pages:
                            page.screenshot(path=target / f"stopped-{job.__name__}-{number}.png")
                finally:
                    for context in browser.contexts:
                        context.close()
                    demo.close()
        browser.close()
    return failed


if __name__ == "__main__":
    raise SystemExit(main())
