import assert from "node:assert/strict";
import { changes } from "./changes.js";
import { operations } from "./operations.js";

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

const v3 = operations({ paths: {
  "/api/v3/items": { parameters: [], get: {}, post: {} },
  "/api/v30/items": { get: {} },
} }, 3);
const v5 = operations({ paths: {
  "/api/v5/items": { get: {}, delete: {} },
  "/api/v30/items": { get: {} },
} }, 5);
assert.deepEqual(changes(v3, v5).map(item => [item.path, item.status]), [
  ["DELETE /api/v…/items", "Added"],
  ["POST /api/v…/items", "Removed"],
]);
