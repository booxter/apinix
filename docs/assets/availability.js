export function versionLabel(item) {
  return item.packageVersion + (item.version === null ? "" : " · v" + item.version);
}

export function matrix(compare, versions, paths, key) {
  const dialog = document.createElement("dialog");
  dialog.className = "version-matrix";
  dialog.setAttribute("aria-label", "Version availability");
  const title = document.createElement("strong");
  title.textContent = key;
  dialog.append(title);
  for (const item of versions) {
    const row = document.createElement("p");
    const present = paths.includes(item.path);
    row.append(versionLabel(item), present ? " · Available" : " · Absent");
    if (item.path !== compare.searchParams.get("to")) {
      const url = new URL(compare);
      url.searchParams.set("from", item.path);
      url.searchParams.set("q", key);
      const link = document.createElement("a");
      link.href = url;
      link.textContent = "Compare";
      row.append(" · ", link);
    }
    dialog.append(row);
  }
  const close = document.createElement("button");
  close.textContent = "Close";
  close.onclick = () => dialog.close();
  dialog.onclose = () => dialog.remove();
  dialog.append(close);
  document.body.append(dialog);
  dialog.showModal();
}

function badge(target, key, { available, versions, compare }) {
  const paths = available[key];
  if (!paths) {
    return;
  }
  const label = document.createElement("button");
  label.className = "availability";
  const names = versions.filter(item => paths.includes(item.path)).map(versionLabel);
  label.onclick = () => matrix(compare, versions, paths, key);
  label.textContent = names.length === 1 ? names[0] + " only" : names.join(", ");
  target.after(label);
}

function addFilter() {
  const toggle = document.createElement("input");
  toggle.type = "checkbox";
  const label = document.createElement("label");
  label.append(toggle, " Show only version-specific fields");
  document.querySelector("article .service-nav").after(label);
  toggle.onchange = () => {
    for (const node of document.querySelectorAll("article :is(tbody tr, details, table)")) {
      node.hidden = toggle.checked && !node.querySelector(".availability");
    }
    let hide = false;
    for (const node of document.querySelectorAll("article :is(h2, h3, p)")) {
      if (node.matches("h2")) {
        hide = false;
      } else if (node.matches("h3")) {
        hide = toggle.checked && !hasSpecificFields(node);
      }
      node.hidden = hide;
    }
  };
}

function hasSpecificFields(heading) {
  for (let node = heading; node && !node.matches("h2"); node = node.nextElementSibling) {
    if (node !== heading && node.matches("h3")) {
      break;
    }
    if (node.querySelector(".availability")) {
      return true;
    }
  }
  return false;
}

export async function annotate(compare) {
  const view = compare.searchParams.get("view");
  const [versions, available] = await Promise.all(["versions", view].map(async file =>
    (await fetch(new URL(file + ".json", compare))).json()));
  const context = { available, versions, compare };
  let group;
  for (const node of document.querySelectorAll("article :is(h2, h3, details, tbody tr)")) {
    if (node.matches("h2, h3")) {
      group = node.id.replace("-", ".");
      if (available[group]) {
        badge(node.querySelector("code"), group, context);
      }
      continue;
    }
    const summary = node.closest("details")?.querySelector("summary");
    const prefix = summary ? group + " [" + summary.firstChild.textContent + "]" : group;
    if (node.matches("details")) {
      badge(summary.firstChild, prefix, context);
      continue;
    }
    for (const code of node.querySelectorAll("td:first-child > code")) {
      badge(code, prefix + "." + code.textContent, context);
    }
  }
  if (document.querySelector("article .availability")) {
    addFilter();
  }
}
