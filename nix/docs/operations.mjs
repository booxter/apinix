// Share route matching with Compare without fetching other specs on API pages.
import { globSync, readFileSync, writeFileSync } from "node:fs";
import { routes } from "./docs/assets/operations.js";

const root = process.argv[2];
const read = path => JSON.parse(readFileSync(path, "utf8"));

function keys(view, item) {
  if (view === "options" || view === "declarations") {
    return Object.keys(read(`${root}/${view}/${item.path}/fields.json`));
  }
  const suffix = view === "discovered" ? "discovered/" : "";
  const spec = read(`${root}/api/${item.path}/${suffix}openapi.json`);
  return Array.from(routes(spec, item.version), route => route.key);
}

for (const directory of globSync(root + "/compare/*")) {
  const versions = read(directory + "/versions.json");
  const views = ["upstream", "discovered"];
  if (versions[0].configured) {
    views.push("options", "declarations");
  }
  for (const view of views) {
    const releases = versions.filter(item => view !== "upstream" || item.original);
    const available = new Map();
    for (const item of releases) {
      for (const key of keys(view, item)) {
        if (!available.has(key)) {
          available.set(key, []);
        }
        available.get(key).push(item.path);
      }
    }
    const specific = [...available].filter(([, paths]) => paths.length < releases.length);
    writeFileSync(`${directory}/${view}.json`, JSON.stringify(Object.fromEntries(specific)));
  }
}
