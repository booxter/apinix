import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { routes } from "./operations.js";

const [root, specs, registry] = process.argv.slice(2);
const read = path => JSON.parse(readFileSync(path, "utf8"));

function record(index, key, id) {
  (index[key] ??= []).push(id);
}

function addOperations(index, file, id, version) {
  for (const { key } of routes(read(file), version)) {
    record(index, key, id);
  }
}

for (const [service, { configured, releases }] of Object.entries(read(registry))) {
  const index = { service, releases: {}, operations: {} };
  for (const { id, ...release } of releases) {
    index.releases[id] = release;
    const folder = `${specs}/api/${service}/${id}`;
    addOperations(index.operations, folder + "/discovered/openapi.json", id, release.apiVersion);
    if (release.upstream) {
      index.upstreamOperations ??= {};
      addOperations(index.upstreamOperations, folder + "/openapi.json", id, release.apiVersion);
    }
    if (configured) {
      for (const view of ["options", "declarations"]) {
        index[view] ??= {};
        const fields = read(`${root}/${view}/${service}/${id}/fields.json`);
        for (const key of Object.keys(fields)) {
          record(index[view], key, id);
        }
      }
    }
  }
  mkdirSync(`${root}/api/${service}`, { recursive: true });
  writeFileSync(`${root}/api/${service}/availability.json`, JSON.stringify(index));
}
