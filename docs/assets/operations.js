const methods = new Set(["get", "put", "post", "delete", "options", "head", "patch", "trace"]);

export function operationKey(method, path, version) {
  // Only the selected API's prefix is interchangeable. Other numbered
  // routes can coexist in the same document.
  const prefix = "/api/v" + version;
  const route = version != null && (path === prefix || path.startsWith(prefix + "/"))
    ? "/api/v…" + path.slice(prefix.length) : path;
  return method.toUpperCase() + " " + route;
}

export function operations(document, version) {
  const result = {};
  for (const [path, resource] of Object.entries(document.paths)) {
    for (const [method, operation] of Object.entries(resource)) {
      if (!methods.has(method)) {
        continue;
      }
      const key = operationKey(method, path, version);
      result[key] = operation.deprecated ? { Deprecated: "Yes" } : {};
    }
  }
  return result;
}
