"""What waits on a person, from all their projects, and where each entry came from."""

from __future__ import annotations

from .desk import Desk
from .document import one_line
from .project import NAMES, PRODUCT_FOLDER

#: The order of the inbox. What keeps another person waiting comes first.
ORDER = ["request", "team question", "clash", "jira", "suggestion", "edit", "questions", "approval", "ready"]


def entries(desk: Desk) -> list[dict]:
    """Every open point of one project, each with the one person or the people it waits on."""
    project, me = desk.project, desk.project.me
    found: list[dict] = []
    starter_of: dict[str, str] = {}
    members = project.people.seen()

    def add(kind: str, who: list[str], title: str, detail: str, source: str, feature: str, view: str, **more) -> None:
        found.append({"kind": kind, "who": who, "title": title, "detail": detail, "source": source, "project": project.path,
                      "project_name": project.name, "feature": feature, "feature_name": project.title(feature), "view": view,
                      "mine": me in who, **more})

    for feature in [*project.features(), PRODUCT_FOLDER]:
        starter_of[feature] = starter = project.starter(feature)
        if starter not in members:
            starter = me
        for name in project.names_in(feature):
            if not project.has(feature, name):
                continue
            label = f"{NAMES[name]} of {project.title(feature)}" if feature != PRODUCT_FOLDER else f"the {NAMES[name]}"
            edits: dict[str, list] = {}
            for change in project.changes(feature, name):
                if change.state != "not agreed":
                    continue
                record = change.record or {}
                line = change.item_id or one_line(change.words or change.before)[:40]
                if record.get("question_to"):
                    add("team question", [record["question_to"]], f"{record['asked_by']} asks about {line}",
                        "The line waits for this answer.", record["asked_by"], feature, "read", document=name, key=change.key)
                else:
                    edits.setdefault(project.writer(feature, name, change.item, change.record), []).append(change)
            for who, changes in edits.items():
                count = len(changes)
                add("edit", [who], f"Finish talking about {count} edit{'s' if count > 1 else ''} in the {label}",
                    "The words changed, and nobody has agreed to them yet.", "An edit", feature, "read", document=name,
                    key=changes[0].key, count=count)
            questions = desk.findings(feature, name)
            by_writer: dict[str, int] = {}
            for finding in questions:
                item = project.document(feature, name).find(finding.item)
                who = project.writer(feature, name, item)
                by_writer[who] = by_writer.get(who, 0) + 1
            for who, count in by_writer.items():
                add("questions", [who], f"Settle {count} unclear requirement{'s' if count > 1 else ''} in the {label}",
                    "Each one could be built in two different ways." if count > 1 else "It could be built in two different ways.",
                    "Wording check", feature, "questions", document=name, count=count)
            if feature == PRODUCT_FOLDER:
                continue
            request, state = desk.request_of(feature, name), project.state(feature, name)
            if state == "approved":
                continue
            if request:
                others = [m for m in members if m != request["asked_by"]]
                again = any(a.document == name for a in project.approvals(feature))
                add("request", others or ["a teammate"], f"{'Read what changed and approve' if again else 'Read and approve'} the {label}",
                    f"{request['asked_by']} asks for a yes to version {request['version'][:8]}.", request["asked_by"], feature, "approve",
                    document=name)
            elif not desk.in_the_way(feature, name):
                if project.people.alone():
                    add("ready", [starter], f"Approve the {label}", "Nothing is in the way.", "Approval", feature, "approve", document=name)
                else:
                    detail = {"changed since approval": "The words changed after the last approval.",
                              "check again": "A document that it depends on has changed."}.get(state, "Nothing is in the way.")
                    add("approval" if state != "not approved" else "ready", [starter], f"Ask a teammate to approve the {label}", detail,
                        "Approval", feature, "approve", document=name)
        for clash in desk.clashes(feature):
            people = " and ".join(v["by"] for v in clash["versions"])
            add("clash", [starter], f"Choose between two versions of a line in {project.title(feature)}",
                f"{people} changed the same line. Nothing is lost.", people, feature, "read", document=clash["document"], clash=clash["id"])
        if feature == PRODUCT_FOLDER:
            continue
        for suggestion in desk.suggestions(feature):
            add("suggestion", [starter], f"Look at a suggestion for {suggestion['item_id'] or 'a line'} in {project.title(feature)}",
                one_line(suggestion["reason"])[:160], f"{suggestion['agent']} of {suggestion['by']}", feature, "agents",
                document=suggestion["document"], key=suggestion["id"])
        differences = desk._jira_open(feature)
        if differences:
            count = len(differences)
            add("jira", [starter], f"Settle {count} difference{'s' if count > 1 else ''} with Jira in {project.title(feature)}",
                "The same words changed in Jira and here." if any(d["both"] for d in differences) else "Somebody changed the words in Jira.",
                "Jira", feature, "jira", count=count)
    return in_order(found)


def in_order(found: list[dict]) -> list[dict]:
    return sorted(found, key=lambda entry: ORDER.index(entry["kind"]))
