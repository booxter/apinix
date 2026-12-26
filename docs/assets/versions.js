// Keep ordinary links available without JavaScript and let MkDocs resolve
// them relative to the deployment path before building the selector.
for (const group of document.querySelectorAll(".version-choice")) {
  const links = group.querySelectorAll("a");
  if (links.length < 2) continue;

  const select = document.createElement("select");
  select.setAttribute("aria-label", `${group.dataset.label} version`);
  for (const link of links) {
    const current = link.textContent === group.dataset.version;
    select.add(new Option(link.textContent, link.href, current, current));
  }
  select.addEventListener("change", () => location.assign(select.value));
  group.replaceChildren(`${group.dataset.label} `, select);
}

if (document.querySelector("#comparison")) {
  // Material opens site search for q. Migrate older shared comparisons.
  const url = new URL(location.href);
  if (url.searchParams.has("q")) {
    url.searchParams.set("search", url.searchParams.get("q"));
    url.searchParams.delete("q");
    location.replace(url);
  } else {
    import("./compare.js");
  }
}

const compareLink = document.querySelector("article .compare-link");
if (compareLink && document.querySelector("article :is(#setup, #settings, #resources)")) {
  import("./availability.js").then(module => module.annotate(new URL(compareLink.href)));
}
