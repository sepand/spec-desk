"""The local server behind the page. It listens on this computer only and answers only the page that it opened."""

from __future__ import annotations

import hmac
import json
import mimetypes
import secrets
import threading
import time
import webbrowser
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .agent import agent_from
from .api import Api, answer_of
from .project import Problem, Project
from .store import Store

HOST = "127.0.0.1"
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; font-src 'self'; "
          "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
MOST_BYTES = 5_000_000
PAGE_FILES = {"/": "index.html", "/app.js": "app.js", "/views.js": "views.js", "/style.css": "style.css", "/icon.svg": "icon.svg"}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, api: Api, port: int):
        self.api = api
        self._links: dict[str, float] = {}
        self._sessions: set[str] = set()
        super().__init__((HOST, port), Handler)

    @property
    def address(self) -> str:
        return f"http://{HOST}:{self.server_port}"

    def start_link(self) -> str:
        """A link that opens the page once. Afterwards the browser holds a cookie for this run of the app."""
        key = secrets.token_urlsafe(24)
        self._links[key] = time.time() + 900
        return f"{self.address}/?key={key}"

    def open_with(self, key: str) -> str:
        """Trade the key of a start link for a session. Each key works once."""
        until = self._links.pop(key, 0)
        if until < time.time():
            return ""
        session = secrets.token_urlsafe(32)
        self._sessions.add(session)
        return session

    def knows(self, session: str) -> bool:
        return any(hmac.compare_digest(session, known) for known in self._sessions)

    def handle_error(self, request, client_address) -> None:
        pass  # a browser that closes a connection early is no news


class Handler(BaseHTTPRequestHandler):
    server: Server
    protocol_version = "HTTP/1.1"

    def log_message(self, *_) -> None:
        pass  # addresses can hold a key, so nothing is written down

    def _send(self, status: int, body: bytes, kind: str, **more: str) -> None:
        self.send_response(status)
        for name, value in {"Content-Type": kind, "Content-Length": str(len(body)), "Content-Security-Policy": POLICY, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                            "Cache-Control": "no-store", "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Resource-Policy": "same-origin", **{k.replace("_", "-"): v for k, v in more.items()}}.items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _text(self, status: int, text: str) -> None:
        self._send(status, text.encode("utf-8"), "text/plain; charset=utf-8")

    def _same_place(self) -> bool:
        """Refuse a request that another website sends, or that came in under another name."""
        here = f"{HOST}:{self.server.server_port}"
        if self.headers.get("Host") != here:
            return False
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{here}":
            return False
        return self.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none")

    def _session(self) -> str:
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        name = f"spec-desk-{self.server.server_port}"
        return cookie[name].value if name in cookie else ""

    def do_GET(self) -> None:
        address = urlsplit(self.path)
        if not self._same_place() and not (address.path == "/" and self.headers.get("Host") == f"{HOST}:{self.server.server_port}"):
            return self._text(403, "Spec Desk answers only its own page.")
        key = parse_qs(address.query).get("key", [""])[0]
        if address.path == "/" and key:
            session = self.server.open_with(key)
            if not session:
                return self._text(403, "This start link was used already or is too old. Run spec-desk again.")
            return self._send(303, b"", "text/plain", Location="/", Set_Cookie=f"spec-desk-{self.server.server_port}={session}; HttpOnly; SameSite=Strict; Path=/")
        if address.path not in PAGE_FILES:
            return self._text(404, "There is nothing here.")
        if address.path == "/" and not self.server.knows(self._session()):
            return self._text(403, "Open Spec Desk with the command spec-desk. It makes a new link each time.")
        name = PAGE_FILES[address.path]
        body = (resources.files("spec_desk") / "page" / name).read_bytes()
        kind = {"js": "text/javascript", "svg": "image/svg+xml"}.get(name.split(".")[-1]) or mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._send(200, body, f"{kind}; charset=utf-8")

    do_HEAD = do_GET

    def do_POST(self) -> None:
        size = int(self.headers.get("Content-Length") or 0) if (self.headers.get("Content-Length") or "0").isdigit() else MOST_BYTES + 1
        if size > MOST_BYTES:
            self.close_connection = True
            return self._text(413, "This is too much at once.")
        raw = self.rfile.read(size)
        if not self._same_place() or self.headers.get("Origin") is None or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self._text(403, "Spec Desk answers only its own page.")
        if not self.server.knows(self._session()):
            return self._json(401, {"problem": "This page is from an earlier run of the app. Run spec-desk again to open a new one."})
        if not self.path.startswith("/api/"):
            return self._text(404, "There is nothing here.")
        try:
            arguments = json.loads(raw or b"{}")
            if not isinstance(arguments, dict):
                raise ValueError
        except ValueError:
            return self._json(400, {"problem": "The page sent something that the app cannot read."})
        try:
            status, answer = answer_of(self.server.api, self.path[5:], arguments)
        except Exception as error:  # the owner sees a sentence, and the details stay in the window of the app
            import traceback

            traceback.print_exc()
            status, answer = 500, {"problem": f"Something went wrong in the app ({type(error).__name__}), and your last step may not be saved. Load the page again and look."}
        return self._json(status, answer)

    def _json(self, status: int, answer: dict) -> None:
        self._send(status, json.dumps(answer, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")


def listen(api: Api, port: int) -> Server:
    """Start on this port, or on one of the next ten when it is taken."""
    for number in range(port, port + 11) if port else [0]:
        try:
            return Server(api, number)
        except OSError:
            continue
    raise Problem(f"The ports {port} to {port + 10} on this computer are taken. Choose another one with --port.")


def run(folder: Path, port: int, browser: bool, agent: str, explicit: bool = False) -> int:
    store = Store()
    api = Api(store, agent_from(agent))
    try:
        project = Project(folder, store, api.agent)
        store.add_project(project.path)
    except Problem:
        if explicit or not store.projects():
            raise Problem(f"{folder} is not a Git repository. Go to the folder of a project and run spec-desk there, or try the made-up one with: spec-desk demo") from None
    server = listen(api, port)
    link = server.start_link()
    print(f"Spec Desk runs on this computer only. If no page opens, use this link once:\n  {link}\nStop it with Ctrl+C.")
    if browser:
        threading.Timer(0.3, webbrowser.open, [link]).start()
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0
