const methods = new Set(["get", "put", "post", "delete", "options", "head", "patch", "trace"]);

export function operationKey(method, path, version) {
  // Only the selected API's prefix is interchangeable. Other numbered
  // routes can coexist in the same document.
  const prefix = "/api/v" + version;
  const route = version != null && (path === prefix || path.startsWith(prefix + "/"))
    ? "/api/v…" + path.slice(prefix.length) : path;
  return method.toUpperCase() + " " + route;
}

// Resolve local JSON pointers only. A recursive schema needs one pass through
// its fields, even when multiple branches refer to the same component.
function resolve(document, value, parents = new Set()) {
  const ref = value?.$ref;
  if (!ref?.startsWith("#/") || parents.has(ref)) {
    return value;
  }
  const target = ref.slice(2).split("/").reduce((node, part) =>
    node?.[decodeURIComponent(part).replaceAll("~1", "/").replaceAll("~0", "~")], document);
  if (target === undefined) {
    return value;
  }
  parents.add(ref);
  return resolve(document, target, parents);
}

const annotations = new Set(["title", "description", "example", "examples", "externalDocs", "xml"]);

function schemaFields(document, schema, prefix, facts, ancestors = new Set()) {
  const parents = new Set(ancestors);
  const field = resolve(document, schema, parents);
  const rules = [];
  for (const [key, value] of Object.entries(field).sort(([a], [b]) => a.localeCompare(b))) {
    if (annotations.has(key) || key.startsWith("x-")) {
      continue;
    }
    if (key === "properties") {
      for (const [name, child] of Object.entries(value)) {
        schemaFields(document, child, prefix + "." + name, facts, parents);
      }
    } else if (["anyOf", "oneOf", "allOf"].includes(key)) {
      value.forEach((child, index) =>
        schemaFields(document, child, prefix + " " + key + "[" + index + "]", facts, parents));
    } else if (["items", "additionalProperties", "not"].includes(key) && typeof value === "object") {
      schemaFields(document, value, prefix + (key === "items" ? "[]" : " " + key), facts, parents);
    } else {
      const normalized = Array.isArray(value) && ["required", "enum", "type"].includes(key)
        ? [...value].sort() : value;
      rules.push(key + " " + JSON.stringify(normalized));
    }
  }
  facts[prefix] = typeof field === "boolean" ? String(field) : rules.join(", ") || "Present";
}

function content(document, prefix, body, facts) {
  facts[prefix] = body.required ? "Required" : "Present";
  for (const [mime, media] of Object.entries(body.content ?? {})) {
    schemaFields(document, media.schema ?? {}, prefix + " " + mime, facts);
  }
}

function parameters(document, resource, operation) {
  // An operation can replace a shared parameter with the same name and location.
  const parameters = new Map();
  for (const entry of [...(resource.parameters ?? []), ...(operation.parameters ?? [])]) {
    const parameter = resolve(document, entry);
    parameters.set(parameter.in + " " + parameter.name, parameter);
  }
  return parameters;
}

export function operationSummary(document, resource, operation) {
  const summary = {};
  const inputs = parameters(document, resource, operation);
  if (inputs.size) {
    summary.Parameters = Array.from(inputs.values(), parameter =>
      `${parameter.name} (${parameter.in}${parameter.required ? ", required" : ""})`);
  }
  if (operation.requestBody) {
    const body = resolve(document, operation.requestBody);
    summary["Request body"] = Object.keys(body.content ?? {});
  }
  summary.Responses = Object.keys(operation.responses ?? {});
  return summary;
}

function describe(document, resource, operation) {
  const facts = operation.deprecated ? { Deprecated: "Yes" } : {};
  for (const [key, parameter] of parameters(document, resource, operation)) {
    content(document, key, parameter, facts);
    if (parameter.schema) {
      schemaFields(document, parameter.schema, key + " schema", facts);
    }
  }
  if (operation.requestBody) {
    content(document, "Request", resolve(document, operation.requestBody), facts);
  }
  for (const [status, response] of Object.entries(operation.responses ?? {})) {
    content(document, "Response " + status, resolve(document, response), facts);
  }
  return facts;
}

export function* routes(document, version) {
  for (const [path, entry] of Object.entries(document.paths)) {
    const resource = resolve(document, entry);
    for (const [method, operation] of Object.entries(resource)) {
      if (!methods.has(method)) {
        continue;
      }
      const key = operationKey(method, path, version);
      yield { key, resource, operation, path, method };
    }
  }
}

export function operations(document, version) {
  const result = {};
  for (const { key, resource, operation } of routes(document, version)) {
    result[key] = describe(document, resource, operation);
  }
  return result;
}
