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
        "border-strong": "rgb(var(--border-strong) / <alpha-value>)",
        "table-divider": "rgb(var(--table-divider) / <alpha-value>)",
        navy: "rgb(var(--navy) / <alpha-value>)",
        overlay: "rgb(var(--overlay) / <alpha-value>)",
        success: {
          DEFAULT: "rgb(var(--success-text) / <alpha-value>)",
          soft: "rgb(var(--success-bg) / <alpha-value>)",
        },
        info: {
          DEFAULT: "rgb(var(--info-text) / <alpha-value>)",
          soft: "rgb(var(--info-bg) / <alpha-value>)",
        },
        warning: {
          DEFAULT: "rgb(var(--warning-text) / <alpha-value>)",
          soft: "rgb(var(--warning-bg) / <alpha-value>)",
        },
        danger: {
          DEFAULT: "rgb(var(--danger-text) / <alpha-value>)",
          soft: "rgb(var(--danger-bg) / <alpha-value>)",
          hover: "rgb(var(--danger-hover) / <alpha-value>)",
        },
        neutral: {
          DEFAULT: "rgb(var(--neutral-text) / <alpha-value>)",
          soft: "rgb(var(--neutral-bg) / <alpha-value>)",
        },
        destructive: {
          DEFAULT: "rgb(var(--destructive) / <alpha-value>)",
          foreground: "rgb(var(--destructive-foreground) / <alpha-value>)",
        },
        primary: {
          DEFAULT: "rgb(var(--primary) / <alpha-value>)",
          dark: "rgb(var(--primary-dark) / <alpha-value>)",
          tint: "rgb(var(--primary-tint) / <alpha-value>)",
          foreground: "rgb(var(--primary-foreground) / <alpha-value>)",
        },
      },
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"] },
      borderRadius: { lg: "8px" },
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
