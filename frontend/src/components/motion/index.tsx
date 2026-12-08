import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type HTMLAttributes,
  type PropsWithChildren,
} from "react";
import { Card, Badge, Progress } from "../ui";
import { cn } from "../../lib/utils";
import { useMotion } from "./preferences";

export { MotionProvider, MotionToggle, useMotion } from "./preferences";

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

export function DepthCard({
  tilt = false,
  hover = true,
  className,
  children,
  ...props
}: HTMLAttributes<HTMLDivElement> & { tilt?: boolean; hover?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const { reduced } = useMotion();
  useEffect(() => {
    const node = ref.current;
    if (
      !node ||
      !tilt ||
      !hover ||
      node.querySelector("input, textarea, select, table, [contenteditable]") ||
      reduced ||
      !matchMedia("(hover: hover) and (pointer: fine)").matches
    )
      return;
    let frame = 0;
    let x = 0,
      y = 0;
    function move(event: PointerEvent) {
      const rect = node!.getBoundingClientRect();
      x = Math.max(
        -4,
        Math.min(4, ((event.clientY - rect.top) / rect.height - 0.5) * -8),
      );
      y = Math.max(
        -4,
        Math.min(4, ((event.clientX - rect.left) / rect.width - 0.5) * 8),
      );
      if (!frame)
        frame = requestAnimationFrame(() => {
          node!.style.setProperty("--tilt-x", `${x}deg`);
          node!.style.setProperty("--tilt-y", `${y}deg`);
          frame = 0;
        });
    }
    function reset() {
      cancelAnimationFrame(frame);
      frame = 0;
      node!.style.removeProperty("--tilt-x");
      node!.style.removeProperty("--tilt-y");
    }
    node.addEventListener("pointermove", move, { passive: true });
    node.addEventListener("pointerleave", reset);
    return () => {
      reset();
      node.removeEventListener("pointermove", move);
      node.removeEventListener("pointerleave", reset);
    };
  }, [tilt, hover, reduced]);
  // The shell never tilts inputs, tables or contenteditable descendants.
  return (
    <div
      ref={ref}
      className={cn("depth-shell", hover && "depth-hover", className)}
      {...props}
      data-tilt={tilt || undefined}
    >
      <Card className="depth-card h-full">{children}</Card>
    </div>
  );
}

export function RiseIn({
  delay = 0,
  stable = false,
  className,
  style,
  ...props
}: HTMLAttributes<HTMLDivElement> & { delay?: number; stable?: boolean }) {
  return (
    <div
      className={cn(stable ? "motion-fade" : "motion-rise", className)}
      style={
        {
          ...style,
          "--rise-delay": `${Math.max(0, Math.min(delay, 320))}ms`,
        } as CSSProperties
      }
      {...props}
    />
  );
}

export function LayerStack({
  running = true,
  large = false,
}: {
  running?: boolean;
  large?: boolean;
}) {
  const { ref, active } = useLoop(running);
  return (
    <div
      ref={ref}
      aria-hidden="true"
      className={cn("layer-stage", large && "layer-large")}
      data-motion-active={active}
    >
      <div className="layer-stack">
        <i />
        <i />
        <i />
      </div>
    </div>
  );
}

export function ShimmerProgress({
  value,
  running = false,
}: {
  value: number;
  running?: boolean;
}) {
  const { ref, active } = useLoop(running);
  return (
    <div ref={ref} className="shimmer-progress" data-motion-active={active}>
      <Progress value={value} />
    </div>
  );
}

export function StatusBadge({
  status = "neutral",
  children,
  animate = true,
}: PropsWithChildren<{ status?: string; animate?: boolean }>) {
  const { ref, active } = useLoop(
    animate && ["running", "converting"].includes(status),
  );
  return (
    <div
      ref={ref}
      className="motion-status inline-flex"
      data-motion-active={active}
    >
      <Badge status={status}>{children}</Badge>
    </div>
  );
}
