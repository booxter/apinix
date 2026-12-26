from __future__ import annotations

import json
import os
import re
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
    navigation = page.get_by_role("navigation", name="Service", exact=True)
    active = "Discovered API" if spec.parent.name == "discovered" else "Upstream API"
    expect(navigation.get_by_role("link", name=active)).to_have_attribute(
        "aria-current", "page"
    )
    download = page.get_by_role("link", name="Download OpenAPI", exact=True)
    assert download.evaluate("link => link.href") == url + "openapi.json"

    base = spec.parent.parent if active == "Discovered API" else spec.parent
    relative = base.relative_to(ROOT / "api")
    availability = page.get_by_role("link", name="Availability", exact=True)
    assert availability.evaluate("link => link.href") == (
        BASE + f"api/{relative.parts[0]}/availability.json"
    )
    options = ROOT / "options" / relative / "index.html"
    configured = options.exists()
    expect(navigation.get_by_text("Examples")).to_have_count(int(configured))
    expect(navigation.get_by_text("Overview")).to_have_count(int(configured))
    expect(navigation.get_by_text("NixOS options")).to_have_count(int(configured))
    if configured:
        declaration = navigation.get_by_text("CLI config")
        assert (
            declaration.evaluate("link => link.href")
            == BASE + f"declarations/{relative}/"
        )
        link = navigation.get_by_text("NixOS options")
        assert link.evaluate("link => link.href") == BASE + f"options/{relative}/"
    upstream = (base / "openapi.json").exists()
    expect(navigation.get_by_text("Upstream API")).to_have_count(int(upstream))
    expect(navigation.get_by_text("Discovered API")).to_have_count(1)


def check_index(page: Page) -> None:
    page.goto(BASE)
    sidebar = page.get_by_role("navigation", name="Navigation", exact=True)
    expect(sidebar).not_to_contain_text("Examples")
    expect(sidebar).to_contain_text("Services")
    links = sidebar.get_by_role("link").evaluate_all("links => links.map(a => a.href)")
    services = [url for url in links if url.startswith(BASE + "services/")]
    assert sorted(services) == sorted(
        BASE + f"services/{folder.name}/"
        for folder in (ROOT / "services").iterdir()
        if folder.is_dir()
    )
    assert not any(url.startswith(BASE + "options/") for url in links)
    for url in links:
        if url.startswith(BASE + "api/"):
            service = url.removeprefix(BASE + "api/").split("/")[0]
            assert not (ROOT / "services" / service).exists()

    index = json.loads((ROOT / "search/search_index.json").read_bytes())
    indexed = {doc["location"]: doc["text"] for doc in index["docs"]}
    libraries = indexed["declarations/audiobookshelf/#resources-libraries"]
    assert "folders.*.fullPath" in libraries
    for section in ("services", "examples", "options", "declarations", "api"):
        for path in (ROOT / section).rglob("index.html"):
            assert path.parent.relative_to(ROOT).as_posix() + "/" in indexed


def check_versions(page: Page) -> None:
    page.goto(BASE + "services/sonarr/")
    nav = page.get_by_role("navigation", name="Service", exact=True)
    api = nav.get_by_role("combobox", name="API version")
    expect(api.locator("option:checked")).to_have_text("v5")
    api.select_option(label="v3")
    expect(page).to_have_url(BASE + "services/sonarr/v3/")
    for label, target in (
        ("Examples", "examples/sonarr/v3/"),
        ("NixOS options", "options/sonarr/v3/"),
        ("CLI config", "declarations/sonarr/v3/"),
        ("Upstream API", "api/sonarr/v3/"),
        ("Discovered API", "api/sonarr/v3/discovered/"),
        ("Overview", "services/sonarr/v3/"),
    ):
        nav.get_by_role("link", name=label, exact=True).click()
        expect(page).to_have_url(BASE + target)
        expect(api.locator("option:checked")).to_have_text("v3")

    page.goto(BASE + "services/aurral/")
    expect(api).to_have_count(0)
    package = nav.get_by_role("combobox", name="Package version")
    releases = sorted(
        path.name for path in (ROOT / "options/aurral").iterdir() if path.is_dir()
    )
    if len(releases) == 1:
        expect(package).to_have_count(0)
        return
    versions = package.locator("option").all_text_contents()
    assert sorted(versions) == releases
    expect(package.locator("option:checked")).to_have_text(versions[0])
    for version in package.locator("option:not(:checked)").all_text_contents():
        package.select_option(label=version)
        expect(page).to_have_url(BASE + f"services/aurral/{version}/")
        nav.get_by_text("Examples").click()
        expect(page).to_have_url(BASE + f"examples/aurral/{version}/")
        nav.get_by_text("Discovered API").click()
        expect(page).to_have_url(BASE + f"api/aurral/{version}/discovered/")
        expect(package.locator("option:checked")).to_have_text(version)
        nav.get_by_text("Overview").click()
        expect(page).to_have_url(BASE + f"services/aurral/{version}/")


