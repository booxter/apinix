# ruff: noqa: F821
# The NixOS test driver provides machine and subtest.
import json
import shlex

machine.wait_for_unit("multi-user.target")
fixture = json.loads(machine.succeed("cat /etc/test.json"))
name = fixture["name"]
url = fixture["url"]
sections = fixture["sections"]
curl = ["curl", "-fsS", "-H", f"X-Api-Key: {fixture['key']}"]
apply_settings = f"systemctl start apinix-{name}"
preview = f"apinix-{name}-preview"


def read(section):
    return json.loads(machine.succeed(shlex.join([*curl, f"{url}/{section}"])))


def update(section, changes):
    current = read(section)
    target = f"{url}/{section}/{current['id']}"
    body = json.dumps(current | changes)
    machine.succeed(shlex.join([*curl, "-X", "PUT", "--json", body, target]))


def check(section, expected):
    actual = read(section)
    for field, value in expected.items():
        assert actual[field] == value, (section, field, actual[field], value)
    return actual


with subtest("boot applies all declared sections"):
    initial = {
        section: check(section, test["managed"]) for section, test in sections.items()
    }

with subtest("a second run leaves the server converged"):
    machine.succeed(apply_settings)
    assert machine.succeed(preview).strip() == "No changes"
    for section in sections:
        assert read(section) == initial[section]

with subtest("preview reports drift across sections without writing"):
    for section, test in sections.items():
        update(section, test["drift"] | test["unmanaged"])

    # Prowlarr has only two writable sections, both declared above.
    if name != "prowlarr":
        update("indexer", {"retention": 27})
        untouched = check("indexer", {"retention": 27})

    report = machine.succeed(preview)
    for section, test in sections.items():
        for field in test["drift"]:
            assert f"{section}.{field}" in report
        check(section, test["drift"] | test["unmanaged"])

with subtest("reconciliation preserves unmanaged fields and sections"):
    machine.succeed(apply_settings)
    expected = {}
    for section, test in sections.items():
        expected[section] = check(section, test["managed"] | test["unmanaged"])
    if name != "prowlarr":
        assert read("indexer") == untouched

with subtest("settings persist across restart"):
    machine.succeed(f"systemctl restart {name}")
    machine.wait_until_succeeds(shlex.join([*curl, f"{url}/ui"]))
    for section in sections:
        assert read(section) == expected[section]
