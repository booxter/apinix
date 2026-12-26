// Share route matching with Compare without fetching other specs on API pages.
import { globSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { basename } from "node:path";
import { routes } from "./docs/assets/operations.js";

const [root, specs] = process.argv.slice(2);
const read = path => JSON.parse(readFileSync(path, "utf8"));

function keys(view, item) {
  if (view === "options" || view === "declarations") {
    return Object.keys(read(`${root}/${view}/${item.path}/fields.json`));
  }
  const suffix = view === "discovered" ? "discovered/" : "";
  const spec = read(`${specs}/api/${item.path}/${suffix}openapi.json`);
  return Array.from(routes(spec, item.version), route => route.key);
}

for (const directory of globSync(root + "/compare/*")) {
  const versions = read(directory + "/versions.json");
  const service = basename(directory);
  const releases = {};
  for (const item of versions) {
    const { path, packageVersion, version, original } = item;
    const id = path.slice(service.length + 1);
    item.id = id;
    releases[id] = { packageVersion, apiVersion: version, upstream: original };
  }
  const index = { service, releases };
  const views = ["upstream", "discovered"];
  if (versions[0].configured) {
    views.push("options", "declarations");
  }
  for (const view of views) {
    const sources = versions.filter(item => view !== "upstream" || item.original);
    const available = new Map();
    for (const item of sources) {
      for (const key of keys(view, item)) {
        if (!available.has(key)) {
          available.set(key, []);
        }
        available.get(key).push(item.id);
      }
    }
    if (sources.length) {
      const names = { discovered: "operations", upstream: "upstreamOperations" };
      index[names[view] ?? view] = Object.fromEntries(available);
    }
    const specific = [...available]
      .filter(([, ids]) => ids.length < sources.length)
      .map(([key, ids]) => [key, ids.map(id => service + "/" + id)]);
    writeFileSync(`${directory}/${view}.json`, JSON.stringify(Object.fromEntries(specific)));
  }
  mkdirSync(`${root}/api/${service}`, { recursive: true });
  writeFileSync(`${root}/api/${service}/availability.json`, JSON.stringify(index));
}
