"""The demo: a made-up team with two projects, two people who each have their own page, and a stand-in for Jira.

Everything lives in one folder. It uses the real app, real Git and a shared repository in that folder. Only the
agent and Jira are stand-ins.
"""

from __future__ import annotations

import subprocess
import tempfile
import threading
import webbrowser
from importlib import resources
from pathlib import Path

from .api import Api
from .demo_agent import DemoAgent
from .desk import Desk, at_once
from .fake_jira import FakeJira, bullets, paragraph
from .git import Git
from .project import Project
from .server import Server, listen
from .store import Store
from .suggest import suggest

PASSES, WATER = "001-visitor-passes", "001-watering-reminders"
TOKEN = "demo-token"


class MemoryKeys:
    """A key store that forgets everything when the demo ends."""

    def __init__(self):
        self._kept: dict[str, str] = {}

    def get(self, name: str) -> str:
        return self._kept.get(name, "")

    def put(self, name: str, token: str) -> None:
        self._kept[name] = token

    def drop(self, name: str) -> None:
        self._kept.pop(name, None)


def _git(folder: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=folder, check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _clone(server: Path, folder: Path, name: str) -> None:
    folder.parent.mkdir(parents=True, exist_ok=True)
    _git(folder.parent, "clone", "-q", str(server), str(folder))
    for key, value in (("user.name", name), ("user.email", f"{name.lower()}@example.com"), ("core.autocrlf", "false"), ("commit.gpgsign", "false")):
        _git(folder, "config", key, value)


def _copy(source, target: Path) -> None:
    for entry in source.iterdir():
        if entry.is_dir():
            _copy(entry, target / entry.name)
        else:
            (target / entry.name).parent.mkdir(parents=True, exist_ok=True)
            (target / entry.name).write_bytes(entry.read_bytes().replace(b"\r\n", b"\n"))


class Demo:
    """Alex and Priya each have a page. Omar is on the team too, and a coding agent has made a suggestion."""

    def __init__(self, folder: Path, port: int = 7788, look_up=None):
        self.folder = folder
        self.jira = FakeJira(TOKEN)
        self.jira.add("Visitor parking on weekends", [
            paragraph("From the residents' meeting in December."),
            bullets(["Residents must be able to book a visitor spot for a weekend", "The office must see the bookings of the next 7 days", "A booking must end on Sunday at 8 PM"])], key="PARK-12")
        self._prepare()
        self.servers: dict[str, Server] = {}
        self._serving = False
        self.apis: dict[str, Api] = {}
        for number, name in enumerate(("Alex", "Priya")):
            store = Store(folder / "data" / name.lower())
            for project in ("parking-app", "garden-app"):
                store.add_project(Git(self.clone(name, project)).ask("rev-parse", "--show-toplevel"))
            api = Api(store, DemoAgent(), work_options={"keys": MemoryKeys(), **({"look_up": look_up} if look_up else {})})
            for work in api.works():
                work.jira.connect(self.jira.site, f"{name.lower()}@example.com", TOKEN)
            self.apis[name] = api
            self.servers[name] = listen(api, port + number if port else 0)

    def clone(self, name: str, project: str) -> Path:
        return self.folder / name.lower() / project

    def _desk(self, name: str, project: str) -> Desk:
        store = Store(self.folder / "data" / f"prepare-{name.lower()}")
        self._stores.append(store)
        return Desk(Project(self.clone(name, project), store, DemoAgent()), run=at_once)

    def _prepare(self) -> None:
        """Make two shared repositories, and let the made-up people do some work in them through the real app."""
        self._stores: list[Store] = []
        source = resources.files("spec_desk") / "demo_data"
        desks: dict[tuple[str, str], Desk] = {}
        for project in ("parking-app", "garden-app"):
            server = self.folder / "github" / f"{project}.git"
            server.mkdir(parents=True)
            _git(server, "init", "-q", "--bare", "-b", "main")
            for name in ("Alex", "Priya", "Omar"):
                _clone(server, self.clone(name, project), name)
                if name == "Alex":
                    _copy(source / project, self.clone(name, project))
                    _git(self.clone(name, project), "checkout", "-q", "-B", "main")
                    _git(self.clone(name, project), "add", ".")
                    _git(self.clone(name, project), "commit", "-q", "-m", "Start")
                    _git(self.clone(name, project), "push", "-q", "-u", "origin", "main")
                    _git(self.clone(name, project), "remote", "set-head", "origin", "main")
                desks[name, project] = self._desk(name, project)
                desks[name, project].project.share.sync()

        def sync(project: str, *names: str) -> None:
            for name in names:
                desks[name, project].project.share.sync()
                desks[name, project].project.forget()

        def change(name: str, item_id: str, text: str) -> None:
            desk = desks[name, "parking-app"]
            item = desk.project.document(PASSES, "spec.md").by_id(item_id)
            record = desk.edit(PASSES, "spec.md", item.key, item.body, text)
            now = desk.project.record(PASSES, record["id"])
            desk.agree(PASSES, record["id"], now["wording"], now["example"])

        everybody = ("Alex", "Priya", "Omar")
        sync("parking-app", *everybody)
        sync("garden-app", *everybody)
        change("Priya", "FR-005", "Guards MUST be able to look up a plate and see one answer: valid, expired or not found, with the home number.")
        change("Omar", "FR-005", "Guards MUST be able to look up a plate and see one answer within 2 seconds: valid, expired or not found.")
        sync("parking-app", "Priya", "Omar", "Alex")
        agents = desks["Priya", "parking-app"].project
        agents.forget()
        suggest(agents, "Claude Code", PASSES, "spec.md", "FR-006", "A visitor pass MUST stay valid for 12 hours, and MUST show its end time to the resident.",
                "Story 1 says that the resident sees when a pass ends, and no requirement asks for it.")
        sync("parking-app", "Priya", "Alex", "Omar")
        garden = desks["Priya", "garden-app"]
        garden.ask_for_approval(WATER, "spec.md")
        sync("garden-app", "Priya", "Alex", "Omar")
        for store in self._stores:
            store.close()

    def serve(self) -> None:
        self._serving = True
        for server in self.servers.values():
            threading.Thread(target=server.serve_forever, daemon=True).start()

    def close(self) -> None:
        for api in self.apis.values():
            for work in api.open.values():
                work.close()
        for server in self.servers.values():
            if self._serving:
                server.shutdown()
            server.server_close()
        self.jira.close()


def run_demo(port: int, browser: bool, folder: Path | None) -> int:
    place = folder.resolve() if folder else Path(tempfile.mkdtemp(prefix="spec-desk-demo-"))
    if folder and place.exists() and any(place.iterdir()):
        from .project import Problem

        raise Problem(f"{place} is not empty. Choose a new folder for the demo.")
    place.mkdir(parents=True, exist_ok=True)
    print("Making a small world with made-up people. This takes a few seconds.")
    demo = Demo(place, port)
    demo.serve()
    links = {name: server.start_link() for name, server in demo.servers.items()}
    print(f"\nYou are Alex:\n  {links['Alex']}\nPriya, a teammate, has a page too. Open it in another window to see both sides:\n  {links['Priya']}\n")
    print("The agent follows fixed rules and is no AI. Jira is a stand-in on this computer. Nothing leaves it, except the names of\nencyclopedia articles when you look for better words.")
    print(f"Everything is in {place}. A long list to try is in {demo.clone('Alex', 'parking-app') / 'wishes.txt'}.\nStop with Ctrl+C.")
    if browser:
        webbrowser.open(links["Alex"])
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        demo.close()
    return 0
