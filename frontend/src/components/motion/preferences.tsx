import {
  createContext,
  useContext,
  useEffect,
  useState,
  useSyncExternalStore,
  type PropsWithChildren,
} from "react";

const query = "(prefers-reduced-motion: reduce)";
const subscribe = (notify: () => void) => {
  const media = window.matchMedia(query);
  media.addEventListener("change", notify);
  return () => media.removeEventListener("change", notify);
};
const snapshot = () => window.matchMedia(query).matches;
const MotionContext = createContext({
  reduced: false,
  forced: false,
  setForced: (value: boolean) => {
    void value;
  },
});

export function MotionProvider({
  userId,
  children,
}: PropsWithChildren<{ userId: string }>) {
  const key = `proposal:reduce-motion:${userId}`;
  const [forced, update] = useState(() => {
    try {
      return localStorage.getItem(key) === "true";
    } catch {
      return false;
    }
  });
  const system = useSyncExternalStore(subscribe, snapshot, () => true);
  const reduced = system || forced;
  useEffect(() => {
    document.documentElement.dataset.reduceMotion = String(reduced);
    return () => {
      delete document.documentElement.dataset.reduceMotion;
    };
  }, [reduced]);
  function setForced(value: boolean) {
    update(value);
    try {
      localStorage.setItem(key, String(value));
    } catch {
      /* Preference still works for this session. */
    }
  }
  return (
    <MotionContext.Provider value={{ reduced, forced, setForced }}>
      {children}
    </MotionContext.Provider>
  );
}
export const useMotion = () => useContext(MotionContext);

export function MotionToggle({ compact = false }: { compact?: boolean }) {
  const { forced, setForced } = useMotion();
  return (
    <label className={`motion-control ${compact ? "motion-compact" : ""}`}>
      <span className="glass-switch">
        <input
          type="checkbox"
          role="switch"
          aria-label="Reduce motion"
          checked={forced}
          onChange={(event) => setForced(event.target.checked)}
        />
        <span className="glass-switch-track" aria-hidden="true">
          <span className="glass-switch-thumb" />
        </span>
      </span>
      <span>
        Reduce motion
        {!compact && (
          <span className="motion-description">
            Keep the interface still. Your device's motion preference is always
            respected.
          </span>
        )}
      </span>
    </label>
  );
}
