import {
  createContext,
  useContext,
  useLayoutEffect,
  useState,
  useSyncExternalStore,
  type PropsWithChildren,
} from "react";
type Choice = "system" | "light" | "dark";
const systemQuery = "(prefers-color-scheme: dark)";
const subscribe = (notify: () => void) => {
  const media = matchMedia(systemQuery);
  media.addEventListener("change", notify);
  return () => media.removeEventListener("change", notify);
};
const snapshot = () => matchMedia(systemQuery).matches;
const ThemeContext = createContext({
  choice: "system" as Choice,
  setChoice: (value: Choice) => {
    void value;
  },
});
export function ThemeProvider({
  userId,
  children,
}: PropsWithChildren<{ userId: string }>) {
  const key = `proposal:theme:${userId}`;
  const [choice, update] = useState<Choice>(() => {
    try {
      const saved = localStorage.getItem(key);
      return saved === "light" || saved === "dark" ? saved : "system";
    } catch {
      return "system";
    }
  });
  const systemDark = useSyncExternalStore(subscribe, snapshot, () => false);
  const resolved =
    choice === "system" ? (systemDark ? "dark" : "light") : choice;
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = resolved;
    return () => {
      delete document.documentElement.dataset.theme;
    };
  }, [resolved]);
  function setChoice(value: Choice) {
    update(value);
    try {
      localStorage.setItem(key, value);
    } catch {
      /* Session preference still works. */
    }
  }
  return (
    <ThemeContext.Provider value={{ choice, setChoice }}>
      {children}
    </ThemeContext.Provider>
  );
}
export function ThemeToggle({ compact = false }: { compact?: boolean }) {
  const { choice, setChoice } = useContext(ThemeContext);
  return (
    <label className={`theme-control ${compact ? "theme-compact" : ""}`}>
      <span>Theme</span>
      <select
        aria-label="Color theme"
        value={choice}
        onChange={(e) => setChoice(e.target.value as Choice)}
      >
        <option value="system">System</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
    </label>
  );
}
