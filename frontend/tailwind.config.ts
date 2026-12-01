import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1c1917",
        paper: "#faf7f2",
        ledger: { 50: "#f2f7f4", 100: "#dcebe2", 200: "#b9d6c5", 500: "#2f7a55", 600: "#256847", 700: "#1f5a3d", 900: "#0f2e1f" },
        flag: { 50: "#fff7ed", 100: "#ffedd5", 200: "#fed7aa", 500: "#c2410c", 700: "#9a3412" },
        saffron: { 50: "#fffbeb", 100: "#fef3c7", 500: "#d97706" },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "Helvetica Neue", "Arial", "sans-serif"],
        serif: ["var(--font-display)", "ui-serif", "Georgia", "Cambria", "Times New Roman", "serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      keyframes: {
        rise: { "0%": { opacity: "0", transform: "translateY(6px)" }, "100%": { opacity: "1", transform: "none" } },
        pulseRing: { "0%": { boxShadow: "0 0 0 0 rgba(47,122,85,.45)" }, "100%": { boxShadow: "0 0 0 10px rgba(47,122,85,0)" } },
      },
      animation: { rise: "rise .35s ease-out both", pulseRing: "pulseRing 1.2s ease-out infinite" },
    },
  },
  plugins: [],
};
export default config;
