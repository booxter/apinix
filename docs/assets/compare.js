import { changes } from "./changes.js";
import { element, operationTables } from "./details.js";
import { availability, versionLabel } from "./availability.js";
import { operations, operationSummary, routes } from "./operations.js";

const panel = document.querySelector("#comparison");
const root = new URL("../", import.meta.url);
const query = new URLSearchParams(location.search);

function choice(name, items, selected) {
  const select = element("select");
  select.setAttribute("aria-label", name);
  for (const [value, label] of items) {
    select.add(new Option(label, value, false, value === selected));
  }
  return select;
}

async function read(url) {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(response.statusText);
  }
  return response.json();
}

function group(path, api) {
  if (api) {
    return path.split(" ")[0];
  }
  return path.split(" [")[0].split(".").slice(0, 2).join(".").replace(/^setup\..*/, "setup");
}

async function reference(version, view) {
  const api = view === "upstream" || view === "discovered";
  const folder = api ? "api" : view;
  const suffix = view === "discovered" ? "discovered/" : "";
  const url = new URL(`${folder}/${version.path}/${suffix}`, root);
  const data = await read(new URL(api ? "openapi.json" : "fields.json", url));
  if (!api) {
    return { url, version, fields: data };
  }
  // Scalar scopes operation anchors to the document and its first tag.
  const endpoints = new Map();
  for (const { key, resource, operation, method, path } of routes(data, version.apiVersion)) {
    const tag = operation.tags?.[0];
    const group = tag ? "tag/" + tag.toLowerCase() + "/" : "";
    endpoints.set(key, {
      anchor: "#api-1/" + group + method.toUpperCase() + path,
      summary: () => operationSummary(data, resource, operation),
    });
  }
  return { url, version, endpoints, fields: operations(data, version.apiVersion) };
}

function link(label, url) {
  const anchor = element("a", label);
  anchor.href = url;
  return anchor;
}

function describe(row, item, refs, name) {
  if (refs[0].endpoints && item.status !== "Changed") {
    const ref = refs[item.left ? 0 : 1];
    const endpoint = ref.endpoints.get(item.path);
    const list = element("dl");
    for (const [label, values] of Object.entries(endpoint.summary())) {
      list.append(element("dt", label), element("dd", values.join(", ")));
    }
    const label = "View in API reference · " + versionLabel(ref.version);
    row.append(list, element("p", link(label, ref.url + endpoint.anchor)));
    return;
  }
  if (refs[0].endpoints) {
    const versions = refs.map(ref => versionLabel(ref.version));
    const links = refs.map((ref, index) =>
      link("View " + versions[index], ref.url + ref.endpoints.get(item.path).anchor));
    row.append(...operationTables(item, versions), element("p", links[0], " · ", links[1]));
    return;
  }
  if (item.path !== name) {
    row.append(element("p", element("code", item.path)));
  }
  for (const [index, side] of [item.left, item.right].entries()) {
    if (!side) {
      continue;
    }
    const { url, version } = refs[index];
    const anchor = "#" + name.replace(".", "-");
    const label = (index ? "To " : "From ") + versionLabel(version);
    const body = element("p", link(label, url + anchor));
    for (const key of item.differences) {
      const value = side[key];
      const text = typeof value === "string" ? value : JSON.stringify(value);
      body.append(element("br"), element("strong", key), " ", text || "—");
    }
    row.append(body);
  }
}

function render(output, entries, refs, search, filter) {
  const api = Boolean(refs[0].endpoints);
  output.replaceChildren();
  if (!entries.length) {
    output.append(api ? "No operation changes between these versions."
      : "No configuration changes between these versions.");
    return;
  }
  const counts = ["Added", "Removed", "Changed"].map(status =>
    `${entries.filter(entry => entry.status === status).length} ${status.toLowerCase()}`);
  output.append(element("p", counts.join(" · ")));

  const term = search.trim().toLowerCase();
  const matches = entries.filter(item =>
    (!filter || item.status === filter) &&
    (item.path.toLowerCase().includes(term) || item.differences.some(key => key.toLowerCase().includes(term))));
  if (!matches.length) {
    output.append("No changes match these filters.");
  }
  const groups = Object.groupBy(matches, item => group(item.path, api));
  for (const [name, items] of Object.entries(groups)) {
    output.append(element("h3", name));
    for (const item of items) {
      const path = !api && item.path.startsWith(name + ".")
        ? item.path.slice(name.length + 1) : item.path;
      const row = element("details", element("summary", item.status, " ", element("code", path)));
      row.dataset.change = item.status;
      // A single response can contain hundreds of nested fields.
      row.addEventListener("toggle", () => describe(row, item, refs, name), { once: true });
      output.append(row);
    }
  }
}

async function start() {
  const { versions, index } = await availability(location);
  const items = versions.map(item => [item.path, versionLabel(item)]);
  const to = choice("To", items, query.get("to"));
  const fallback = items.find(([path]) => path !== to.value)[0];
  const from = choice("From", items, query.get("from") ?? fallback);
  const swap = element("button", "⇄");
  swap.setAttribute("aria-label", "Swap versions");
  const views = [];
  if (index.options) {
    views.push(["options", "NixOS options"], ["declarations", "CLI config"]);
  }
  if (index.upstreamOperations) {
    views.push(["upstream", "Upstream API"]);
  }
  views.push(["discovered", "Discovered API"]);
  const view = choice("Reference", views, query.get("view"));
  const controls = element("div", element("label", "From ", from), swap,
    element("label", "To ", to), view);
  controls.className = "compare-controls";
  const search = element("input");
  search.type = "search";
  search.placeholder = "Search changes";
  search.setAttribute("aria-label", search.placeholder);
  search.value = query.get("q") ?? "";
  const filter = choice("Change type", [
    ["", "All changes"], ["Added", "Added"], ["Removed", "Removed"], ["Changed", "Changed"],
  ], query.get("status"));
  const filters = element("div", search, filter);
  filters.className = "compare-controls";
  const output = element("section");
  output.setAttribute("aria-live", "polite");
  panel.replaceChildren(controls, filters, output);

  let revision = 0;
  async function update() {
    const current = ++revision;
    const pair = [from, to].map(select => versions[select.selectedIndex]);
    filters.oninput = null;
    if (view.value === "upstream" && pair.some(item => !item.upstream)) {
      output.textContent = "Upstream API unavailable for this pair. Choose Discovered API.";
      return;
    }
    output.textContent = "Comparing…";
    try {
      const refs = await Promise.all(pair.map(item => reference(item, view.value)));
      if (current === revision) {
        const entries = changes(...refs.map(ref => ref.fields));
        function display() {
          const params = new URLSearchParams({ from: from.value, to: to.value, view: view.value });
          if (search.value) {
            params.set("q", search.value);
          }
          if (filter.value) {
            params.set("status", filter.value);
          }
          history.replaceState(null, "", "?" + params);
          render(output, entries, refs, search.value, filter.value);
        }
        filters.oninput = display;
        display();
      }
    } catch {
      if (current === revision) {
        output.textContent = "Could not load this comparison. Reload to try again.";
      }
    }
  }
  swap.onclick = () => {
    [from.value, to.value] = [to.value, from.value];
    update();
  };
  controls.onchange = update;
  await update();
}

start().catch(() => {
  panel.textContent = "Could not load versions. Reload to try again.";
});
