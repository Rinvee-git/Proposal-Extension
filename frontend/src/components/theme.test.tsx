import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ThemeProvider, ThemeToggle } from "./theme";
beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal(
    "matchMedia",
    vi.fn(() => ({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
});
afterEach(() => {
  cleanup();
  Reflect.deleteProperty(document, "startViewTransition");
  delete document.documentElement.dataset.reduceMotion;
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function transitions() {
  vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
  const pending: {
    apply: () => void;
    finish: () => void;
    skip: ReturnType<typeof vi.fn>;
  }[] = [];
  const start = vi.fn((apply: () => void) => {
    let finish!: () => void;
    const finished = new Promise<void>((resolve) => {
      finish = resolve;
    });
    const skip = vi.fn();
    pending.push({ apply, finish, skip });
    return { ready: Promise.resolve(), finished, skipTransition: skip };
  });
  Object.defineProperty(document, "startViewTransition", {
    configurable: true,
    value: start,
  });
  return { start, pending };
}
function mount(userId: string) {
  return render(
    <ThemeProvider userId={userId}>
      <ThemeToggle />
    </ThemeProvider>,
  );
}
test("theme persists per user without leaking another account's choice", () => {
  let view = mount("alice");
  fireEvent.click(screen.getByRole("radio", { name: "Dark" }));
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
  view.unmount();
  view = mount("bob");
  expect(screen.getByRole("radio", { name: "System" })).toBeChecked();
  expect(document.documentElement).toHaveAttribute("data-theme", "light");
  view.unmount();
  mount("alice");
  expect(screen.getByRole("radio", { name: "Dark" })).toBeChecked();
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
});
test("system mode follows the OS and explicit light overrides it", () => {
  vi.mocked(matchMedia).mockReturnValue({
    matches: true,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  } as unknown as MediaQueryList);
  mount("alice");
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
  fireEvent.click(screen.getByRole("radio", { name: "Light" }));
  expect(document.documentElement).toHaveAttribute("data-theme", "light");
});
test("theme switching still works when browser storage is unavailable", () => {
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
    throw new Error("Blocked");
  });
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new Error("Blocked");
  });
  mount("alice");
  fireEvent.click(screen.getByRole("radio", { name: "Dark" }));
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
});

test("initial theme is immediate and rapid changes discard stale transition callbacks", async () => {
  const { start, pending } = transitions();
  mount("alice");
  expect(start).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("radio", { name: "Dark" }));
  act(() => pending[0].apply());
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
  fireEvent.click(screen.getByRole("radio", { name: "Light" }));
  expect(pending[0].skip).toHaveBeenCalled();
  act(() => {
    pending[1].apply();
    pending[0].apply();
  });
  expect(document.documentElement).toHaveAttribute("data-theme", "light");
  await act(async () => pending[0].finish());
  expect(document.documentElement).toHaveAttribute(
    "data-theme-transition",
    "true",
  );
  await act(async () => pending[1].finish());
  expect(document.documentElement).not.toHaveAttribute("data-theme-transition");
});

test("unmount cancels snapshots and a previous account cannot apply a late theme", () => {
  const { pending } = transitions();
  const view = mount("alice");
  fireEvent.click(screen.getByRole("radio", { name: "Dark" }));
  view.unmount();
  mount("bob");
  act(() => pending[0].apply());
  expect(pending[0].skip).toHaveBeenCalled();
  expect(document.documentElement).toHaveAttribute("data-theme", "light");
  expect(document.documentElement).not.toHaveAttribute("data-theme-transition");
});

test("both OS and in-app reduced motion bypass snapshot animations", () => {
  const { start } = transitions();
  mount("alice");
  document.documentElement.dataset.reduceMotion = "true";
  fireEvent.click(screen.getByRole("radio", { name: "Dark" }));
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
  delete document.documentElement.dataset.reduceMotion;
  vi.mocked(matchMedia).mockImplementation(
    (query) =>
      ({
        matches: query.includes("reduced-motion"),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      }) as unknown as MediaQueryList,
  );
  fireEvent.click(screen.getByRole("radio", { name: "Light" }));
  expect(document.documentElement).toHaveAttribute("data-theme", "light");
  expect(start).not.toHaveBeenCalled();
});
