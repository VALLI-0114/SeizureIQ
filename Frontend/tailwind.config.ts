import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#ebf5f5",
          100: "#d1e9e9",
          200: "#a5d3d3",
          300: "#73b7b7",
          400: "#429696",
          500: "#1e7d7d",
          600: "#0F6E6E",
          700: "#0b5757",
          800: "#094444",
          900: "#073636",
        },
        ink: {
          DEFAULT: "#17212B",
          muted: "#52606D",
        },
        surface: {
          bg: "#F6F8F9",
          card: "#FFFFFF",
          border: "#7B8794",
        },
        semantic: {
          success: "#1B6E3C",
          warning: "#8A5300",
          danger: "#B42318",
        },
      },
      boxShadow: {
        card: "0 1px 3px rgba(0, 0, 0, 0.08)",
        dialog: "0 12px 32px rgba(0, 0, 0, 0.18)",
      },
    },
  },
  plugins: [],
};

export default config;
