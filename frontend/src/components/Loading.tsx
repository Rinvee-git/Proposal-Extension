import type { PropsWithChildren } from "react";
import { cn } from "../lib/utils";
import { useLoop } from "./motion/useLoop";

type Layout =
  | "content"
  | "table"
  | "list"
  | "form"
  | "page"
  | "settings"
  | "editor"
  | "stat";

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "skeleton-block rounded-md bg-border/60 motion-safe:animate-pulse",
        className,
      )}
    />
  );
}
function Lines({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton
          key={i}
          className={cn("h-3", i === rows - 1 ? "w-2/3" : "w-full")}
        />
      ))}
    </div>
  );
}
function FormFields({ rows }: { rows: number }) {
  return (
    <div className="space-y-5">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="space-y-2">
          <Skeleton className="h-3 w-28" />
          <Skeleton className="h-11 w-full rounded-xl" />
        </div>
      ))}
    </div>
  );
}
function Panel({
  children,
  className,
}: PropsWithChildren<{ className?: string }>) {
  return (
    <div
      className={cn(
        "glass-panel min-w-0 space-y-5 border border-border p-5",
        className,
      )}
    >
      {children}
    </div>
  );
}
function Heading() {
  return (
    <div className="space-y-3">
      <Skeleton className="h-7 w-48 max-w-full" />
      <Skeleton className="h-3 w-80 max-w-full" />
    </div>
  );
}
function Placeholder({ variant, rows }: { variant: Layout; rows: number }) {
  if (variant === "stat") return <Skeleton className="h-9 w-16" />;
  if (variant === "table")
    return (
      <div className="space-y-1">
        <div className="grid grid-cols-3 gap-6 border-b border-border/50 pb-4">
          <Skeleton className="h-3 w-24 max-w-full" />
          <Skeleton className="h-3 w-16 max-w-full" />
          <Skeleton className="h-3 w-20 max-w-full" />
        </div>
        {Array.from({ length: rows }, (_, i) => (
          <div
            key={i}
            className="grid min-h-16 grid-cols-3 items-center gap-6 border-b border-border/40 py-4"
          >
            <div className="space-y-2">
              <Skeleton className="h-3 w-full" />
              <Skeleton className="h-2 w-2/3" />
            </div>
            <Skeleton className="h-6 w-16 max-w-full rounded-full" />
            <Skeleton className="h-3 w-24 max-w-full" />
          </div>
        ))}
      </div>
    );
  if (variant === "list")
    return (
      <div className="space-y-5">
        {Array.from({ length: rows }, (_, i) => (
          <div key={i} className="flex items-center gap-3">
            <Skeleton className="h-8 w-8 shrink-0 rounded-full" />
            <div className="flex-1 space-y-2">
              <Skeleton className="h-3 w-3/4" />
              <Skeleton className="h-2 w-1/2" />
            </div>
          </div>
        ))}
      </div>
    );
  if (variant === "form") return <FormFields rows={rows} />;
  if (variant === "editor")
    return (
      <div className="space-y-5">
        <Heading />
        <div className="grid items-start gap-5 xl:grid-cols-[210px_minmax(0,1fr)_260px]">
          <Panel>
            <Skeleton className="h-4 w-24" />
            <FormFields rows={3} />
          </Panel>
          <Panel>
            <div className="flex gap-2">
              {[0, 1, 2, 3].map((i) => (
                <Skeleton key={i} className="h-9 w-9" />
              ))}
            </div>
            <div className="min-h-[420px] space-y-8 pt-4">
              <Lines rows={5} />
              <Lines rows={4} />
              <Lines rows={3} />
            </div>
          </Panel>
          <div className="space-y-5">
            <Panel>
              <Lines />
              <Skeleton className="h-11 w-full" />
            </Panel>
            <Panel>
              <Lines rows={5} />
            </Panel>
          </div>
        </div>
      </div>
    );
  if (variant === "settings")
    return (
      <div className="space-y-5">
        <Heading />
        <Panel>
          <Skeleton className="h-4 w-36" />
          <Skeleton className="h-20 w-full rounded-xl" />
          <Skeleton className="h-16 w-full rounded-xl" />
        </Panel>
        <div className="grid gap-5 lg:grid-cols-2">
          <Panel>
            <FormFields rows={2} />
            <Lines />
          </Panel>
          <Panel>
            <Lines rows={6} />
          </Panel>
        </div>
      </div>
    );
  if (variant === "page")
    return (
      <div className="space-y-5">
        <Heading />
        <div className="grid gap-5 lg:grid-cols-[3fr_2fr]">
          <Panel>
            <Skeleton className="h-4 w-32" />
            <FormFields rows={2} />
            <Skeleton className="h-44 w-full rounded-xl" />
          </Panel>
          <Panel>
            <Skeleton className="h-4 w-28" />
            <Lines rows={5} />
          </Panel>
        </div>
      </div>
    );
  return (
    <div className="space-y-5">
      <Lines />
      <Skeleton className="h-24 w-full rounded-xl" />
    </div>
  );
}
export function Loading({
  variant = "content",
  label = "Loading",
  rows = 4,
  animate = true,
}: {
  variant?: Layout;
  label?: string;
  rows?: number;
  animate?: boolean;
}) {
  const { ref, active } = useLoop(animate);
  return (
    <div
      ref={ref}
      className="loading-skeleton min-w-0"
      role="status"
      aria-label={label}
      aria-busy="true"
      data-motion-active={active}
      data-skeleton={variant}
    >
      <div aria-hidden="true">
        <Placeholder variant={variant} rows={Math.max(1, Math.min(8, rows))} />
      </div>
      <span className="sr-only">{label}…</span>
    </div>
  );
}