def check_mobile(page: Page) -> None:
    for width in (375, 900):
        page.set_viewport_size({"width": width, "height": 760})
        for path in ("services/sonarr/", "api/sonarr/v3/discovered/"):
            page.goto(BASE + path)
            nav = page.get_by_role("navigation", name="Service", exact=True)
            for link in nav.get_by_role("link").all():
                expect(link).to_be_in_viewport(ratio=1)
            nav.get_by_role("link", name="Examples").click()
            expect(
                page.locator("article pre").filter(has_text="delayprofile.fast")
            ).to_be_visible()


def check_standalone(page: Page) -> None:
    page.goto(BASE)
    article = page.locator("article")
    article.get_by_text("Standalone CLI", exact=True).click()
    expect(
        article.locator("pre").filter(has_text="showRelativeDates: false")
    ).to_be_visible()
    article.get_by_role("link", name="Use the standalone CLI").click()
    expect(page).to_have_url(BASE + "standalone/")
    for label, command in (
        ("Docker", "docker run"),
        ("Docker Compose", "docker compose run"),
        ("Python", "pip install"),
        ("Nix", "nix run"),
    ):
        article.get_by_text(label, exact=True).click()
        expect(article.locator("pre").filter(has_text=command)).to_be_visible()
        containers = int(label.startswith("Docker"))
        expect(
            article.locator("strong:visible").filter(has_text="Container tags")
        ).to_have_count(containers)
        expect(
            article.locator("pre:visible").filter(has_text="docker pull")
        ).to_have_count(containers)


def check_examples(page: Page) -> None:
    page.goto(BASE + "services/prowlarr/")
    page.get_by_role("link", name="Examples", exact=True).click()
    article = page.locator("article")
    expect(article.locator("pre").filter(has_text="indexer.News")).to_be_visible()
    expect(article).not_to_contain_text("Radarr")
    expect(article).not_to_contain_text("Sonarr")


def check_cli_reference(page: Page) -> None:
    page.goto(BASE + "declarations/audiobookshelf/")
    article = page.locator("article")
    article.get_by_role("link", name="libraries", exact=True).first.click()
    expect(page).to_have_url(BASE + "declarations/audiobookshelf/#resources-libraries")
    folder = article.get_by_role("row").filter(has_text="folders.*.fullPath")
    expect(folder).to_contain_text("Required")
    expect(folder).to_contain_text("Minimum length 1")
    folders = article.get_by_role("row").filter(
        has=page.get_by_text("folders", exact=True)
    )
    expect(folders).to_contain_text("Required on creation")

    page.goto(BASE + "declarations/radarr/v3/")
    provider = (
        article.locator("details")
        .filter(has_text='implementation: "QBittorrent"')
        .first
    )
    provider.locator("summary").click()
    expect(provider.get_by_text("secretFiles.password", exact=True)).to_be_visible()
    expect(provider.get_by_text("fields.password", exact=True)).to_have_count(0)


def check_options(page: Page) -> None:
    page.goto(BASE + "options/aurral/")
    plugin_key = "lidarr.settings.apiKeyFile"
    row = page.get_by_role("row").filter(has_text=plugin_key)
    expect(row).to_have_count(1)
    expect(row).to_contain_text("Absolute path")
    expect(page.get_by_text(plugin_key, exact=True)).to_have_count(1)
    port = page.get_by_role("row").filter(has_text="slskd.managedPort")
    expect(port).to_contain_text("3.4.0 only")
    expect(row).not_to_contain_text("only")
    page.get_by_label("Show only version-specific fields").check()
    expect(row).to_be_hidden()
    port.get_by_role("button").click()
    dialog = page.get_by_role("dialog", name="Version availability")
    expect(dialog).to_contain_text("3.2.0 · Absent")
    dialog.get_by_role("link", name="Compare").click()
    expect(page.get_by_label("Search changes")).to_have_value(
        "settings.server.integrations.slskd.managedPort"
    )


