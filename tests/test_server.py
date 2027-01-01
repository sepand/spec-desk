"""The local server answers only the page that the app opened (constitution, principle VI)."""

import http.client
import json
import threading

import pytest

from spec_desk.agent import NoAgent
from spec_desk.api import Api
from spec_desk.server import listen
from spec_desk.store import Store


class Page:
    def __init__(self, server):
        self.server = server
        self.here = f"127.0.0.1:{server.server_port}"
        self.cookie = ""

    def ask(self, method, path, body=None, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        sent = {"Host": self.here, **({"Cookie": self.cookie} if self.cookie else {}), **{k.replace("_", "-"): v for k, v in headers.items()}}
        connection.request(method, path, body, {k: v for k, v in sent.items() if v})
        answer = connection.getresponse()
        text = answer.read().decode("utf-8")
        connection.close()
        return answer.status, text, answer.headers

    def call(self, name, arguments=None, **headers):
        sent = {"Origin": f"http://{self.here}", "Content_Type": "application/json", **headers}
        return self.ask("POST", f"/api/{name}", json.dumps(arguments or {}), **sent)

    def open(self):
        status, _, headers = self.ask("GET", self.server.start_link().split(self.here)[1])
        assert status == 303
        self.cookie = headers["Set-Cookie"].split(";")[0]
        return headers["Set-Cookie"]


@pytest.fixture
def page(person, tmp_path):
    somebody = person()
    store = Store(tmp_path / "server-data")
    store.add_project(somebody.project.path)
    server = listen(Api(store, NoAgent()), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = Page(server)
    browser.person = somebody
    yield browser
    for work in server.api.open.values():
        work.close()
    server.shutdown()
    server.server_close()


def test_it_listens_on_this_computer_only(page):
    assert page.server.server_address[0] == "127.0.0.1"


def test_the_start_link_works_once(page):
    path = page.server.start_link().split(page.here)[1]
    assert page.ask("GET", path)[0] == 303
    status, text, _ = page.ask("GET", path)
    assert status == 403 and "used already" in text


def test_the_page_and_its_requests_need_the_start_link(page):
    assert page.ask("GET", "/")[0] == 403
    assert page.call("start")[0] == 401
    cookie = page.open()
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie
    assert page.ask("GET", "/")[0] == 200
    status, text, _ = page.call("start")
    assert status == 200 and json.loads(text)["result"]["projects"]


def test_another_website_gets_nothing(page):
    page.open()
    assert page.call("start", Origin="https://example.com")[0] == 403
    assert page.call("start", Origin="")[0] == 403
    assert page.call("start", Host="rebound.example.com")[0] == 403
    assert page.call("start", Sec_Fetch_Site="cross-site")[0] == 403
    assert page.call("start", Content_Type="text/plain")[0] == 403
    assert page.ask("GET", "/app.js", Sec_Fetch_Site="cross-site")[0] == 403


def test_the_page_loads_nothing_from_outside(page):
    page.open()
    _, text, headers = page.ask("GET", "/")
    assert "default-src 'none'" in headers["Content-Security-Policy"] and "unsafe" not in headers["Content-Security-Policy"]
    assert "http" not in text.replace("http://www.w3.org", "")
    for name in ("/app.js", "/views.js", "/style.css", "/icon.svg"):
        assert page.ask("GET", name)[0] == 200


def test_only_known_files_are_served(page):
    page.open()
    for path in ("/../server.py", "/%2e%2e/server.py", "/api.py", "/.git/config"):
        assert page.ask("GET", path)[0] == 404


def test_a_request_that_does_not_exist_or_is_broken_gets_a_sentence(page):
    page.open()
    for name in ("close", "works", "__init__", "_work", "nothing"):
        status, text, _ = page.call(name)
        assert status in (400, 404) and json.loads(text)["problem"]
    status, text, _ = page.ask("POST", "/api/start", "{broken", Origin=f"http://{page.here}", Content_Type="application/json")
    assert status == 400 and json.loads(text)["problem"]
    status, _, _ = page.call("document", {"project": "/somewhere/else", "feature": "x", "name": "spec.md"})
    assert status == 422


def test_a_change_goes_from_the_page_to_the_file(page):
    person = page.person
    page.open()
    path = person.project.path
    _, text, _ = page.call("document", {"project": path, "feature": "001-visitor-passes", "name": "spec.md"})
    line = next(i for i in json.loads(text)["result"]["items"] if i["id"] == "FR-002")
    status, text, _ = page.call("edit", {"project": path, "feature": "001-visitor-passes", "name": "spec.md", "key": line["key"], "old": line["body"],
                                         "new": "The system MUST show a visitor pass within 5 seconds."})
    assert status == 200, text
    assert "within 5 seconds" in (person.project.folder / "specs/001-visitor-passes/spec.md").read_text("utf-8")
