import { routes } from "./operations.js";
import { versionLabel } from "./availability.js";

// Annotate Scalar's in-memory copy only. Downloads keep the original document.
export async function annotatedDocument(compare) {
  const view = compare.searchParams.get("view");
  const target = compare.searchParams.get("to");
  const [spec, versions, available] = await Promise.all([
    "./openapi.json", new URL("versions.json", compare), new URL(view + ".json", compare),
  ].map(async url => (await fetch(url)).json()));
  const releases = versions.filter(item => view === "discovered" || item.original);
  const current = releases.find(item => item.path === target);
  for (const { key, operation } of routes(spec, current.version)) {
    const paths = available[key];
    if (!paths) {
      continue;
    }
    const names = releases.filter(item => paths.includes(item.path)).map(versionLabel);
    const other = releases.find(item => !paths.includes(item.path));
    const url = new URL(compare);
    url.searchParams.set("from", other.path);
    url.searchParams.set("q", key);
    const note = `**Available in ${names.join(", ")} only** · [Compare versions](${url})`;
    operation.description = note + "\n\n" + (operation.description ?? "");
  }
  return spec;
}
