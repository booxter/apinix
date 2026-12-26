# ruff: noqa: F821
# The NixOS test driver provides machine and subtest.
import json
import shlex
from typing import Any

Row = dict[str, Any]

machine.wait_for_unit("multi-user.target")
fixture = json.loads(machine.succeed("cat /etc/test.json"))
name = fixture["name"]
if machine.execute(f"systemctl is-failed --quiet apinix-{name}")[0] == 0:
    raise RuntimeError(machine.succeed(f"journalctl -b -u apinix-{name} --no-pager"))
urls = fixture["urls"]
sections = fixture["sections"]
curl = ["curl", "-fsS", "-H", f"X-Api-Key: {fixture['key']}"]
preview = f"apinix-{name}-preview"
collections = fixture["collections"]
resources = fixture["resources"]
tag_url = collections["tag"]


def apply_and_check() -> None:
    machine.succeed(f"systemctl start apinix-{name}")
    report = machine.succeed(preview).strip()
    assert report == "No changes", report


def rows(resource: str) -> list[Row]:
    data = json.loads(machine.succeed(shlex.join([*curl, collections[resource]])))
    if isinstance(data, dict):
        assert len(data["records"]) == data["totalRecords"]
        return data["records"]
    return data


def entry(resource: str, key: str) -> Row:
    identity = fixture["identities"][resource]

    def matches(row: Row) -> bool:
        if isinstance(identity, list):
            expected = resources[resource][key]
            if identity == ["tags"]:
                return set(row["tags"]) == {
                    tags()[name] for name in expected["tagNames"]
                }
            return all(row[field] == expected[field] for field in identity)
        for part in identity.split("."):
            row = row[part]
        return row == key

    (match,) = [row for row in rows(resource) if matches(row)]
    return match


def check_references(resource: str, actual: Row, expected: Row) -> None:
    for alias, ref in fixture["references"][resource].items():
        if alias not in expected:
            continue
        target = ref["resource"]
        if ref["many"]:
            value = [entry(target, key)["id"] for key in expected[alias]]
        else:
            value = entry(target, expected[alias])["id"]
        assert actual[ref["field"]] == value, (resource, alias)


def check_quality() -> None:
    quality, expected = next(iter(resources["qualitydefinition"].items()))
    row = entry("qualitydefinition", quality)
    assert row["title"] == expected["title"], row


def check_profile() -> Row:
    profile = entry("qualityprofile", "Apinix")
    if "language" in resources["qualityprofile"]["Apinix"]:
        assert profile["language"] == {"id": 32, "name": "Ukrainian"}, profile
    (selected,) = [
        item
        for item in profile["items"]
        if (item.get("quality") or item)["id"] == profile["cutoff"]
    ]
    assert selected["allowed"], selected
    for name, expected in (
        resources["qualityprofile"]["Apinix"].get("scores", {}).items()
    ):
        format_id = entry("customformat", name)["id"]
        (score,) = [
            item for item in profile["formatItems"] if item["format"] == format_id
        ]
        assert score["score"] == expected, score
    return profile


def check_root() -> Row:
    path, expected = next(iter(resources["rootfolder"].items()))
    root = entry("rootfolder", path)
    assert root["accessible"], root
    check_references("rootfolder", root, expected)
    for field, value in expected.items():
        if field not in fixture["references"]["rootfolder"]:
            assert root[field] == value, (field, root)
    return root


def tags() -> dict[str, int]:
    entries = rows("tag")
    result = {row["label"]: row["id"] for row in entries}
    assert len(result) == len(entries), entries
    return result


def read(section: str) -> Row:
    return json.loads(machine.succeed(shlex.join([*curl, urls[section]])))


def standalone(declaration: Row, *, preview_only: bool = False) -> str:
    body = json.dumps(declaration)
    machine.succeed(f"echo {shlex.quote(body)} > /run/choice.json")
    command = fixture["standalone"]
    if preview_only:
        command = command.replace("apinix apply", "apinix preview")
    return machine.succeed(command).strip()


def check_choice(section: str, field: str, choice: str, identifier: int) -> None:
    standalone({"settings": {section: {field: choice}}})
    assert read(section)[field] == identifier, (section, field, choice)
    numeric = {"settings": {section: {field: identifier}}}
    assert standalone(numeric) == "No changes"


def update(section: str, changes: Row) -> None:
    current = read(section)
    target = f"{urls[section]}/{current['id']}"
    body = json.dumps(current | changes)
    machine.succeed(shlex.join([*curl, "-X", "PUT", "--json", body, target]))


