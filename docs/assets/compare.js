import { changes } from "./changes.js";
import { details, element } from "./details.js";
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
  const label = versionLabel(version);
  if (!api) {
    return { url, label, fields: data };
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
  return { url, label, endpoints, fields: operations(data, version.apiVersion) };
}

function link(label, url) {
  const anchor = element("a", label);
  anchor.href = url;
  return anchor;
}

function describe(row, item, refs, name) {
  row.append(...details(item, refs));
  const links = element("p");
  links.className = "change-links";
  for (const ref of refs.filter(ref => ref.fields[item.path])) {
    const anchor = ref.endpoints?.get(item.path).anchor ?? "#" + name.replace(".", "-");
    const reference = ref.endpoints ? "View in API reference" : "View in reference";
    const label = item.status === "Changed" ? "View " : reference + " · ";
    links.append(link(label + ref.label, ref.url + anchor));
  }
  const url = new URL(location.href);
  url.searchParams.set("change", item.path);
  links.append(link("Link to change", url));
  row.append(links);
}

function render(output, entries, refs, target) {
  const api = Boolean(refs[0].endpoints);
  output.replaceChildren();
  if (!entries.length) {
    output.append("No changes match these filters.");
    return;
  }
  const groups = Object.groupBy(entries, item => group(item.path, api));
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
      if (item.path === target) {
        row.open = true;
        requestAnimationFrame(() => row.scrollIntoView({ block: "start" }));
      }
    }
  }
}

function showComparison(output, refs, search, params) {
  const entries = changes(...refs.map(ref => ref.fields));
  const counts = element("div");
  counts.className = "change-counts";
  const results = element("div");
  output.replaceChildren(counts, results);
  function display() {
    history.replaceState(null, "", "?" + params);
    if (!entries.length) {
      results.textContent = refs[0].endpoints ? "No operation changes between these versions."
        : "No configuration changes between these versions.";
      return;
    }
    const term = search.value.trim().toLowerCase();
    const matches = entries.filter(item => item.path.toLowerCase().includes(term) ||
      item.differences.some(key => key.toLowerCase().includes(term)));
    const filter = params.get("status") ?? "";
    for (const button of counts.children) {
      const status = button.value;
      const total = status ? matches.filter(item => item.status === status).length : matches.length;
      button.textContent = status ? total + " " + status.toLowerCase() : "All " + total;
      button.setAttribute("aria-pressed", status === filter);
    }
    const visible = filter ? matches.filter(item => item.status === filter) : matches;
    render(results, visible, refs, params.get("change"));
  }

  function setFilter(name, value) {
    params.delete("change");
    if (value) {
      params.set(name, value);
    } else {
      params.delete(name);
    }
    display();
  }
  for (const status of ["", "Added", "Removed", "Changed"]) {
    const button = element("button");
    button.value = status;
    button.onclick = () => setFilter("status", status);
    counts.append(button);
  }
  counts.hidden = !entries.length;
  search.oninput = () => setFilter("search", search.value);
  display();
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
  search.value = query.get("search") ?? "";
  const filters = element("div", search);
  filters.className = "compare-controls";
  const output = element("section");
  output.setAttribute("aria-live", "polite");
  panel.replaceChildren(controls, filters, output);

  let revision = 0;
  async function update() {
    const current = ++revision;
    const pair = [from, to].map(select => versions[select.selectedIndex]);
    search.oninput = null;
    if (current > 1) {
      query.delete("change");
    }
    if (view.value === "upstream" && pair.some(item => !item.upstream)) {
      output.textContent = "Upstream API unavailable for this pair. Choose Discovered API.";
      return;
    }
    output.textContent = "Comparing…";
    try {
      const refs = await Promise.all(pair.map(item => reference(item, view.value)));
      if (current === revision) {
        query.set("from", from.value);
        query.set("to", to.value);
        query.set("view", view.value);
        showComparison(output, refs, search, query);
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
