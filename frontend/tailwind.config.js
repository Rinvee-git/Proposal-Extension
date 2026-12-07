export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "#F6F7F6",
        foreground: "#1C2321",
        border: "#DDE2DF",
        muted: "#56625E",
        primary: { DEFAULT: "#0F766E", dark: "#0B4F49", tint: "#E3F1EF" },
      },
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"] },
      borderRadius: { lg: "12px" },
    },
  },
  plugins: [],
};
