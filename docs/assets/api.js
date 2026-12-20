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

Scalar.createApiReference("#reference", {
  url: "./openapi.json",
  theme: "none",
  darkMode: docsDarkMode(),
  telemetry: false,
  agent: { disabled: true },
  showDeveloperTools: "never",
  hideOpenInAiLinks: true,
  hideClientButton: true,
  hideTestRequestButton: true,
  documentDownloadType: "none",
});
