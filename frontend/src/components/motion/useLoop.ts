import { useEffect, useRef, useState } from "react";
import { useMotion } from "./preferences";

export function useLoop(running: boolean) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  const [foreground, setForeground] = useState(!document.hidden);
  const { reduced } = useMotion();
  useEffect(() => {
    const node = ref.current;
    const observer =
      typeof IntersectionObserver !== "undefined"
        ? new IntersectionObserver(([entry]) =>
            setVisible(entry.isIntersecting),
          )
        : undefined;
    if (node && observer) observer.observe(node);
    // Flat/static decoration is the fallback when visibility cannot be observed.
    const change = () => setForeground(!document.hidden);
    document.addEventListener("visibilitychange", change);
    return () => {
      observer?.disconnect();
      document.removeEventListener("visibilitychange", change);
    };
  }, []);
  return { ref, active: running && visible && foreground && !reduced };
}
