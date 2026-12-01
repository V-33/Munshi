import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1c1917",
        paper: "#faf7f2",
        ledger: { 50: "#f2f7f4", 100: "#dcebe2", 500: "#2f7a55", 700: "#1f5a3d" },
        flag: { 50: "#fff7ed", 500: "#c2410c" },
      },
      fontFamily: { mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"] },
    },
  },
  plugins: [],
};
export default config;
