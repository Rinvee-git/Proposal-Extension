import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import Login from "./Login";
import { api } from "../lib/api";

vi.mock("../lib/api", () => ({
  api: { GET: vi.fn() },
  must: async (p: Promise<{ data: unknown }>) => (await p).data,
}));
let reduced = false;
beforeEach(() => {
  localStorage.clear();
  reduced = false;
  vi.mocked(api.GET).mockResolvedValue({ data: { providers: [] } } as never);
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: query.includes("reduced-motion") && reduced,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(private callback: IntersectionObserverCallback) {}
      observe(target: Element) {
        this.callback(
          [{ isIntersecting: true, target } as IntersectionObserverEntry],
          this as unknown as IntersectionObserver,
        );
      }
      disconnect() {}
    },
  );
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
function mount(path = "/login") {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter initialEntries={[path]}>
        <Login />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
test("login layout snapshot and unconfigured OAuth stay password-only", async () => {
  const view = mount();
  await waitFor(() => expect(api.GET).toHaveBeenCalled());
  expect({
    heading: screen.getByRole("heading", { level: 1 }).textContent,
    labels: [
      screen.getByLabelText("Email address").id,
      screen.getByLabelText("Password").id,
    ],
    panels: [...view.container.querySelectorAll("main > *")].map(
      (e) => e.className,
    ),
    decorative: view.container
      .querySelector(".login-brand")
      ?.getAttribute("aria-hidden"),
    chips: [...view.container.querySelectorAll(".research-chip")].map(
      (e) => e.textContent,
    ),
    google: screen.queryByRole("button", { name: "Sign in with Google" }),
  }).toMatchInlineSnapshot(`
    {
      "chips": [
        "Abstract",
        "Methodology",
        "H₀ rejected",
      ],
      "decorative": "true",
      "google": null,
      "heading": "Welcome back",
      "labels": [
        "email",
        "password",
      ],
      "panels": [
        "login-ambient-glow",
        "login-floor",
        "login-brand",
        "login-form-panel",
      ],
    }
  `);
  expect(screen.queryByText(/or sign in with/i)).not.toBeInTheDocument();
});
test("password toggle preserves the entered value and exposes its state", () => {
  mount();
  const input = screen.getByLabelText("Password");
  fireEvent.change(input, { target: { value: "test-password" } });
  fireEvent.click(screen.getByRole("button", { name: "Show password" }));
  expect(input).toHaveAttribute("type", "text");
  expect(input).toHaveValue("test-password");
  expect(screen.getByRole("button", { name: "Hide password" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
});
test("device reduced motion disables all login animation activity", () => {
  reduced = true;
  const view = mount();
  expect(document.documentElement).toHaveAttribute(
    "data-reduce-motion",
    "true",
  );
  for (const element of view.container.querySelectorAll("[data-motion-active]"))
    expect(element).toHaveAttribute("data-motion-active", "false");
});
test("Google button appears only when advertised by the server", async () => {
  vi.mocked(api.GET).mockResolvedValue({
    data: {
      providers: [
        { id: "google", authorization_url: "/api/v1/auth/google/start" },
      ],
    },
  } as never);
  mount();
  expect(
    await screen.findByRole("button", { name: "Sign in with Google" }),
  ).toBeVisible();
});

test("institutional callback failures show an actionable safe message", () => {
  mount("/login?oauth_error=not_eligible");
  expect(screen.getByRole("alert")).toHaveTextContent(
    "An active HRMIS employee record is required",
  );
});
test("untrusted callback text and inherited object keys are ignored", () => {
  mount("/login?oauth_error=__proto__");
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Welcome back" })).toBeVisible();
});
