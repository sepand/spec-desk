"""A small stand-in for Jira Cloud, for the demo and the tests. It runs on this computer and knows only a few requests."""

from __future__ import annotations

import base64
import copy
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def paragraph(text: str) -> dict:
    return {"type": "paragraph", "content": [{"type": "text", "text": text}]}


def bullets(lines: list[str]) -> dict:
    return {"type": "bulletList", "content": [{"type": "listItem", "content": [paragraph(line)]} for line in lines]}


class FakeJira:
    """Start with `with FakeJira() as jira:` and use `jira.site` as the address."""

    def __init__(self, token: str = "demo-token", port: int = 0):
        self.token = token
        self.items: dict[str, dict] = {}
        self.requests: list[tuple[str, str]] = []
        self.refuse: dict[str, int] = {}  # a key or a method, and the answer it gets
        self.partial = False
        self._number = 11
        self._lock = threading.RLock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def _answer(self, status: int, body: dict | None = None) -> None:
                raw = json.dumps(body or {}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _handle(self) -> None:
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(size)) if size else {}
                key = self.headers.get("Authorization", "").removeprefix("Basic ")
                if not base64.b64decode(key).decode("utf-8", "replace").endswith(f":{outer.token}"):
                    return self._answer(401)
                with outer._lock:
                    outer.requests.append((self.command, self.path))
                    self._answer(*outer.answer(self.command, self.path.split("?")[0], body))

            do_GET = do_POST = do_PUT = _handle

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self._server.daemon_threads = True
        self.site = f"http://127.0.0.1:{self._server.server_port}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def __enter__(self) -> "FakeJira":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def add(self, summary: str, content: list[dict], kind: str = "Story", project: str = "PARK", parent: str = "", key: str = "") -> str:
        with self._lock:
            if not key:
                self._number += 1
                key = f"{project}-{self._number}"
            else:
                self._number = max(self._number, int(key.rsplit("-", 1)[1]))
            fields = {"summary": summary, "description": {"type": "doc", "version": 1, "content": content} if content else None, "issuetype": {"name": kind},
                      "status": {"name": "To Do"}, "project": {"key": project}, "assignee": None, "duedate": None}
            if parent:
                fields["parent"] = {"key": parent}
            self.items[key] = {"id": str(10000 + len(self.items)), "key": key, "fields": fields}
        return key

    def writes(self) -> list[tuple[str, str]]:
        return [(method, path) for method, path in self.requests if method == "PUT" or (method == "POST" and not path.endswith("/search/jql"))]

    def answer(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        for name, status in self.refuse.items():
            if name in (method, path.rsplit("/", 1)[-1]):
                return status, {"errorMessages": ["Refused for the test."]}
        if path == "/rest/api/3/myself":
            return 200, {"displayName": "Demo person"}
        if path == "/rest/api/3/search/jql":
            return 200, {"issues": [copy.deepcopy(item) for item in self.items.values()], "isLast": True}
        if path == "/rest/api/3/issue" and method == "POST":
            fields = body["fields"]
            key = self.add(fields["summary"], [], fields["issuetype"]["name"], fields["project"]["key"], fields.get("parent", {}).get("key", ""))
            self.items[key]["fields"]["description"] = fields.get("description")
            return 201, {"id": self.items[key]["id"], "key": key}
        match = re.fullmatch(r"/rest/api/3/issue/([A-Z0-9_]+-\d+)", path)
        if not match or match.group(1) not in self.items:
            return 404, {}
        item = self.items[match.group(1)]
        if method == "PUT":
            item["fields"].update(copy.deepcopy(body["fields"]))
            return 204, {}
        found = copy.deepcopy(item)
        if self.partial:
            found["fields"].pop("description")
        return 200, found
