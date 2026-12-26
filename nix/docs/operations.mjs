// Share route matching with Compare without fetching other specs on API pages.
import { globSync, readFileSync, writeFileSync } from "node:fs";
import { routes } from "./docs/assets/operations.js";

const root = process.argv[2];
const read = path => JSON.parse(readFileSync(path, "utf8"));

for (const directory of globSync(root + "/compare/*")) {
  const versions = read(directory + "/versions.json");
  for (const view of ["upstream", "discovered"]) {
    const releases = versions.filter(item => view === "discovered" || item.original);
    const suffix = view === "discovered" ? "discovered/" : "";
    const available = new Map();
    for (const item of releases) {
      const spec = read(`${root}/api/${item.path}/${suffix}openapi.json`);
      for (const { key } of routes(spec, item.version)) {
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
