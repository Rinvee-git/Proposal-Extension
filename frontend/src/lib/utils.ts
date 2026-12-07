import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
export function relative(value: string) {
  const seconds = Math.max(
    0,
    (Date.now() -
      new Date(value.endsWith("Z") ? value : value + "Z").getTime()) /
      1000,
  );
  if (seconds < 60) return "Just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}
export function message(error: unknown) {
  return error instanceof Error
    ? error.message
    : "Something went wrong. Try again.";
}
export function resultString(result: Record<string, unknown>, key: string) {
  return typeof result[key] === "string" ? result[key] : undefined;
}
