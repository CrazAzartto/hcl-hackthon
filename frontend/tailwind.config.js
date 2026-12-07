/** @type {import('tailwindcss').Config} */
// Design tokens shared by the whole team (see docs/plans/PLAN_MONIKA.md "Design system").
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      fontSize: {
        xs: ["12px", "16px"],
        sm: ["14px", "20px"],
        base: ["16px", "24px"],
        lg: ["20px", "28px"],
        xl: ["24px", "32px"],
        "2xl": ["30px", "36px"],
      },
      colors: {
        bg: "#F8FAFC",
        surface: "#FFFFFF",
        border: "#E2E8F0",
        ink: { DEFAULT: "#0F172A", muted: "#475569" },
        primary: { DEFAULT: "#4F46E5", hover: "#4338CA", soft: "#EEF2FF", text: "#4338CA" },
        success: "#059669",
        warning: "#F59E0B",
        danger: "#E11D48",
        info: "#0284C7",
      },
      borderRadius: { DEFAULT: "8px", md: "8px", lg: "8px" },
      boxShadow: {
        sm: "0 1px 2px 0 rgb(15 23 42 / 0.05)",
        DEFAULT: "0 1px 3px 0 rgb(15 23 42 / 0.08)",
        lg: "0 8px 24px -4px rgb(15 23 42 / 0.12)",
      },
      transitionDuration: { DEFAULT: "150ms" },
    },
  },
  plugins: [],
};
