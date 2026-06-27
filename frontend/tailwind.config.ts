import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        ink: "#0b1020",
        panel: "#111827",
        line: "#273244",
        brand: "#22c55e",
        signal: "#38bdf8",
        amber: "#f59e0b",
      },
      boxShadow: {
        soft: "0 20px 60px rgba(0,0,0,0.24)",
      },
    },
  },
  plugins: [],
};

export default config;