def check(section: str, expected: Row) -> Row:
    actual = read(section)
    for field, declared in expected.items():
        value = declared
        if field in {"uiLanguage", "movieInfoLanguage", "preferredMetadataLanguage"}:
            value = {"French": 2, "Français": "fr"}.get(declared, declared)
        assert actual[field] == value, (section, field, actual[field], value)
    return actual


with subtest("boot applies all declared sections"):
    assert sections.keys() == urls.keys()
    initial = {
        section: check(section, test["managed"]) for section, test in sections.items()
    }

with subtest("boot creates declared tags"):
    original = tags()
    assert {"apinix-test", "retained"} <= original.keys(), original

if "rootfolder" in resources:
    with subtest("root folder exists and is writable"):
        root = check_root()

if "qualitydefinition" in resources:
    with subtest("update an existing quality by its stable name"):
        check_quality()

if "qualityprofile" in resources:
    with subtest("profile selects the expected cutoff and scores"):
        profile = check_profile()

with subtest("implementation fields match the installed service"):
    for resource, fields_by_implementation in fixture["fieldsByImplementation"].items():
        url = collections[resource] + "/schema"
        templates = json.loads(machine.succeed(shlex.join([*curl, url])))
        assert {
            item["implementation"] for item in templates
        } == fields_by_implementation.keys()
        for template in templates:
            implementation = template["implementation"]
            fields = fields_by_implementation[implementation]
            assert {item["name"] for item in template["fields"]} == fields.keys(), (
                resource,
                implementation,
            )
            for field in template["fields"]:
                if choices := field.get("selectOptions"):
                    assert fields[field["name"]]["selectOptions"] == [
                        {"value": choice["value"], "name": choice["name"]}
                        for choice in choices
                    ]
                private = field["privacy"] != "normal" or field["type"] == "password"
                assert (fields[field["name"]]["type"] == "secret") == private, (
                    resource,
                    implementation,
                    field["name"],
                )

with subtest("declared providers keep their values"):
    for resource in fixture["providers"]:
        ((key, expected),) = resources[resource].items()
        provider = entry(resource, key)
        check_references(resource, provider, expected)
        if resource == "importlist" and "language" in expected:
            assert provider["language"] == {"id": 30, "name": "Ukrainian"}
        assert provider["implementation"] == expected["implementation"], resource
        values = {field["name"]: field.get("value") for field in provider["fields"]}
        for field, value in expected.get("fields", {}).items():
            assert values[field] == value, (resource, field)


def download_categories(groups: list[Row]) -> str:
    client = {"categories": groups}
    return standalone({"resources": {"downloadclient": {"Apinix": client}}})


if name == "prowlarr":
    with subtest("download client category names and IDs converge"):
        expected_groups: list[Row] = [
            {"categories": [2000, 2040], "clientCategory": "films"},
            {"categories": [7020, 8000], "clientCategory": "reading"},
        ]
        assert entry("downloadclient", "Apinix")["categories"] == expected_groups
        named_groups = resources["downloadclient"]["Apinix"]["categories"]
        assert download_categories(expected_groups) == "No changes"
        assert download_categories(named_groups) == "No changes"

        current_client = entry("downloadclient", "Apinix")
        current_client["categories"][0]["categories"] = [5000]
        target = f"{collections['downloadclient']}/{current_client['id']}"
        machine.succeed(
            shlex.join(
                [*curl, "-X", "PUT", "--json", json.dumps(current_client), target]
            )
        )
        assert machine.succeed(preview).strip() == "Would update downloadclient.Apinix"
        assert entry("downloadclient", "Apinix")["categories"][0]["categories"] == [
            5000
        ]
        assert "downloadclient.Apinix" in download_categories(named_groups)
        assert entry("downloadclient", "Apinix")["categories"] == expected_groups
        assert download_categories(expected_groups) == "No changes"

    with subtest("rotate the private indexer key without selecting a template"):
        assert machine.succeed(preview).strip() == "No changes"
        partial = {"HiddenTracker": {"fields": {"apiKey": "second-test-credential"}}}
        machine.succeed(f"printf %s {shlex.quote(json.dumps(partial))} > /run/indexers")
        assert machine.succeed(preview).strip() == "Would update indexer (private: 1)"
        apply_and_check()
        output = machine.succeed(
            "journalctl -b -u apinix-prowlarr --no-pager; "
            "cat /var/lib/apinix-prowlarr/credentials.json"
        )
        assert "HiddenTracker" not in output
        assert "test-credential" not in output


def condition_field(custom_format: Row, label: str) -> Row:
    (condition,) = [s for s in custom_format["specifications"] if s["name"] == label]
    (field,) = [f for f in condition["fields"] if f["name"] == "value"]
    return field


