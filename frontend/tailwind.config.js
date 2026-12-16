/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        navy: {
          950: "#050912",
          900: "#0A101E",
          850: "#0E1629",
          800: "#131E36",
          700: "#1C2A49",
        },
        accent: {
          cyan: "#06B6D4",
          teal: "#14B8A6",
        },
      },
    },
  },
  plugins: [],
};
