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
    discovered = spec.parent.name == "discovered"
    if discovered:
        version.pop()
    options = "/".join(["options", service, *version]) + "/"
    configured = (ROOT / options / "index.html").exists()
    assert (BASE + f"services/{service}/" in targets) == configured
    assert (BASE + options in targets) == configured
    assert url + "openapi.json" in targets

    base = spec.parent.parent if discovered else spec.parent
    if (base / "openapi.json").exists() and (base / "discovered").exists():
        other = base if discovered else base / "discovered"
        assert BASE + other.relative_to(ROOT).as_posix() + "/" in targets
    pattern = "v*/discovered/openapi.json" if discovered else "v*/openapi.json"
    package = navigation.get_by_role("combobox", name="Package version")
    folder = ROOT / "api" / service
    if version and not version[0].startswith("v"):
        folder /= version[0]
        expect(package.locator("option:checked")).to_have_text(version[0])
    for sibling in folder.glob(pattern):
        if sibling != spec:
            assert BASE + sibling.parent.relative_to(ROOT).as_posix() + "/" in targets


def check_options(page: Page) -> None:
    page.goto(BASE + "options/aurral/")
    plugin_key = "lidarr.settings.apiKeyFile"
    row = page.get_by_role("row").filter(has_text=plugin_key)
    expect(row).to_have_count(1)
    expect(row).to_contain_text("Absolute path")
    expect(page.get_by_text(plugin_key, exact=True)).to_have_count(1)
    page.goto(BASE + "options/radarr/v3/")
    selector = page.get_by_role("combobox", name="Package version")
    versions = selector.locator("option").all_text_contents()
    for version in versions:
        selector.select_option(label=version)
        expect(page).to_have_url(BASE + f"options/radarr/{version}/v3/")
        expect(selector.locator("option:checked")).to_have_text(version)


def check_palette(page: Page, spec: Path) -> None:
    docs = page.context.new_page()
    docs.route("**/*", serve)
    check_options(docs)
    for mode in ("dark", "light"):
        docs.get_by_title(f"Use {mode} mode").click()
        check_reference(page, spec)
        background = docs.locator("body").evaluate(
            "body => getComputedStyle(body).backgroundColor"
        )
        expect(page.locator("body")).to_have_css("background-color", background)
    docs.close()


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ["CHROMIUM"])
    context = browser.new_context(color_scheme="light")
    page = context.new_page()
    page.route("**/*", serve)
    failures: list[str] = []
    page.on("requestfailed", lambda request: failures.append(request.url))
    page.on("pageerror", lambda error: failures.append(str(error)))
    documents = sorted((ROOT / "api").rglob("openapi.json"))
    assert documents
    check_palette(page, documents[0])
    for document in documents:
        check_reference(page, document)
        assert not failures, failures
    browser.close()
