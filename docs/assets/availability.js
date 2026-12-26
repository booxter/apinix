function badge(target, paths, versions) {
  if (!paths) {
    return;
  }
  const label = document.createElement("span");
  label.className = "availability";
  const names = versions.filter(item => paths.includes(item.path)).map(item =>
    item.packageVersion + (item.version === null ? "" : " · v" + item.version));
  label.textContent = names.length === 1 ? names[0] + " only" : names.join(", ");
  target.after(label);
}

export async function annotate(compare) {
  const view = compare.searchParams.get("view");
  const [versions, available] = await Promise.all(["versions", view].map(async file =>
    (await fetch(new URL(file + ".json", compare))).json()));
  let group;
  for (const node of document.querySelectorAll("article :is(h2, h3, details, tbody tr)")) {
    if (node.matches("h2, h3")) {
      group = node.id.replace("-", ".");
      if (available[group]) {
        badge(node.querySelector("code"), available[group], versions);
      }
      continue;
    }
    const summary = node.closest("details")?.querySelector("summary");
    const prefix = summary ? group + " [" + summary.firstChild.textContent + "]" : group;
    if (node.matches("details")) {
      badge(summary.firstChild, available[prefix], versions);
      continue;
    }
    for (const code of node.querySelectorAll("td:first-child > code")) {
      badge(code, available[prefix + "." + code.textContent], versions);
    }
  }
}
