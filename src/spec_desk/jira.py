"""Talk to Jira Cloud with this person's own API token, and turn its text format into lines and back."""

from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.parse
import urllib.request

SERVICE = "spec-desk-jira"
SECTION = "Approved text from Spec Desk"
TOKEN_PAGE = "https://id.atlassian.com/manage-profile/security/api-tokens"
FIELDS = "summary,description,issuetype,status,parent,project"


class JiraError(Exception):
    """What failed, in words for the owner. `status` is 404 for an item that is gone and 401 for a token that ran out."""

    def __init__(self, text: str, status: int = 0):
        super().__init__(text)
        self.status = status


class KeyStore:
    """The key store of the operating system. On Windows that is the Credential Manager."""

    def get(self, name: str) -> str:
        import keyring

        return keyring.get_password(SERVICE, name) or ""

    def put(self, name: str, token: str) -> None:
        import keyring
        import keyring.errors

        try:
            keyring.set_password(SERVICE, name, token)
        except keyring.errors.KeyringError as error:
            raise JiraError("This computer has no key store that the app can use, so the token was not saved. On Linux, start a "
                            f"keyring such as GNOME Keyring first. ({type(error).__name__})") from None

    def drop(self, name: str) -> None:
        import keyring
        import keyring.errors

        try:
            keyring.delete_password(SERVICE, name)
        except keyring.errors.KeyringError:
            pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect could send the token to another address, so the app does not follow one."""

    def redirect_request(self, *_):
        return None


class Jira:
    def __init__(self, site: str, email: str, token: str):
        self.site = clean_site(site)
        self._key = base64.b64encode(f"{email}:{token}".encode()).decode()
        self._open = urllib.request.build_opener(_NoRedirect).open

    def _ask(self, method: str, path: str, body: dict | None = None):
        request = urllib.request.Request(
            self.site + path, method=method, data=None if body is None else json.dumps(body).encode("utf-8"),
            headers={"Authorization": f"Basic {self._key}", "Accept": "application/json", "Content-Type": "application/json"})
        try:
            with self._open(request, timeout=20) as answer:
                raw = answer.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as error:
            raise JiraError(self._why(error), error.code) from None
        except (urllib.error.URLError, OSError, ValueError):
            raise JiraError("Jira cannot be reached. Check the connection and the address of the site.") from None

    @staticmethod
    def _why(error: urllib.error.HTTPError) -> str:
        if error.code == 401:
            return f"Jira does not accept the token. It may have run out. Make a new one at {TOKEN_PAGE} and connect again."
        if error.code == 403:
            return "Jira does not let you do this. Ask somebody who runs the Jira project."
        if error.code == 404:
            return "This Jira item is not there, or you cannot see it."
        if 300 <= error.code < 400:
            return "This address sends the app somewhere else. Use the address that you see in the browser, such as https://your-team.atlassian.net."
        try:
            told = json.loads(error.read().decode("utf-8", "replace"))
            reasons = [*told.get("errorMessages", []), *told.get("errors", {}).values()]
        except (ValueError, AttributeError):
            reasons = []
        return f"Jira refused this ({error.code}). {' '.join(str(r) for r in reasons)[:300]}".strip()

    def me(self) -> str:
        return self._ask("GET", "/rest/api/3/myself").get("displayName", "")

    def item(self, key: str) -> dict:
        found = self._ask("GET", f"/rest/api/3/issue/{urllib.parse.quote(check_key(key))}?fields={FIELDS}")
        if "fields" not in found or "summary" not in found["fields"] or "description" not in found["fields"]:
            raise JiraError("Jira sent only a part of this item, so nothing was written.")
        return found

    def create(self, fields: dict) -> str:
        return self._ask("POST", "/rest/api/3/issue", {"fields": fields})["key"]

    def change(self, key: str, fields: dict) -> None:
        self._ask("PUT", f"/rest/api/3/issue/{urllib.parse.quote(check_key(key))}", {"fields": fields})

    def search(self, query: str, most: int = 500) -> list[dict]:
        found, token = [], ""
        while len(found) < most:
            body = {"jql": query, "maxResults": 100, "fields": ["summary", "description", "issuetype"]}
            if token:
                body["nextPageToken"] = token
            page = self._ask("POST", "/rest/api/3/search/jql", body)
            found += page.get("issues", [])
            token = page.get("nextPageToken", "")
            if not token or page.get("isLast"):
                break
        return found[:most]

    def link(self, key: str) -> str:
        return f"{self.site}/browse/{key}"


def clean_site(site: str) -> str:
    """Only the address of a site: https, and http on this computer for tests."""
    site = site.strip().rstrip("/")
    if "://" not in site:
        site = f"https://{site}"
    parts = urllib.parse.urlsplit(site)
    local = parts.hostname in ("127.0.0.1", "localhost")
    if not parts.hostname or parts.username or (parts.scheme != "https" and not local):
        raise JiraError("This is not the address of a Jira site. It looks like https://your-team.atlassian.net.")
    return f"{parts.scheme}://{parts.netloc}"


def check_key(key: str) -> str:
    if match := re.search(r"/browse/([A-Za-z][A-Za-z0-9_]*-\d+)", key):
        key = match.group(1)
    key = key.strip().upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*-\d+", key):
        raise JiraError("A Jira item looks like PARK-12.")
    return key


# Jira's text format (ADF) as lines, and lines as ADF


def _inline(node: dict) -> str:
    kind = node.get("type")
    if kind == "text":
        text = node.get("text", "")
        marks = {mark.get("type") for mark in node.get("marks", [])}
        if "code" in marks:
            return f"`{text}`"
        return f"**{text}**" if "strong" in marks and text.strip() else text
    if kind == "hardBreak":
        return "\n"
    if kind in ("mention", "emoji", "status", "date"):
        attributes = node.get("attrs", {})
        return str(attributes.get("text") or attributes.get("shortName") or attributes.get("timestamp") or "")
    if kind in ("inlineCard", "blockCard", "embedCard"):
        return node.get("attrs", {}).get("url", "")
    return "".join(_inline(child) for child in node.get("content", []))


def to_markdown(nodes: list[dict], depth: int = 0) -> str:
    """Every word of a description as Markdown. A kind of block that the app does not know keeps its words."""
    blocks = []
    for node in nodes:
        kind, inner = node.get("type"), node.get("content", [])
        if kind == "heading":
            blocks.append("#" * node.get("attrs", {}).get("level", 2) + " " + "".join(_inline(c) for c in inner))
        elif kind in ("bulletList", "orderedList", "taskList"):
            lines = []
            for number, entry in enumerate(inner, 1):
                mark = f"{number}. " if kind == "orderedList" else "- "
                text = to_markdown(entry.get("content", []), depth + 1) if entry.get("type") != "taskItem" else "".join(_inline(c) for c in entry.get("content", []))
                lines.append("  " * 0 + mark + text.replace("\n\n", "\n").replace("\n", "\n  "))
            blocks.append("\n".join(lines))
        elif kind == "codeBlock":
            blocks.append("```\n" + "".join(c.get("text", "") for c in inner) + "\n```")
        elif kind == "table":
            rows = [[to_markdown(cell.get("content", []), depth + 1).replace("\n", " ") for cell in row.get("content", [])] for row in inner]
            if rows:
                blocks.append("\n".join(["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0]), *["| " + " | ".join(r) + " |" for r in rows[1:]]]))
        elif kind == "blockquote":
            blocks.append("\n".join("> " + line for line in to_markdown(inner, depth + 1).split("\n")))
        elif kind == "rule":
            blocks.append("---")
        elif kind == "paragraph":
            blocks.append("".join(_inline(c) for c in inner))
        elif kind in ("expand", "nestedExpand"):
            title = node.get("attrs", {}).get("title", "")
            blocks.append("\n\n".join(filter(None, [f"**{title}**" if title else "", to_markdown(inner, depth + 1)])))
        else:
            blocks.append(to_markdown(inner, depth + 1) if inner and inner[0].get("type") != "text" else _inline(node))
    return "\n\n".join(block for block in blocks if block.strip())


def own_section(description: dict | None) -> list[str] | None:
    """The lines of the app's own section, or None when there is no such section."""
    for node in (description or {}).get("content", []):
        if node.get("type") == "expand" and node.get("attrs", {}).get("title") == SECTION:
            lines = []
            for part in node.get("content", []):
                if part.get("type") in ("bulletList", "orderedList"):
                    for entry in part.get("content", []):
                        lines.append(re.sub(r"\s*\n\s*", " ", to_markdown(entry.get("content", []))).strip())
                elif text := to_markdown([part]).strip():
                    lines.append(re.sub(r"\s*\n\s*", " ", text))
            return [line for line in lines if line]
    return None


