import { cleanup, fireEvent, render, screen } from "@testing-library/react";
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
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
function mount(userId: string) {
  return render(
    <ThemeProvider userId={userId}>
      <ThemeToggle />
    </ThemeProvider>,
  );
}
test("theme persists per user without leaking another account's choice", () => {
  let view = mount("alice");
  fireEvent.change(screen.getByLabelText("Color theme"), {
    target: { value: "dark" },
  });
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
  view.unmount();
  view = mount("bob");
  expect(screen.getByLabelText("Color theme")).toHaveValue("system");
  expect(document.documentElement).toHaveAttribute("data-theme", "light");
  view.unmount();
  mount("alice");
  expect(screen.getByLabelText("Color theme")).toHaveValue("dark");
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
  fireEvent.change(screen.getByLabelText("Color theme"), {
    target: { value: "light" },
  });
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
  fireEvent.change(screen.getByLabelText("Color theme"), {
    target: { value: "dark" },
  });
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
});
