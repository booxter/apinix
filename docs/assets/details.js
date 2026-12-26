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

function table(caption, versions, rows) {
  const columns = ["Field", ...versions];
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
  const keys = new Set([...Object.keys(left ?? {}), ...Object.keys(right ?? {})]);
  const changed = [...keys].filter(key => JSON.stringify(left?.[key]) !== JSON.stringify(right?.[key]));
  return [left, right].map(side => {
    if (!side) {
      return "—";
    }
    const rules = changed.filter(key => key in side).map(key => ruleText(key, side[key]));
    return rules.join(" · ") || (left && right ? "—" : "Available");
  });
}

export function operationTables(item, versions) {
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
