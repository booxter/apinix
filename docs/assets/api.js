// Material stores the selected palette under the site's base path.
function docsDarkMode() {
  const root = new URL("../", document.currentScript.src);
  try {
    const palette = JSON.parse(localStorage.getItem(root.pathname + ".__palette"));
    if (palette?.color?.scheme) {
      return palette.color.scheme === "slate";
    }
  } catch {
    // Storage may be unavailable. Let Scalar follow the system preference.
  }
}

const options = {
  theme: "none",
  darkMode: docsDarkMode(),
  telemetry: false,
  agent: { disabled: true },
  showDeveloperTools: "never",
  hideOpenInAiLinks: true,
  hideClientButton: true,
  hideTestRequestButton: true,
  documentDownloadType: "none",
};

async function source() {
  const link = document.querySelector(".service-nav .compare-link");
  if (link) {
    try {
      const { annotatedDocument } = await import("./api-availability.js");
      return { content: await annotatedDocument(new URL(link.href)) };
    } catch {
      // The API remains readable if the availability index cannot load.
    }
  }
  return { url: "./openapi.json" };
}

source().then(spec => Scalar.createApiReference("#reference", { ...options, ...spec }));
