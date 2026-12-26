import assert from "node:assert/strict";
import { changes } from "./changes.js";

const old = {
  group: {},
  enabled: { Type: "boolean", Default: "false" },
  mode: { Constraints: "Required on creation" },
};
const current = {
  enabled: { Type: "boolean", Default: "true" },
  mode: { Constraints: "Required" },
  port: { Type: "integer" },
};
assert.deepEqual(changes(old, old), []);
assert.deepEqual(changes(old, current).map(({ path, status, differences }) =>
  [path, status, differences]), [
  ["enabled", "Changed", ["Default"]],
  ["group", "Removed", []],
  ["mode", "Changed", ["Constraints"]],
  ["port", "Added", ["Type"]],
]);