def check_format() -> Row:
    row = entry("customformat", "Preferred")
    assert condition_field(row, "Title")["value"] == "apinix"
    if "Ukrainian" in resources["customformat"]["Preferred"]["specifications"]:
        assert condition_field(row, "Ukrainian")["value"] == language_ids[name]
    return row


language_ids = {"radarr": 32, "sonarr": 30}
if "customformat" in resources:
    with subtest("custom format keeps the declared conditions"):
        custom_format = check_format()

if name in language_ids:
    with subtest("equivalent standalone language declarations need no writes"):
        for value in (language_ids[name], "Ukrainian"):
            spec = {
                "implementation": "LanguageSpecification",
                "fields": {"value": value},
            }
            declared: Row = {
                "customformat": {"Preferred": {"specifications": {"Ukrainian": spec}}}
            }
            if name == "radarr":
                language = {"id": value} if isinstance(value, int) else value
                declared["qualityprofile"] = {"Apinix": {"language": language}}
            assert standalone({"resources": declared}) == "No changes"


if "autotagging" in resources:
    with subtest("automatic tags use the declared condition"):
        rule = entry("autotagging", "Apinix")
        check_references("autotagging", rule, resources["autotagging"]["Apinix"])
        expected = resources["autotagging"]["Apinix"]["specifications"]
        actual = {item["name"]: item for item in rule["specifications"]}
        for key, condition in expected.items():
            implementation = condition["implementation"]
            assert actual[key]["implementation"] == implementation
            if "fields" in condition:
                field = fixture["fieldsByImplementation"]["autotagging"][
                    implementation
                ]["value"]
                target = entry(field["reference"], condition["fields"]["value"])
                (value,) = actual[key]["fields"]
                assert value["value"] == target["id"], key

with subtest("managed collection fields match the declaration"):
    for resource in (
        "appprofile",
        "customfilter",
        "releaseprofile",
        "languageprofile",
        "remotepathmapping",
        "delayprofile",
        "exclusions",
        "importlistexclusion",
    ):
        for key, expected in resources.get(resource, {}).items():
            actual = entry(resource, key)
            check_references(resource, actual, expected)
            for field, value in expected.items():
                if field not in fixture["references"][resource]:
                    assert actual[field] == value, (resource, field)

if "delayprofile" in resources:
    assert entry("delayprofile", "default")["id"] == 1

with subtest("a second run leaves the server converged"):
    apply_and_check()
    assert tags() == original
    for section in sections:
        assert read(section) == initial[section]

with subtest("preview reports all drift without writing"):
    expected_changes = {
        f"{section}.{field}"
        for section, test in sections.items()
        for field in test["drift"]
    }
    if "rootfolder" in resources and "name" in root:
        target = f"{collections['rootfolder']}/{root['id']}"
        body = json.dumps(root | {"name": "Other"})
        machine.succeed(shlex.join([*curl, "-X", "PUT", "--json", body, target]))
        expected_changes.add(f"rootfolder.{root['path']}")

    if "customformat" in resources:
        condition_field(custom_format, "Title")["value"] = "drift"
        if name in language_ids:
            condition_field(custom_format, "Ukrainian")["value"] = 1
        target = f"{collections['customformat']}/{custom_format['id']}"
        machine.succeed(
            shlex.join(
                [*curl, "-X", "PUT", "--json", json.dumps(custom_format), target]
            )
        )
        expected_changes.add("customformat.Preferred")

    if "scores" in resources.get("qualityprofile", {}).get("Apinix", {}):
        (score,) = [
            item for item in profile["formatItems"] if item["name"] == "Preferred"
        ]
        score["score"] = 3
        if "language" in resources["qualityprofile"]["Apinix"]:
            profile["language"] = {"id": -2, "name": "Original"}
        target = f"{collections['qualityprofile']}/{profile['id']}"
        machine.succeed(
            shlex.join([*curl, "-X", "PUT", "--json", json.dumps(profile), target])
        )
        expected_changes.add("qualityprofile.Apinix")

    if "delayprofile" in resources:
        tagged = entry("delayprofile", "tagged")
        target = f"{collections['delayprofile']}/reorder/{tagged['id']}"
        machine.succeed(shlex.join([*curl, "-X", "PUT", target]))
        expected_changes.add("delayprofile.order")

    # Change only the runtime file. The server masks this provider field.
    webhook = "connection" if "connection" in resources else "notification"
    password = resources[webhook]["Apinix"]["secretFiles"]["password"]
    machine.succeed(shlex.join(["install", "-m", "0600", "/etc/hostname", password]))
    expected_changes.add(f"{webhook}.Apinix")

    drifted = {}
    for section, test in sections.items():
        update(section, test["drift"])
        drifted[section] = check(section, test["drift"])

    report = machine.succeed(preview)
    assert report.startswith("Would update "), report
    assert (
        set(report.removeprefix("Would update ").strip().split(", "))
        == expected_changes
    ), report
    assert machine.succeed(preview) == report
    if "delayprofile" in resources:
        assert entry("delayprofile", "tagged")["order"] == 1
    for section in sections:
        assert read(section) == drifted[section], section

