export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "rgb(var(--background) / <alpha-value>)",
        surface: "rgb(var(--surface) / <alpha-value>)",
        foreground: "rgb(var(--foreground) / <alpha-value>)",
        border: "rgb(var(--border) / <alpha-value>)",
        muted: "rgb(var(--muted) / <alpha-value>)",
        primary: {
          DEFAULT: "rgb(var(--primary) / <alpha-value>)",
          dark: "rgb(var(--primary-dark) / <alpha-value>)",
          tint: "rgb(var(--primary-tint) / <alpha-value>)",
          foreground: "rgb(var(--primary-foreground) / <alpha-value>)",
        },
      },
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"] },
      borderRadius: { lg: "12px" },
      boxShadow: {
        depth: "var(--card-rest)",
        "depth-hover": "var(--card-hover)",
        primary: "var(--button-rest)",
        "primary-hover": "var(--button-hover)",
      },
      transitionTimingFunction: { depth: "var(--motion-ease)" },
      transitionDuration: {
        hover: "var(--motion-hover)",
        entrance: "var(--motion-entrance)",
      },
      backgroundImage: {
        glow: "radial-gradient(900px 500px at 85% -10%, var(--page-glow), transparent 60%)",
      },
    },
  },
  plugins: [],
};
