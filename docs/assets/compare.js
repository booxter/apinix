import { changes } from "./changes.js";

const panel = document.querySelector("#comparison");
const root = new URL("../", import.meta.url);
const query = new URLSearchParams(location.search);

function element(tag, ...children) {
  const node = document.createElement(tag);
  node.append(...children);
  return node;
}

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

function group(path) {
  return path.split(" [")[0].split(".").slice(0, 2).join(".").replace(/^setup\..*/, "setup");
}

function reference(version, view) {
  return new URL(`${view}/${version}/`, root);
}

function link(label, url) {
  const anchor = element("a", label);
  anchor.href = url;
  return anchor;
}

function render(output, entries, urls, search, filter) {
  output.replaceChildren();
  if (!entries.length) {
    output.append("No configuration changes between these versions.");
    return;
  }
  const counts = ["Added", "Removed", "Changed"].map(status =>
    `${entries.filter(entry => entry.status === status).length} ${status.toLowerCase()}`);
  output.append(element("p", counts.join(" · ")));

  const term = search.trim().toLowerCase();
  const matches = entries.filter(item =>
    (!filter || item.status === filter) && item.path.toLowerCase().includes(term));
  if (!matches.length) {
    output.append("No changes match these filters.");
  }
  for (const [name, items] of Object.entries(Object.groupBy(matches, item => group(item.path)))) {
    output.append(element("h3", name));
    for (const { path, status, left, right, differences } of items) {
      const row = element("details", element("summary", status, " ", element("code", path)));
      for (const [index, side] of [left, right].entries()) {
        if (!side) {
          continue;
        }
        const anchor = name.replace(".", "-");
        const body = element("p", link(index ? "To" : "From", urls[index] + "#" + anchor));
        for (const key of differences) {
          body.append(element("br"), element("strong", key), " ", side[key] || "—");
        }
        row.append(body);
      }
      output.append(row);
    }
  }
}

async function start() {
  const versions = await read("versions.json");
  const items = versions.map(({ path, packageVersion, version }) =>
    [path, packageVersion + (version === null ? "" : " · v" + version)]);
  const to = choice("To", items, query.get("to"));
  const fallback = items.find(([path]) => path !== to.value)[0];
  const from = choice("From", items, query.get("from") ?? fallback);
  const swap = element("button", "⇄");
  swap.setAttribute("aria-label", "Swap versions");
  const view = choice("Reference", [
    ["options", "NixOS options"], ["declarations", "CLI config"],
  ], query.get("view"));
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
    const urls = [from, to].map(select => reference(select.value, view.value));
    filters.oninput = null;
    output.textContent = "Comparing…";
    try {
      const fields = await Promise.all(urls.map(url => read(new URL("fields.json", url))));
      if (current === revision) {
        const entries = changes(...fields);
        function display() {
          const params = new URLSearchParams({ from: from.value, to: to.value, view: view.value });
          if (search.value) {
            params.set("q", search.value);
          }
          if (filter.value) {
            params.set("status", filter.value);
          }
          history.replaceState(null, "", "?" + params);
          render(output, entries, urls, search.value, filter.value);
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
