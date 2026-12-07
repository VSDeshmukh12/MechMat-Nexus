/** Colours are CSS variables (see src/index.css) so light/dark themes need no per-component variants. */
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`;
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        bg: v("bg"), surface: v("surface"), surface2: v("surface2"), line: v("line"), ink: v("ink"), muted: v("muted"),
        accent: v("accent"), "accent-ink": v("accent-ink"), dataset: v("dataset"), estimate: v("estimate"),
        good: v("good"), warn: v("warn"), bad: v("bad"), nav: v("nav"), "nav-ink": v("nav-ink"),
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "Roboto", "Helvetica Neue", "Arial", "sans-serif"], mono: ["ui-monospace", "SFMono-Regular", "Consolas", "Menlo", "monospace"] },
      boxShadow: { card: "0 1px 2px rgb(15 23 42 / 0.06), 0 1px 3px rgb(15 23 42 / 0.05)" },
    },
  },
  plugins: [],
};
