// Keep ordinary links available without JavaScript and let MkDocs resolve
// them relative to the deployment path before building the selector.
for (const group of document.querySelectorAll(".package-versions")) {
  const select = document.createElement("select");
  select.setAttribute("aria-label", "Package version");
  for (const link of group.querySelectorAll("a")) {
    const current = link.textContent === group.dataset.version;
    select.add(new Option(link.textContent, link.href, current, current));
  }
  select.addEventListener("change", () => location.assign(select.value));
  group.replaceChildren("Package ", select);
}
