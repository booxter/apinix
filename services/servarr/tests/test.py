# ruff: noqa: F821
# The NixOS test driver provides machine and subtest.
import json
import shlex

machine.wait_for_unit("multi-user.target")
fixture = json.loads(machine.succeed("cat /etc/test.json"))
name = fixture["name"]
urls = fixture["urls"]
sections = fixture["sections"]
curl = ["curl", "-fsS", "-H", f"X-Api-Key: {fixture['key']}"]
apply_settings = f"systemctl start apinix-{name}"
preview = f"apinix-{name}-preview"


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

with subtest("a second run leaves the server converged"):
    machine.succeed(apply_settings)
    assert machine.succeed(preview).strip() == "No changes"
    for section in sections:
        assert read(section) == initial[section]

with subtest("preview reports drift across sections without writing"):
    drifted = {}
    for section, test in sections.items():
        update(section, test["drift"])
        drifted[section] = check(section, test["drift"])

    report = machine.succeed(preview)
    assert report.startswith("Would update "), report
    assert set(report.removeprefix("Would update ").strip().split(", ")) == {
        f"{section}.{field}"
        for section, test in sections.items()
        for field in test["drift"]
    }
    for section in sections:
        assert read(section) == drifted[section], section

with subtest("reconciliation preserves unmanaged fields"):
    machine.succeed(apply_settings)
    for section, test in sections.items():
        check(section, drifted[section] | test["managed"])
    assert machine.succeed(preview).strip() == "No changes"

with subtest("settings persist across restart"):
    machine.succeed(f"systemctl restart {name}")
    machine.wait_until_succeeds(shlex.join([*curl, urls["ui"]]))
    for section, test in sections.items():
        check(section, drifted[section] | test["managed"])