with subtest("reconciliation preserves unmanaged fields"):
    apply_and_check()
    if "customformat" in resources:
        check_format()
    if "delayprofile" in resources:
        assert entry("delayprofile", "priority")["order"] == 1
        assert entry("delayprofile", "tagged")["order"] == 2
    if "rootfolder" in resources:
        assert check_root()["id"] == root["id"]
    if "qualitydefinition" in resources:
        check_quality()
    if "qualityprofile" in resources:
        check_profile()
    for section, test in sections.items():
        check(section, drifted[section] | test["managed"])

with subtest("preview and restore a missing tag without disturbing other tags"):
    target = f"{tag_url}/{original['apinix-test']}"
    machine.succeed(shlex.join([*curl, "-X", "DELETE", target]))
    body = json.dumps({"label": "unmanaged"})
    machine.succeed(shlex.join([*curl, "--json", body, tag_url]))
    before = tags()
    assert "apinix-test" not in before
    assert "unmanaged" in before
    assert machine.succeed(preview).strip() == "Would create tag.apinix-test"
    assert tags() == before

    apply_and_check()
    restored = tags()
    assert "apinix-test" in restored
    assert restored == before | {"apinix-test": restored["apinix-test"]}

with subtest("settings and tags persist across restart"):
    machine.succeed(f"systemctl restart {name}")
    machine.wait_until_succeeds(shlex.join([*curl, urls["ui"]]))
    assert tags() == restored
    if "qualitydefinition" in resources:
        check_quality()
    if "qualityprofile" in resources:
        check_profile()
    if "rootfolder" in resources:
        check_root()
    for section, test in sections.items():
        check(section, drifted[section] | test["managed"])


def apply_import_list(settings: Row) -> str:
    return standalone({"resources": {"importlist": {"Source": settings}}})


def indexer_settings(feed: str, implementation: str) -> Row:
    fields: Row = {
        "baseUrl": f"http://127.0.0.1:8384/{feed}",
        "apiPath": "/custom",
        "categories": ["Local", 100201],
    }
    if name == "sonarr":
        fields["animeCategories"] = "Recent"
    return {
        "implementation": implementation,
        "enableRss": False,
        "enableAutomaticSearch": False,
        "enableInteractiveSearch": False,
        "secretFiles": {"apiKey": fixture["keyFile"]},
        "fields": fields,
    }


if name != "prowlarr":
    with subtest("indexer categories follow each source"):
        feeds = {
            "East": indexer_settings("east", "Newznab"),
            "West": indexer_settings("west", "Torznab"),
        }
        declaration = {"resources": {"indexer": feeds}}
        assert "Created" in standalone(declaration)
        assert standalone(declaration) == "No changes"
        for feed, identifier in (("East", 100123), ("West", 100456)):
            fields = entry("indexer", feed)["fields"]
            values = {field["name"]: field.get("value") for field in fields}
            assert values["categories"] == [identifier, 100201], values["categories"]
            if name == "sonarr":
                assert values["animeCategories"] == [100300]

        partial = {"East": {"fields": {"categories": ["Local", 100201]}}}
        assert standalone({"resources": {"indexer": partial}}) == "No changes"

    with subtest("ambiguous or unavailable indexer categories stop planning"):
        for feed, label in (("east", "Shared"), ("missing", "Local")):
            invalid = indexer_settings(feed, "Newznab")
            invalid["fields"]["categories"] = label
            body = json.dumps({"resources": {"indexer": {"Invalid": invalid}}})
            machine.succeed(f"echo {shlex.quote(body)} > /run/choice.json")
            message = machine.fail(fixture["standalone"] + " 2>&1")
            assert "unknown or ambiguous" in message, message
        assert all(row["name"] != "Invalid" for row in rows("indexer"))

