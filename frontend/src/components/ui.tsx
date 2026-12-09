import * as React from "react";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { X } from "lucide-react";
import { cn } from "../lib/utils";

const buttonVariants = cva(
  "glass-button inline-flex min-h-11 items-center justify-center gap-2 whitespace-nowrap rounded-lg px-4 text-sm font-semibold transition-transform focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        default: "glass-button-primary motion-primary text-primary-foreground",
        secondary:
          "glass-button-secondary border border-border-strong text-foreground",
        ghost: "glass-button-ghost text-muted",
        destructive:
          "glass-button-destructive bg-destructive text-destructive-foreground hover:bg-danger-hover",
      },
    },
    defaultVariants: { variant: "default" },
  },
);
export const Button = React.forwardRef<
  HTMLButtonElement,
  React.ButtonHTMLAttributes<HTMLButtonElement> &
    VariantProps<typeof buttonVariants> & { asChild?: boolean }
>(({ className, variant, asChild, ...props }, ref) => {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp
      ref={ref}
      className={cn(buttonVariants({ variant }), className)}
      {...props}
    />
  );
});
Button.displayName = "Button";
export function Card({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "glass-panel rounded-xl border border-border p-5 shadow-depth",
        className,
      )}
      {...props}
    />
  );
}
export function CardTitle({ children }: React.PropsWithChildren) {
  return <h2 className="mb-4 text-[15px] font-bold">{children}</h2>;
}
export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => (
  <input
    ref={ref}
    className={cn(
      "glass-field min-h-11 w-full rounded-lg border border-border-strong bg-surface px-3 text-sm outline-none focus:ring-2 focus:ring-primary disabled:opacity-50",
      className,
    )}
    {...props}
  />
));
Input.displayName = "Input";
export function Select({
  className,
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "glass-field min-h-11 w-full rounded-lg border border-border-strong bg-surface px-3 pr-8 text-sm outline-none focus:ring-2 focus:ring-primary",
        className,
      )}
      {...props}
    >
      {children}
    </select>
  );
}
export function Badge({
  children,
  status = "neutral",
}: React.PropsWithChildren<{ status?: string }>) {
  const colors: Record<string, string> = {
    succeeded: "bg-success-soft text-success",
    exported: "bg-success-soft text-success",
    running: "bg-info-soft text-info",
    converting: "bg-info-soft text-info",
    in_review: "bg-warning-soft text-warning",
    failed: "bg-danger-soft text-danger",
  };
  return (
    <span
      className={cn(
        "glass-badge inline-flex items-center rounded-md px-2.5 py-1 text-xs font-semibold",
        colors[status] || "bg-neutral-soft text-neutral",
      )}
    >
      {children}
    </span>
  );
}
export function Progress({ value }: { value: number }) {
  return (
    <div
      className="glass-progress h-2.5 overflow-hidden rounded-full bg-neutral-soft"
      role="progressbar"
      aria-valuenow={value}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label="Job progress"
    >
      <div
        className="h-full origin-left rounded-full bg-primary"
        style={{
          transform: `scaleX(${Math.max(0, Math.min(100, value)) / 100})`,
        }}
      />
    </div>
  );
}
export function Header({
  title,
  subtitle,
  children,
}: React.PropsWithChildren<{ title: string; subtitle: string }>) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        <p className="mt-1.5 text-sm text-muted">{subtitle}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </header>
  );
}
export function Field({
  label,
  children,
  htmlFor,
}: React.PropsWithChildren<{ label: string; htmlFor: string }>) {
  return (
    <div className="space-y-2">
      <label className="block text-sm font-medium" htmlFor={htmlFor}>
        {label}
      </label>
      {children}
    </div>
  );
}
export function ErrorState({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="rounded-lg border border-danger bg-danger-soft p-4 text-sm text-danger"
    >
      <p>
        {error instanceof Error
          ? error.message
          : "Unable to load this content."}
      </p>
      {retry && (
        <Button variant="secondary" className="mt-3" onClick={retry}>
          Try again
        </Button>
      )}
    </div>
  );
}
export function Loading() {
  return (
    <div className="space-y-4" role="status" aria-label="Loading">
      <div className="h-5 w-40 rounded bg-border" />
      <div className="h-24 rounded-xl bg-border/40" />
      <span className="sr-only">Loading…</span>
    </div>
  );
}
export function Empty({
  title,
  children,
}: React.PropsWithChildren<{ title: string }>) {
  return (
    <div className="py-12 text-center">
      <h3 className="font-semibold">{title}</h3>
      <div className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-muted">
        {children}
      </div>
    </div>
  );
}
export function Dialog({
  open,
  onOpenChange,
  title,
  children,
}: React.PropsWithChildren<{
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
}>) {
  const returnFocus = React.useRef<HTMLElement | null>(null);
  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="glass-overlay fixed inset-0 z-40 bg-overlay/30 backdrop-blur-sm" />
        <DialogPrimitive.Content
          className="glass-panel glass-dialog fixed left-1/2 top-1/2 z-50 max-h-[85vh] w-[calc(100%-2rem)] max-w-2xl -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-border-strong bg-surface p-6 shadow-xl"
          aria-describedby={undefined}
          onOpenAutoFocus={() => {
            returnFocus.current =
              document.activeElement instanceof HTMLElement
                ? document.activeElement
                : null;
          }}
          onCloseAutoFocus={(event) => {
            if (returnFocus.current?.isConnected) {
              event.preventDefault();
              returnFocus.current.focus();
            }
          }}
        >
          <DialogPrimitive.Title className="mb-4 pr-10 text-lg font-bold">
            {title}
          </DialogPrimitive.Title>
          {children}
          <DialogPrimitive.Close asChild>
            <Button
              variant="ghost"
              className="absolute right-2 top-2 px-3"
              aria-label="Close dialog"
            >
              <X size={18} />
            </Button>
          </DialogPrimitive.Close>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
export function Pagination({
  page,
  total,
  pageSize = 20,
  onChange,
}: {
  page: number;
  total: number;
  pageSize?: number;
  onChange: (page: number) => void;
}) {
  return (
    <div className="mt-4 flex items-center justify-between border-t border-border pt-4 text-sm text-muted">
      <span>
        {total} {total === 1 ? "item" : "items"} · Page {page}
      </span>
      <div className="flex gap-2">
        <Button
          variant="secondary"
          disabled={page <= 1}
          onClick={() => onChange(page - 1)}
        >
          Previous
        </Button>
        <Button
          variant="secondary"
          disabled={page * pageSize >= total}
          onClick={() => onChange(page + 1)}
        >
          Next
        </Button>
      </div>
    </div>
  );
}
