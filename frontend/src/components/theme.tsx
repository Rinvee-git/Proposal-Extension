import { Monitor, Sun, Moon } from "lucide-react";
import {
  createContext,
  useContext,
  useId,
  useLayoutEffect,
  useRef,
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
  const applied = useRef<string>();
  const active = useRef<ViewTransition | null>(null);
  const revision = useRef(0);
  useLayoutEffect(() => {
    const root = document.documentElement;
    const initial = applied.current === undefined;
    applied.current = resolved;
    const current = ++revision.current;
    active.current?.skipTransition();
    active.current = null;
    const apply = () => {
      if (revision.current === current) root.dataset.theme = resolved;
    };
    const reduced =
      root.dataset.reduceMotion === "true" ||
      matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (
      initial ||
      reduced ||
      root.dataset.theme === resolved ||
      document.visibilityState === "hidden" ||
      !document.startViewTransition
    ) {
      delete root.dataset.themeTransition;
      apply();
      return;
    }
    root.dataset.themeTransition = "true";
    try {
      const transition = document.startViewTransition(apply);
      active.current = transition;
      // Skipped transitions reject ready; changing themes must never surface an error.
      void transition.ready.catch(() => {});
      void transition.finished
        .catch(() => {})
        .then(() => {
          if (active.current === transition) {
            active.current = null;
            delete root.dataset.themeTransition;
          }
        });
    } catch {
      delete root.dataset.themeTransition;
      apply();
    }
  }, [resolved]);
  useLayoutEffect(
    () => () => {
      revision.current += 1;
      active.current?.skipTransition();
      active.current = null;
      applied.current = undefined;
      delete document.documentElement.dataset.themeTransition;
      delete document.documentElement.dataset.theme;
    },
    [],
  );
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