def without_section(description: dict | None) -> dict:
    content = [node for node in (description or {}).get("content", [])
               if not (node.get("type") == "expand" and node.get("attrs", {}).get("title") == SECTION)]
    return {"type": "doc", "version": 1, "content": content}


def _marked(text: str) -> list[dict]:
    """Bold, code and links in a line, and nothing else."""
    nodes = []
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|https://\S+)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            nodes.append({"type": "text", "text": part[2:-2], "marks": [{"type": "strong"}]})
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            nodes.append({"type": "text", "text": part[1:-1], "marks": [{"type": "code"}]})
        elif part.startswith("https://"):
            nodes.append({"type": "text", "text": part, "marks": [{"type": "link", "attrs": {"href": part}}]})
        else:
            nodes.append({"type": "text", "text": part})
    return nodes


def with_section(description: dict | None, lines: list[str]) -> dict:
    """The description with the app's own section replaced or added. Every other block stays as it is."""
    section = {"type": "expand", "attrs": {"title": SECTION}, "content": [{"type": "bulletList", "content": [
        {"type": "listItem", "content": [{"type": "paragraph", "content": _marked(line)}]} for line in lines]}]}
    content = list((description or {}).get("content", []))
    for at, node in enumerate(content):
        if node.get("type") == "expand" and node.get("attrs", {}).get("title") == SECTION:
            content[at] = section
            break
    else:
        content.append(section)
    return {"type": "doc", "version": (description or {}).get("version", 1), "content": content}
