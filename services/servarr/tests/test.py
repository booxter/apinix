# ruff: noqa: F821
# The NixOS test driver provides machine and subtest.
import json
import shlex

machine.wait_for_unit("multi-user.target")
fixture = json.loads(machine.succeed("cat /etc/test.json"))
name = fixture["name"]
url = fixture["url"]
test = fixture["test"]
curl = ["curl", "-fsS", "-H", f"X-Api-Key: {fixture['key']}"]
apply_settings = f"systemctl start apinix-{name}"
preview = f"apinix-{name}-preview"


def read_settings():
    return json.loads(machine.succeed(shlex.join([*curl, url])))


def assert_settings(expected):
    actual = read_settings()
    for field, value in expected.items():
        assert actual[field] == value, (field, actual[field], value)
    return actual


with subtest("boot applies the declared settings"):
    initial = assert_settings(test["managed"])

with subtest("a second run leaves the server converged"):
    machine.succeed(apply_settings)
    assert machine.succeed(preview).strip() == "No changes"
    assert read_settings() == initial

with subtest("preview detects drift without writing"):
    changes = test["drift"] | test["unmanaged"]
    target = f"{url}/{initial['id']}"
    body = json.dumps(initial | changes)
    machine.succeed(shlex.join([*curl, "-X", "PUT", "--json", body, target]))
    report = machine.succeed(preview)
    for field in test["drift"]:
        assert field in report
    assert_settings(changes)

with subtest("reconciliation preserves unmanaged changes"):
    machine.succeed(apply_settings)
    settings = assert_settings(test["managed"] | test["unmanaged"])

with subtest("settings persist across restart"):
    machine.succeed(f"systemctl restart {name}")
    machine.wait_until_succeeds(shlex.join([*curl, url]))
    assert read_settings() == settings
