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
assert.deepEqual(changes({ mode: { choices: ["a"] } }, { mode: { choices: ["a"] } }), []);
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

function contract(type, required) {
  const item = { $ref: "#/components/schemas/Item" };
  const content = { "application/json": { schema: item } };
  return operations({
    components: { schemas: { Item: {
      properties: { name: { type }, child: item },
    } } },
    paths: { "/items": {
      parameters: [{ in: "query", name: "expand", required }],
      post: { requestBody: { content }, responses: { 200: { content } } },
    } },
  });
}

const [change] = changes(contract("string", false), contract("integer", true));
assert.deepEqual(change.differences.map(key => change.right[key].label).sort(),
  ["name", "name", "query expand"]);
assert.deepEqual(changes(contract("integer", true), contract("integer", true)), []);
