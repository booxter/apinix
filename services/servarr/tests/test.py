# ruff: noqa: F821
# The NixOS test driver provides machine and subtest.
import json
import shlex

machine.wait_for_unit("multi-user.target")
fixture = json.loads(machine.succeed("cat /etc/test.json"))
name = fixture["name"]
if machine.execute(f"systemctl is-failed --quiet apinix-{name}")[0] == 0:
    raise RuntimeError(machine.succeed(f"journalctl -b -u apinix-{name} --no-pager"))
urls = fixture["urls"]
sections = fixture["sections"]
curl = ["curl", "-fsS", "-H", f"X-Api-Key: {fixture['key']}"]
apply_settings = f"systemctl start apinix-{name}"
preview = f"apinix-{name}-preview"
collections = fixture["collections"]
resources = fixture["resources"]
tag_url = collections["tag"]


def rows(resource):
    return json.loads(machine.succeed(shlex.join([*curl, collections[resource]])))


def check_quality():
    quality, expected = next(iter(resources["qualitydefinition"].items()))
    (row,) = [
        entry
        for entry in rows("qualitydefinition")
        if entry["quality"]["name"] == quality
    ]
    assert row["title"] == expected["title"], row
    (profile,) = [
        entry for entry in rows("qualityprofile") if entry["name"] == "Apinix"
    ]
    (selected,) = [
        item
        for item in profile["items"]
        if (item.get("quality") or item)["id"] == profile["cutoff"]
    ]
    assert selected["allowed"], selected
    (custom,) = [
        entry for entry in rows("customformat") if entry["name"] == "Preferred"
    ]
    (score,) = [
        item for item in profile["formatItems"] if item["format"] == custom["id"]
    ]
    assert score["score"] == 42, score
    return profile


def check_root():
    path, expected = next(iter(resources["rootfolder"].items()))
    (root,) = [row for row in rows("rootfolder") if row["path"] == path]
    assert root["accessible"], root
    for field, value in expected.items():
        if field.endswith("Profile"):
            profile = field.removeprefix("default").lower()
            (selected,) = [entry for entry in rows(profile) if entry["name"] == value]
            assert root[field + "Id"] == selected["id"], root
        else:
            assert root[field] == value, (field, root)
    return root


def tags():
    entries = rows("tag")
    result = {row["label"]: row["id"] for row in entries}
    assert len(result) == len(entries), entries
    return result


def read(section):
    return json.loads(machine.succeed(shlex.join([*curl, urls[section]])))


def update(section, changes):
    current = read(section)
    target = f"{urls[section]}/{current['id']}"
    body = json.dumps(current | changes)
    machine.succeed(shlex.join([*curl, "-X", "PUT", "--json", body, target]))


def check(section, expected):
    actual = read(section)
    for field, value in expected.items():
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
        profile = check_quality()

with subtest("providers match their live implementation templates"):
    for resource in fixture["providers"]:
        (provider,) = [row for row in rows(resource) if row["name"] == "Apinix"]
        expected = resources[resource]["Apinix"]
        assert provider["implementation"] == expected["implementation"], resource
        values = {field["name"]: field.get("value") for field in provider["fields"]}
        for field, value in expected.get("fields", {}).items():
            assert values[field] == value, (resource, field)

with subtest("a second run leaves the server converged"):
    machine.succeed(apply_settings)
    assert tags() == original
    assert machine.succeed(preview).strip() == "No changes"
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

    if "qualityprofile" in resources:
        (score,) = [
            item for item in profile["formatItems"] if item["name"] == "Preferred"
        ]
        score["score"] = 3
        target = f"{collections['qualityprofile']}/{profile['id']}"
        machine.succeed(
            shlex.join([*curl, "-X", "PUT", "--json", json.dumps(profile), target])
        )
        expected_changes.add("qualityprofile.Apinix")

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
    for section in sections:
        assert read(section) == drifted[section], section

with subtest("reconciliation preserves unmanaged fields"):
    machine.succeed(apply_settings)
    if "rootfolder" in resources:
        assert check_root()["id"] == root["id"]
    if "qualityprofile" in resources:
        check_quality()
    for section, test in sections.items():
        check(section, drifted[section] | test["managed"])
    assert machine.succeed(preview).strip() == "No changes"

with subtest("preview and restore a missing tag without disturbing other tags"):
    target = f"{tag_url}/{original['apinix-test']}"
    machine.succeed(shlex.join([*curl, "-X", "DELETE", target]))
    body = json.dumps({"label": "unmanaged"})
    machine.succeed(shlex.join([*curl, "--json", body, tag_url]))
    before = tags()
    assert "apinix-test" not in before and "unmanaged" in before
    assert machine.succeed(preview).strip() == "Would create tag.apinix-test"
    assert tags() == before

    machine.succeed(apply_settings)
    restored = tags()
    assert "apinix-test" in restored
    assert restored == before | {"apinix-test": restored["apinix-test"]}
    assert machine.succeed(preview).strip() == "No changes"

with subtest("settings and tags persist across restart"):
    machine.succeed(f"systemctl restart {name}")
    machine.wait_until_succeeds(shlex.join([*curl, urls["ui"]]))
    assert tags() == restored
    if "qualitydefinition" in resources:
        check_quality()
    if "rootfolder" in resources:
        check_root()
    for section, test in sections.items():
        check(section, drifted[section] | test["managed"])
