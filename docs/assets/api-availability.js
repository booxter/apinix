import { routes } from "./operations.js";
import { availability, versionLabel } from "./availability.js";

// Annotate Scalar's in-memory copy only. Downloads keep the original document.
export async function annotatedDocument(compare) {
  const view = compare.searchParams.get("view");
  const target = compare.searchParams.get("to");
  const [spec, { versions, index }] = await Promise.all([
    fetch("./openapi.json").then(response => response.json()), availability(compare),
  ]);
  const available = view === "discovered" ? index.operations : index.upstreamOperations;
  const releases = versions.filter(item => view === "discovered" || item.upstream);
  const current = releases.find(item => item.path === target);
  for (const { key, operation } of routes(spec, current.apiVersion)) {
    const paths = available[key];
    if (!paths || paths.length === releases.length) {
      continue;
    }
    const names = releases.filter(item => paths.includes(item.id)).map(versionLabel);
    const other = releases.find(item => !paths.includes(item.id));
    const url = new URL(compare);
    url.searchParams.set("from", other.path);
    url.searchParams.set("search", key);
    const note = `**Available in ${names.join(", ")} only** · [Compare versions](${url})`;
    operation.description = note + "\n\n" + (operation.description ?? "");
  }
  return spec;
}
