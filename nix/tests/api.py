from __future__ import annotations

import json
import os
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

ROOT = Path(os.environ["SITE"])
BASE = "https://example.org/apinix/"


def serve(route: Route) -> None:
    url = route.request.url
    if url.startswith(BASE):
        path = ROOT / urlsplit(url.removeprefix(BASE)).path
        if path.is_dir():
            path /= "index.html"
        if path.is_file() and path.resolve().is_relative_to(ROOT):
            route.fulfill(path=path)
            return
    route.abort()


def check_reference(page: Page, spec: Path) -> None:
    url = BASE + spec.parent.relative_to(ROOT).as_posix() + "/"
    page.goto(url)
    title = json.loads(spec.read_bytes())["info"]["title"]
    expect(page.get_by_role("main").first).to_contain_text(title, timeout=20000)
    expect(page.get_by_text("Test Request", exact=True)).to_have_count(0)
    navigation = page.get_by_role("navigation").first
    targets = {
        link.evaluate("link => link.href")
        for link in navigation.get_by_role("link").all()
    }
    service, *version = spec.parent.relative_to(ROOT / "api").parts
    assert BASE + f"services/{service}/" in targets
    assert BASE + "options/" + "/".join([service, *version]) + "/" in targets
    assert url + "openapi.json" in targets
    for sibling in (ROOT / "api" / service).rglob("openapi.json"):
        if sibling != spec:
            assert BASE + sibling.parent.relative_to(ROOT).as_posix() + "/" in targets


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ["CHROMIUM"])
    page = browser.new_page()
    page.route("**/*", serve)
    failures: list[str] = []
    page.on("requestfailed", lambda request: failures.append(request.url))
    page.on("pageerror", lambda error: failures.append(str(error)))
    documents = sorted((ROOT / "api").rglob("openapi.json"))
    assert documents
    for document in documents:
        check_reference(page, document)
        assert not failures, failures
    browser.close()
