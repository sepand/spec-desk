"""Keep Jira and the approved spec in step. Three texts are compared: the last agreed one, Jira now and the spec now."""

from __future__ import annotations

import difflib
import hashlib
import json
import re
from typing import Callable

from .agent import AgentUnavailable
from .desk import Desk
from .document import one_line, words
from .drafts import draft_spec
from .jira import Jira, JiraError, KeyStore, check_key, clean_site, own_section, to_markdown, with_section, without_section
from .project import Problem, Project
from .records import dump, new_id
from .store import now
from .textfile import write_text
from .versions import short

LINE = re.compile(r"^\**((?:FR|SC|NFR)-\d+[a-z]?|US\d+(?:-S\d+)?|Story|Title)\**\s*:\s*(.*)$", re.S)
OWN = ("Approved:", "Tasks:")  # lines that only the app writes


def links_of(project: Project, feature: str) -> dict:
    path = project.feature_folder(feature) / "links.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text("utf-8"))
    except ValueError:
        raise Problem("links.json of this feature is broken. Put the last good version back from Git.") from None


def open_differences(project: Project, feature: str) -> list[dict]:
    return links_of(project, feature).get("open", [])


def written(project: Project, feature: str) -> list[dict]:
    return links_of(project, feature).get("writes", [])


class JiraSync:
    def __init__(self, desk: Desk, keys: KeyStore | None = None, connect: Callable[[str, str, str], Jira] = Jira):
        self.desk = desk
        self.project = desk.project
        self.store = desk.project.store
        self.keys = KeyStore() if keys is None else keys
        self._connect = connect

    # Connecting

    def account(self) -> dict:
        return self.store.get("jira-account", {})

    def connect(self, site: str, email: str, token: str) -> str:
        """Try the token, then keep it in the key store of this computer. It goes nowhere else."""
        site = clean_site(site)
        if "@" not in email or not token.strip():
            raise Problem("Fill in the email of your Atlassian account and the token.")
        name = self._connect(site, email.strip(), token.strip()).me()
        self.keys.put(f"{site}|{email.strip()}", token.strip())
        self.store.put("jira-account", {"site": site, "email": email.strip(), "name": name})
        return name

    def disconnect(self) -> None:
        account = self.account()
        if account:
            self.keys.drop(f"{account['site']}|{account['email']}")
            self.store.put("jira-account", {})

    def jira(self) -> Jira:
        account = self.account()
        token = self.keys.get(f"{account['site']}|{account['email']}") if account else ""
        if not token:
            raise Problem("Jira is not connected on this computer yet.")
        return self._connect(account["site"], account["email"], token)

    def _save(self, feature: str, links: dict) -> None:
        links["changed"] = now()
        write_text(self.project.feature_folder(feature) / "links.json", dump(links))
        self.desk.saved()

    # The text that goes to Jira

    def _stories(self, feature: str) -> list[dict]:
        """Each user story with its lines: what it is, and its scenarios."""
        document = self.project.document(feature, "spec.md")
        found = []
        for item in document.items:
            if item.kind == "story":
                found.append({"id": item.id, "title": re.sub(r"\s*\(Priority:.*?\)\s*$", "", one_line(item.body)), "lines": {}})
            elif found and item.parent == found[-1]["id"]:
                if item.kind == "scenario":
                    found[-1]["lines"][item.id] = one_line(item.body)
                elif item.kind == "text" and "Story" not in found[-1]["lines"] and not item.body.startswith("**"):
                    found[-1]["lines"]["Story"] = one_line(item.body)
        return found

    def _epic_lines(self, feature: str) -> dict[str, str]:
        return {i.id: one_line(i.body) for i in self.project.document(feature, "spec.md").items if i.kind in ("requirement", "success")}

    def _approval_line(self, feature: str) -> str:
        rows = [a for a in self.project.approvals(feature) if a.document == "spec.md" and self.project.counts(feature, a)]
        if not rows:
            return ""
        row = rows[-1]
        commit, repository = self.project.commit_with(feature, row), self.project.people.github.repository
        link = f" https://github.com/{repository}/blob/{commit}/specs/{feature}/spec.md" if commit and repository else ""
        return f"Approved: by {row.approved_by} on {row.at[:10]}, version {short(row.version)}{link}"

    def _tasks_line(self, feature: str) -> str:
        if not self.project.has(feature, "tasks.md"):
            return ""
        tasks = [i for i in self.project.document(feature, "tasks.md").items if i.kind == "task"]
        return f"Tasks: {sum(bool(t.done) for t in tasks)} of {len(tasks)} done" if tasks else ""

    @staticmethod
    def _read_lines(item: dict) -> dict[str, str]:
        """What stands in Jira now: the title, and the lines of the app's own section."""
        found = {"Title": one_line(item["fields"]["summary"])}
        for number, line in enumerate(own_section(item["fields"]["description"]) or [], 1):
            if line.startswith(OWN):
                continue
            match = LINE.match(line)
            found[match.group(1) if match else f"new {number}"] = one_line(match.group(2) if match else line)
        return found

    # Starting from Jira

    def pull(self, key: str) -> str:
        """Start a draft spec from a Jira item. Its original words stay unchanged in the spec."""
        key = check_key(key)
        for feature in self.project.features():
            links = links_of(self.project, feature)
            if key in [links.get("epic", {}).get("key"), links.get("single", {}).get("key"), *[s["key"] for s in links.get("stories", {}).values()]]:
                raise Problem(f"{key} belongs to {self.project.title(feature)} already.")
        jira = self.jira()
        item = jira.item(key)
        fields = item["fields"]
        original = to_markdown((fields["description"] or {}).get("content", []))
        title = one_line(fields["summary"])
        lines = [re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", line).strip() for line in original.split("\n")]
        lines = [line for line in lines if line and not line.startswith(("#", "|", "```", ">", "---"))] or [title]
        try:
            answer = self.project.agent.ask("sort", {"lines": [{"number": n, "text": t} for n, t in enumerate(lines, 1)], "word_list": self.project.glossary(), "known_requirements": []})
            by_number = {one["number"]: one["requirements"] for one in answer["lines"]}
        except AgentUnavailable:
            by_number = {}
        requirements = []
        for number, line in enumerate(lines, 1):
            for text in by_number.get(number, [line]):
                requirements.append({"id": key, "words": text, "example": "", "origins": [{"text": line, "source": key, "line": 0}]})
        folder = draft_spec(self.project, title, f"Started from {key}.", requirements, original=f"{title}\n\n{original}" if original else title, source=f"Jira {key}")
        kind = "epic" if fields["issuetype"]["name"].lower() == "epic" else "single"
        account = self.account()
        self._save(folder, {"id": "links", "site": account["site"], kind: {"key": key, "last": {"Title": title}}, "stories": {}, "open": [], "writes": []})
        self.project.log(folder, f"started a spec from {key}")
        # The words came from Jira and nobody here has changed them, so each line gets a read-back.
        self._read_back_all(folder)
        return folder

    def _read_back_all(self, feature: str) -> None:
        from .project import item_record

        document = self.project.document(feature, "spec.md")
        for item in [i for i in document.items if i.kind == "requirement"]:
            record = item_record(item.key, item, "spec.md", item.body, item.kind, item.id)
            record.update(words=item.body, state="not agreed", wording=item.body, writer=self.project.me)
            self.project.save(feature, record)
            self.desk._start(feature, record["id"], "reading back", self.desk._read_back)
        self.desk.saved()

    def search_lines(self, query: str) -> str:
        """The results of a Jira search as a list, one line for each item."""
        found = self.jira().search(query)
        if not found:
            raise Problem("Jira found nothing for this search.")
        return "\n".join(f"{i['key']}: {one_line(i['fields'].get('summary') or '')}. {one_line(to_markdown((i['fields'].get('description') or {}).get('content', [])))}".rstrip(". ") + "."
                         for i in found)

    # Comparing

    def _follow_stories(self, feature: str, links: dict) -> list[dict]:
        """A story that got a new number keeps its Jira item. When the app cannot tell, it asks."""
        stories, kept = self._stories(feature), dict(links.get("stories", {}))
        result, questions = {}, []
        for story in stories:  # first the ones with the same title
            same = next((n for n, link in kept.items() if words(link["last"].get("Title", "")).lower() == story["title"].lower()), None)
            if same:
                result[story["id"]] = kept.pop(same)
        for story in stories:
            if story["id"] in result or not kept:
                continue
            link = kept.get(story["id"])
            if link:
                old = " ".join(v for k, v in link["last"].items())
                new = " ".join([story["title"], *story["lines"].values()])
                if difflib.SequenceMatcher(None, old, new).ratio() >= 0.5:
                    result[story["id"]] = kept.pop(story["id"])
        left = [s for s in stories if s["id"] not in result]
        for number, link in kept.items():
            title = link["last"].get("Title", number)
            if number.startswith("gone-"):
                result[number] = link
                continue
            if not left:
                result[f"gone-{link['key']}"] = link
                continue
            questions.append({"id": hashlib.sha256(f"which{link['key']}".encode()).hexdigest()[:10], "kind": "which story", "item": link["key"], "label": f"Which story is {link['key']} now?",
                              "base": title, "choices": [{"id": s["id"], "title": s["title"]} for s in left], "line": "", "jira": "", "spec": "", "both": False})
            result[number] = link
        links["stories"] = result
        return questions

    def _pairs(self, feature: str, links: dict) -> list[tuple[str, dict, dict[str, str]]]:
        """Each linked item with the lines that the spec has for it now."""
        title = self.project.title(feature)
        stories = {s["id"]: s for s in self._stories(feature)}
        found = []
        if links.get("epic"):
            found.append(("epic", links["epic"], {"Title": title, **self._epic_lines(feature)}))
        if links.get("single"):
            lines = {"Title": title, **self._epic_lines(feature)}
            for story in stories.values():
                lines[story["id"]] = story["title"]
                lines.update({k: v for k, v in story["lines"].items() if k != "Story"})
            found.append(("single", links["single"], lines))
        for number, link in links.get("stories", {}).items():
            if number in stories:
                found.append((number, link, {"Title": stories[number]["title"], **stories[number]["lines"]}))
        return found

    def compare(self, feature: str) -> list[dict]:
        """Read every linked item and list the lines that Jira and the spec say differently."""
        links = links_of(self.project, feature)
        if not links:
            return []
        jira = self.jira()
        read: dict[str, dict] = {}
        broken = {}
        for _, link, _ in self._pairs(feature, links):
            try:
                read[link["key"]] = jira.item(link["key"])
            except JiraError as error:
                if error.status != 404:
                    raise
                broken[link["key"]] = True
        with self.project.lock:
            links = links_of(self.project, feature)
            found = self._follow_stories(feature, links)
            for number, link, spec in self._pairs(feature, links):
                link["broken"] = link["key"] in broken
                if link["broken"] or link["key"] not in read:
                    continue
                here = self._read_lines(read[link["key"]])
                last = link["last"]
                sent = own_section(read[link["key"]]["fields"]["description"]) is not None
                for line in dict.fromkeys([*last, *here, *spec]):
                    base, there, mine = last.get(line, ""), here.get(line, ""), spec.get(line, "")
                    if line != "Title" and not sent and line not in last:
                        continue  # nothing was sent yet, so there is nothing to compare
                    if words(there) == words(base):
                        continue  # Jira did not change this line
                    if words(there) == words(mine):
                        last[line] = mine
                        continue
                    found.append({"id": hashlib.sha256(f"{link['key']}{line}{there}{mine}".encode()).hexdigest()[:10], "kind": "line", "item": link["key"], "story": number, "line": line,
                                  "label": f"{line} in {link['key']}" if not line.startswith("new") else f"A new line in {link['key']}",
                                  "base": base, "jira": there, "spec": mine, "both": words(mine) != words(base)})
            links["open"] = found
            if links != links_of(self.project, feature):
                self._save(feature, links)
            self.store.put(f"compared:{self.project.path}:{feature}", now())
        return found

    def settle(self, feature: str, identity: str, choice: str, own: str = "") -> None:
        """Choose between Jira's words, the spec's words and words of your own."""
        with self.project.lock:
            links = links_of(self.project, feature)
            one = next((d for d in links.get("open", []) if d["id"] == identity), None)
            if not one:
                raise Problem("This difference is settled already. Load the page again.")
            if one["kind"] == "which story":
                link = next(link for link in links["stories"].values() if link["key"] == one["item"])
                links["stories"] = {n: other for n, other in links["stories"].items() if other["key"] != one["item"]}
                if choice in [c["id"] for c in one["choices"]]:
                    links["stories"][choice] = link
                elif choice == "none":
                    links["stories"][f"gone-{one['item']}"] = link
                else:
                    raise Problem("Choose one of the stories, or say that it is gone.")
            else:
                link = next(link for _, link, _ in self._pairs(feature, links) if link["key"] == one["item"])
                if choice in ("jira", "own"):
                    self._put_into_spec(feature, one, one["jira"] if choice == "jira" else own, accepted=choice == "jira")
                elif choice != "spec":
                    raise Problem("Choose Jira, the spec or your own words.")
                # Jira's words were seen, so they are what both sides know now. The spec's words go out with the next send.
                if one["jira"]:
                    link["last"][one["line"]] = one["jira"]
                else:
                    link["last"].pop(one["line"], None)
            links["open"] = [d for d in links["open"] if d["id"] != identity]
            self._save(feature, links)
            self.project.log(feature, "settled a difference with Jira", f"{one['label']}: {choice}")

    def _put_into_spec(self, feature: str, one: dict, text: str, accepted: bool) -> None:
        document = self.project.document(feature, "spec.md")
        source = f"Jira {one['item']}" if accepted else ""
        line = one["line"]
        if not text.strip() and not accepted:
            raise Problem("Write the words first.")
        if line.startswith("new") or (one["jira"] and not one["spec"] and not document.by_id(line)):
            self.desk.add(feature, "spec.md", "requirement", text)
            return
        if line == "Title" and one["story"] in ("epic", "single"):
            heading = next(i for i in document.items if i.kind == "heading" and i.level == 1)
            fresh = self.project.fresh(feature, "spec.md")
            old = fresh.source.lines[heading.start]
            fresh.source.replace(heading.start, heading.start + 1, [old.replace(document.title, one_line(text))])
            self.project.write(feature, "spec.md", fresh)
            return
        if line == "Title":
            item = document.by_id(one["story"])
            tail = re.search(r"\s*\(Priority:.*?\)\s*$", item.body)
            self.desk.edit(feature, "spec.md", item.key, item.body, one_line(text) + (tail.group() if tail else ""), accepted_from=source)
            return
        item = next((i for i in document.items if i.kind == "text" and i.parent == one["story"] and one_line(i.body) == one["spec"]), None) if line == "Story" else document.by_id(line)
        if not item:
            raise Problem("This line is not in the spec any more. Compare again.")
        self.desk.edit(feature, "spec.md", item.key, item.body, text, accepted_from=source if text.strip() else "")

    def unlink(self, feature: str, key: str) -> None:
        """Forget an item that is gone in Jira. A new one is made only when somebody sends the spec again."""
        with self.project.lock:
            links = links_of(self.project, feature)
            for name in ("epic", "single"):
                if links.get(name, {}).get("key") == key:
                    links.pop(name)
            links["stories"] = {n: link for n, link in links.get("stories", {}).items() if link["key"] != key}
            self._save(feature, links)
            self.project.log(feature, f"took out the link to {key}")

    # Sending

    def _plan(self, feature: str, project_key: str) -> dict:
        """Everything that would be written, made from a fresh read of every item."""
        if self.project.state(feature, "spec.md") != "approved":
            raise Problem("Only approved words go to Jira. Nothing was sent. Get the spec approved first.")
        open_ones = self.compare(feature)
        if open_ones:
            raise Problem(f"Nothing was sent. {len(open_ones)} difference{'s' if len(open_ones) > 1 else ''} with Jira must be settled first.")
        links = links_of(self.project, feature)
        gone = [link["key"] for _, link, _ in self._pairs(feature, links) if link.get("broken")] if links else []
        if gone:
            raise Problem(f"Nothing was sent. {', '.join(gone)} is not in Jira any more. Take the link out first if a new item should be made.")
        jira = self.jira()
        jira.me()  # says early when Jira cannot be reached or the token has run out
        own = [line for line in (self._approval_line(feature), self._tasks_line(feature)) if line]
        writes = []

        def line_list(lines: dict[str, str], extra: list[str]) -> list[str]:
            return [f"**{name}**: {text}" for name, text in lines.items() if name != "Title"] + extra

        def add(number: str, kind: str, link: dict | None, lines: dict[str, str], extra: list[str]) -> None:
            wanted = line_list(lines, extra)
            if link:
                item = jira.item(link["key"])
                before, title = own_section(item["fields"]["description"]) or [], one_line(item["fields"]["summary"])
                if [_same(x) for x in before] == [_same(x) for x in wanted] and title == lines["Title"]:
                    return
                writes.append({"do": "change", "story": number, "key": link["key"], "kind": kind, "title": lines["Title"], "title_before": title, "before": before, "after": wanted,
                               "kept": to_markdown(without_section(item["fields"]["description"])["content"])[:2000], "lines": lines})
            else:
                writes.append({"do": "create", "story": number, "key": "", "kind": kind, "title": lines["Title"], "title_before": "", "before": [], "after": wanted, "kept": "", "lines": lines})

        stories = self._stories(feature)
        if links.get("single"):
            _, link, lines = next(p for p in self._pairs(feature, links) if p[0] == "single")
            add("single", "item", link, lines, own)
        else:
            add("epic", "epic", links.get("epic"), {"Title": self.project.title(feature), **self._epic_lines(feature)}, own)
            for story in stories:
                add(story["id"], "story", links.get("stories", {}).get(story["id"]), {"Title": story["title"], **story["lines"]}, [])
        if any(w["do"] == "create" for w in writes) and not (project_key or links.get("project")):
            raise Problem("Say in which Jira project the new items go, such as PARK.")
        into = (project_key or links.get("project") or "").strip().upper()
        if into and not re.fullmatch(r"[A-Z][A-Z0-9_]{0,20}", into):
            raise Problem("A Jira project key looks like PARK.")
        mark = hashlib.sha256(json.dumps([into, writes], sort_keys=True).encode()).hexdigest()
        return {"writes": writes, "project": into, "mark": mark}

    def preview(self, feature: str, project_key: str = "") -> dict:
        """Exactly what would be written to which items. Nothing is written here."""
        return self._plan(feature, project_key)

    def send(self, feature: str, project_key: str, mark: str) -> dict:
        """Write what the preview showed, after reading every item again. Anything else stops before the first write."""
        plan = self._plan(feature, project_key)
        if not plan["writes"]:
            return {"written": [], "refused": []}
        if plan["mark"] != mark:
            raise Problem("Something changed since you looked. Nothing was sent. Look at the new preview first.")
        jira = self.jira()
        done, refused = [], []
        for write in plan["writes"]:
            links = links_of(self.project, feature) or {"id": "links", "site": self.account()["site"], "stories": {}, "open": [], "writes": []}
            links["project"] = plan["project"] or links.get("project", "")
            try:
                if write["do"] == "create":
                    fields = {"project": {"key": plan["project"]}, "summary": write["title"][:255], "issuetype": {"name": "Epic" if write["kind"] == "epic" else "Story"},
                              "description": with_section(None, write["after"])}
                    if write["kind"] == "story":
                        if not links.get("epic"):
                            raise JiraError("The epic was not made, so this story was not made either.")
                        fields["parent"] = {"key": links["epic"]["key"]}
                    key = jira.create(fields)
                else:
                    key = write["key"]
                    fresh = jira.item(key)["fields"]
                    if (own_section(fresh["description"]) or []) != write["before"] or one_line(fresh["summary"]) != write["title_before"]:
                        raise JiraError("Somebody changed this item just now, so it was not written. Compare again.")
                    fields = {"description": with_section(fresh["description"], write["after"])}
                    if write["title"] != write["title_before"]:
                        fields["summary"] = write["title"][:255]
                    jira.change(key, fields)
            except JiraError as error:
                refused.append({"key": write["key"] or write["title"], "why": str(error)})
                continue
            link = {"key": key, "last": write["lines"]}
            if write["story"] in ("epic", "single"):
                links[write["story"]] = link
            else:
                links.setdefault("stories", {})[write["story"]] = link
            links["writes"] = [*links.get("writes", []), {"id": new_id(), "at": now(), "by": self.project.me, "what": f"{'made' if write['do'] == 'create' else 'changed'} {key} in Jira",
                                                         "detail": write["title"]}]
            with self.project.lock:
                self._save(feature, links)
            done.append({"key": key, "title": write["title"], "link": jira.link(key)})
        return {"written": done, "refused": refused}

    def view(self, feature: str) -> dict:
        links = links_of(self.project, feature)
        account = self.account()
        items = []
        if links:
            for number, link, lines in self._pairs(feature, links):
                items.append({"story": number, "key": link["key"], "title": lines["Title"], "broken": link.get("broken", False), "link": f"{links['site']}/browse/{link['key']}"})
        return {"account": account, "items": items, "open": links.get("open", []), "compared": self.store.get(f"compared:{self.project.path}:{feature}", ""), "project": links.get("project", ""),
                "approved": self.project.has(feature, "spec.md") and self.project.state(feature, "spec.md") == "approved"}


def _same(line: str) -> str:
    return re.sub(r"[*`]", "", one_line(line))
