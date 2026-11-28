import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        background: "#0B1220", // Deep Navy
        secondary: "#111827",  // Charcoal
        card: {
          DEFAULT: "#131D31",
          hover: "#1A2642",
          border: "#1F2E4D",
        },
        cyber: {
          cyan: "#00E5FF",
          violet: "#8B5CF6",
          blue: "#3B82F6",
          success: "#22C55E",
          warning: "#F59E0B",
          error: "#EF4444",
          muted: "#94A3B8",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "Inter", "sans-serif"],
        mono: ["var(--font-jetbrains-mono)", "JetBrains Mono", "monospace"],
      },
      boxShadow: {
        "cyan-glow": "0 0 20px -3px rgba(0, 229, 255, 0.35)",
        "violet-glow": "0 0 20px -3px rgba(139, 92, 246, 0.35)",
        "card-subtle": "0 4px 20px -2px rgba(0, 0, 0, 0.4)",
      },
      borderColor: {
        cyber: "rgba(255, 255, 255, 0.08)",
      },
    },
  },
  plugins: [],
};

export default config;
