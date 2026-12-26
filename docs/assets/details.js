import { changedKeys } from "./changes.js";

export function element(tag, ...children) {
  const node = document.createElement(tag);
  node.append(...children);
  return node;
}

function valueText(value) {
  if (value === undefined) {
    return "—";
  }
  if (Array.isArray(value)) {
    return value.map(valueText).join(", ") || "Empty list";
  }
  if (value && typeof value === "object") {
    return Object.entries(value).map(([key, item]) => ruleText(key, item)).join(" · ");
  }
  return value === "" ? "Empty string" : String(value);
}

const bounds = { minimum: "≥", maximum: "≤", minItems: "Min items", maxItems: "Max items" };

function ruleText(key, value) {
  if (key === "requiredParameter" || (key === "required" && typeof value === "boolean")) {
    return value ? "Required" : "Optional";
  }
  if (key === "type") {
    return valueText(value);
  }
  const label = bounds[key] ?? key.replace(/([A-Z])/g, " $1").toLowerCase();
  return label + " " + valueText(value);
}

function table(caption, versions, rows, firstColumn = "Field") {
  const columns = [firstColumn, ...versions];
  const heading = columns.map(label => element("th", label));
  const body = rows.map(([label, ...values]) => {
    const cells = values.map((value, index) => {
      const cell = element("td", value);
      cell.dataset.version = versions[index];
      return cell;
    });
    return element("tr", element("th", element("code", label)), ...cells);
  });
  return element("table", element("caption", caption),
    element("thead", element("tr", ...heading)), element("tbody", ...body));
}

function fieldValues(left, right) {
  const changed = changedKeys(left, right);
  return [left, right].map(side => {
    if (!side) {
      return "—";
    }
    const rules = changed.filter(key => key in side).map(key => ruleText(key, side[key]));
    return rules.join(" · ") || (left && right ? "—" : "Available");
  });
}

function operationTables(item, versions) {
  const sections = new Map();
  for (const key of item.differences) {
    const left = item.left[key];
    const right = item.right[key];
    const { section, label } = left ?? right;
    if (!sections.has(section)) {
      sections.set(section, []);
    }
    sections.get(section).push([label, ...fieldValues(left?.rules, right?.rules)]);
  }
  return Array.from(sections, ([name, rows]) => table(name, versions, rows));
}

function summary(entries) {
  const list = element("dl");
  for (const [label, value] of entries) {
    list.append(element("dt", label), element("dd", value));
  }
  return list;
}

function setting(key, side) {
  if (key === "required") {
    return side.required ? "Required" : "Optional";
  }
  // JSON null denotes a required NixOS option. The string "null" is a Nix default.
  if (key === "default" && side.default === null) {
    return "Required";
  }
  return valueText(side[key]);
}

export function details(item, refs) {
  const versions = refs.map(ref => ref.label);
  const api = refs[0].endpoints;
  if (api && item.status === "Changed") {
    return operationTables(item, versions);
  }
  if (api) {
    const endpoint = (item.left ? refs[0] : refs[1]).endpoints.get(item.path);
    return [summary(Object.entries(endpoint.summary()).map(([key, values]) =>
      [key, values.join(", ")]))];
  }
  const labels = { enum: "Allowed values", required: "Requirement", onCreate: "On creation" };
  const sides = [item.left, item.right].filter(Boolean);
  const rows = item.differences.map(key => {
    const words = key.replace(/([A-Z])/g, " $1").toLowerCase();
    const label = labels[key] ?? words[0].toUpperCase() + words.slice(1);
    return [label, ...sides.map(side => setting(key, side))];
  });
  if (!rows.length) {
    return [];
  }
  return [sides.length === 1 ? summary(rows) : table(item.path, versions, rows, "Setting")];
}
