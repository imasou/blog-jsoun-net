const browser = ["window", "document", "innerWidth", "innerHeight", "devicePixelRatio", "addEventListener", "localStorage",
  "matchMedia", "HTMLDetailsElement", "setTimeout", "clearTimeout", "performance", "screen", "console", "location", "history", "requestAnimationFrame",
  "cancelAnimationFrame", "IntersectionObserver", "ResizeObserver", "getComputedStyle", "scrollY", "scrollTo", "Option", "navigator",
  "URL", "CSS", "removeEventListener", "scrollBy"];
export default [
  { ignores: ["**/vendor/**", "**/public/**"] },
  {
    files: ["**/*.js"],
    languageOptions: { ecmaVersion: 2022, sourceType: "module", globals: Object.fromEntries(browser.map((n) => [n, "readonly"])) },
    rules: {
      "no-undef": "error", "no-unused-vars": ["error", { caughtErrors: "none" }],
      "max-lines-per-function": ["error", { max: 60, skipBlankLines: true, skipComments: true }],
    },
  },
];
