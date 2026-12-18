/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ["Space Grotesk", "Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        wordmark: ["Orbitron", "Space Grotesk", "ui-sans-serif", "sans-serif"],
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        canvas: "rgb(var(--bg-canvas-rgb) / <alpha-value>)",
        shadowdeep: "rgb(var(--bg-shadow-deep-rgb) / <alpha-value>)",
        surface: "rgb(var(--bg-surface-rgb) / <alpha-value>)",
        gunmetal: "rgb(var(--bg-gunmetal-rgb) / <alpha-value>)",
        "surface-elevated": "rgb(var(--bg-elevated-rgb) / <alpha-value>)",
        accent: {
          DEFAULT: "rgb(var(--accent-primary-rgb) / <alpha-value>)",
          btn: "rgb(var(--accent-btn-rgb) / <alpha-value>)",
          hover: "rgb(var(--accent-hover-rgb) / <alpha-value>)",
          fg: "rgb(var(--accent-fg-rgb) / <alpha-value>)",
        },
        intel: "rgb(var(--intel-primary-rgb) / <alpha-value>)",
        primary: "rgb(var(--text-primary-rgb) / <alpha-value>)",
        secondary: "rgb(var(--text-secondary-rgb) / <alpha-value>)",
        muted: "rgb(var(--text-muted-rgb) / <alpha-value>)",
        subtle: "var(--border-subtle)",
        navy: {
          950: "rgb(var(--bg-canvas-rgb) / <alpha-value>)",
          900: "rgb(var(--bg-surface-rgb) / <alpha-value>)",
          850: "rgb(var(--bg-elevated-rgb) / <alpha-value>)",
          800: "rgb(var(--bg-elevated-rgb) / <alpha-value>)",
          700: "var(--border-strong)",
        },
      },
    },
  },
  plugins: [],
};
