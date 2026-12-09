import { Monitor, Sun, Moon } from "lucide-react";
import {
  createContext,
  useContext,
  useId,
  useLayoutEffect,
  useState,
  useSyncExternalStore,
  type PropsWithChildren,
  type CSSProperties,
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
const themes = [
  { value: "system", label: "System", Icon: Monitor },
  { value: "light", label: "Light", Icon: Sun },
  { value: "dark", label: "Dark", Icon: Moon },
] as const;

export function ThemeToggle({ compact = false }: { compact?: boolean }) {
  const { choice, setChoice } = useContext(ThemeContext);
  const name = useId();
  return (
    <div className={`theme-control ${compact ? "theme-compact" : ""}`}>
      <span>Theme</span>
      <div
        className="glass-segments"
        role="radiogroup"
        aria-label="Color theme"
        style={
          {
            "--selection": themes.findIndex((theme) => theme.value === choice),
          } as CSSProperties
        }
      >
        <span className="glass-selection" aria-hidden="true" />
        {themes.map(({ value, label, Icon }) => (
          <label className="glass-option" key={value}>
            <input
              type="radio"
              name={name}
              value={value}
              checked={choice === value}
              onChange={() => setChoice(value)}
            />
            <span>
              <Icon size={15} aria-hidden="true" />
              <span>{label}</span>
            </span>
          </label>
        ))}
      </div>
    </div>
  );
}