if "importlist" in resources:
    with subtest("import list filters use profiles and tags from the source"):
        # Use this instance as the source for a disabled list.
        source = resources["importlist"]["Apinix"] | {
            "implementation": f"{name.capitalize()}Import",
            "secretFiles": {"apiKey": fixture["keyFile"]},
            "fields": {
                "baseUrl": "http://127.0.0.1:8787",
                "profileIds": ["Apinix", 1],
                "tagIds": "unmanaged",
            },
        }
        if name == "sonarr":
            # The bundled source exposes one compatibility profile.
            source["fields"]["languageProfileIds"] = "Deprecated"
        assert "Created" in apply_import_list(source)
        assert apply_import_list(source) == "No changes"
        fields = entry("importlist", "Source")["fields"]
        filters = {field["name"]: field.get("value") for field in fields}
        assert filters["profileIds"] == [profile["id"], 1], filters["profileIds"]
        assert filters["tagIds"] == [restored["unmanaged"]], filters["tagIds"]
        if name == "sonarr":
            assert filters["languageProfileIds"] == [1], filters["languageProfileIds"]
        assert apply_import_list({"fields": {"tagIds": ["unmanaged"]}}) == "No changes"

with subtest("the first day of the week follows the .NET weekday numbering"):
    days = [
        "Sunday",
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ]
    for number, day in enumerate(days):
        check_choice("ui", "firstDayOfWeek", day, number)

if name in {"lidarr", "sonarr"}:
    with subtest("colon replacement modes round-trip by name"):
        check_choice("naming", "colonReplacementFormat", "Dash", 1)
        check_choice("naming", "colonReplacementFormat", "Smart", 4)
        if name == "sonarr":
            check_choice("naming", "colonReplacementFormat", "Custom", 5)

if name == "sonarr":
    with subtest("import list sync requires a tag only in keepAndTag mode"):
        current = read("importlist")
        assert current["listSyncTag"] == 0, current
        target = f"{urls['importlist']}/{current['id']}"
        invalid = json.dumps(current | {"listSyncLevel": "keepAndTag"})
        machine.fail(shlex.join([*curl, "-X", "PUT", "--json", invalid, target]))

        selected = {"listSyncLevel": "keepAndTag", "listSyncTag": tags()["retained"]}
        update("importlist", selected)
        check("importlist", selected)
        cleared = {"listSyncLevel": "disabled", "listSyncTag": 0}
        update("importlist", cleared)
        check("importlist", cleared)

    with subtest("sync tags resolve existing and newly declared labels"):
        for label in ("retained", "archived"):
            sync = {"listSyncLevel": "keepAndTag", "listSyncTag": label}
            config: Row = {"settings": {"importlist": sync}}
            if label == "archived":
                config["resources"] = {"tag": {label: {}}}

            before_sync = read("importlist")
            before_tags = tags()
            report = standalone(config, preview_only=True)
            assert "importlist.listSyncTag" in report, report
            assert ("Would create tag.archived" in report) == (label == "archived")
            assert read("importlist") == before_sync
            assert tags() == before_tags

            assert "importlist.listSyncTag" in standalone(config)
            check("importlist", sync | {"listSyncTag": tags()[label]})
            assert standalone(config) == "No changes"

        reset = {"settings": {"importlist": cleared}}
        assert "importlist.listSyncTag" in standalone(reset, preview_only=True)
        check("importlist", {"listSyncTag": tags()["archived"]})
        assert "importlist.listSyncTag" in standalone(reset)
        check("importlist", cleared)
        assert standalone(reset) == "No changes"

    with subtest("a missing sync tag leaves settings unchanged"):
        missing = {"listSyncLevel": "keepAndTag", "listSyncTag": "missing"}
        body = json.dumps({"settings": {"importlist": missing}})
        machine.succeed(f"echo {shlex.quote(body)} > /run/choice.json")
        message = machine.fail(fixture["standalone"] + " 2>&1")
        assert "Unknown tag" in message, message
        check("importlist", cleared)

    with subtest("multi-episode styles format a three-episode file"):
        pattern = "{Series Title}.S{season:00}E{episode:00}.{Episode Title}"
        update("naming", {"renameEpisodes": True, "standardEpisodeFormat": pattern})
        examples = [
            ("Extend", "S01E01-02-03"),
            ("Duplicate", "S01E01.S01E02.S01E03"),
            ("Repeat", "S01E01E02E03"),
            ("Scene", "S01E01-E02-E03"),
            ("Range", "S01E01-03"),
            ("PrefixedRange", "S01E01-E03"),
        ]
        for number, (style, expected) in enumerate(examples):
            check_choice("naming", "multiEpisodeStyle", style, number)
            url = urls["naming"] + "/examples"
            sample = json.loads(machine.succeed(shlex.join([*curl, url])))
            assert expected in sample["multiEpisodeExample"], (style, sample)