def check_comparison(page: Page) -> None:
    page.goto(BASE + "options/aurral/")
    page.get_by_role("link", name="Compare", exact=True).click()
    result = page.locator("article section")
    expect(result).to_contain_text("4 added")
    expect(result).to_contain_text("integrations.slskd.managedPort")
    result.get_by_text("integrations.slskd.managedPort", exact=True).click()
    expect(result.get_by_text("Default", exact=True)).to_be_visible()
    page.get_by_role("button", name="Swap versions").click()
    expect(result).to_contain_text("4 removed")
    page.get_by_label("Reference", exact=True).select_option(label="CLI config")
    expect(result).to_contain_text("4 removed")
    result.get_by_role("button", name="4 removed").click()
    page.get_by_label("Search changes").fill("managedPort")
    expect(result).not_to_contain_text("promptDismissed")
    page.reload()
    expect(result).to_contain_text("managedPort")
    expect(result).not_to_contain_text("promptDismissed")
    result.get_by_role("button", name="0 added").click()
    expect(result).to_contain_text("No changes match")

    page.goto(BASE + "compare/sonarr/?view=declarations&to=sonarr/5.0.0.2997/v5")
    result.get_by_text("specifications.<name>.presets.*.fields", exact=True).click()
    table = result.get_by_role("table").first
    expect(table.get_by_role("rowheader")).to_have_text(["Requirement"])
    expect(table.get_by_role("cell")).to_have_text(["Optional", "Required"])


def check_operation_changes(page: Page) -> None:
    result = page.locator("article section")
    page.goto(BASE + "api/sonarr/v5/")
    page.get_by_role("link", name="Compare", exact=True).click()
    expect(page.get_by_label("Reference", exact=True)).to_have_value("upstream")
    expect(result).to_contain_text("GET /api/v…/config/downloadclient")
    operation = result.get_by_text("DELETE /api/v…/connection/{id}", exact=True)
    operation.click()
    result.get_by_role("link", name="View in API reference").click()
    expect(page.get_by_text("Available in 5.0.0.2997 · v5 only").first).to_be_visible()
    link = page.get_by_role("link", name="Compare versions").first
    expect(link).to_have_attribute("href", re.compile(r"view=upstream.*search="))
    page.go_back()
    page.get_by_label("Reference", exact=True).select_option(label="Discovered API")
    expect(result).to_contain_text("GET /api/v…/config/downloadclient")

    page.goto(BASE + "compare/audiobookshelf/")
    page.get_by_label("From", exact=True).select_option(label="2.39.0")
    expect(result).to_contain_text("No configuration changes")
    page.get_by_label("Reference", exact=True).select_option(label="Discovered API")
    result.get_by_text("GET /api/users", exact=True).click()
    response = result.get_by_role("table", name="Response 200 · application/json")
    expect(response.get_by_role("columnheader")).to_have_text(
        ["Field", "2.39.0", "3.0.1"]
    )
    expect(response.get_by_role("rowheader")).to_have_text(["users[].isOldToken"])
    expect(response.get_by_role("cell")).to_have_text(["Available", "—"])

    page.goto(BASE + "compare/aurral/?view=discovered&q=queue/batch")
    batch = result.get_by_text("POST /lounge/{id}/queue/batch", exact=True)
    batch.click()
    expect(result).to_contain_text("id (path, required)")
    expect(result).to_contain_text("application/json")
    expect(result).to_contain_text("201, 400")
    expect(result).not_to_contain_text("albumId")
    result.get_by_role("link", name="Link to change").click()
    page.reload()
    expect(result.get_by_text("201, 400", exact=True)).to_be_visible()
    page.get_by_label("Search changes").fill("")
    result.get_by_role("button", name=re.compile(r"\d+ added")).click()
    expect(batch).to_be_visible()


def check_palette(page: Page, spec: Path) -> None:
    docs = page.context.new_page()
    docs.route("**/*", serve)
    check_index(docs)
    check_versions(docs)
    check_cli_reference(docs)
    check_options(docs)
    check_comparison(docs)
    check_operation_changes(docs)
    check_examples(docs)
    check_standalone(docs)
    for mode in ("dark", "light"):
        docs.get_by_title(f"Use {mode} mode").click()
        check_reference(page, spec)
        background = docs.locator("body").evaluate(
            "body => getComputedStyle(body).backgroundColor"
        )
        expect(page.locator("body")).to_have_css("background-color", background)
    check_mobile(docs)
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
