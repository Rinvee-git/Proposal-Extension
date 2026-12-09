import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import {
  DepthCard,
  RiseIn,
  LayerStack,
  ShimmerProgress,
  StatusBadge,
  MotionProvider,
  MotionToggle,
} from ".";

let intersection: IntersectionObserverCallback;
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
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(callback: IntersectionObserverCallback) {
        intersection = callback;
      }
      observe = vi.fn();
      disconnect = vi.fn();
    },
  );
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function visible(value = true) {
  act(() =>
    intersection(
      [{ isIntersecting: value } as IntersectionObserverEntry],
      {} as IntersectionObserver,
    ),
  );
}
describe("motion primitives", () => {
  test("DepthCard opts out of hover and preserves interactive content", () => {
    const view = render(
      <DepthCard hover={false}>
        <input aria-label="Name" />
      </DepthCard>,
    );
    expect(view.container.firstChild).not.toHaveClass("depth-hover");
    expect(screen.getByLabelText("Name")).toBeVisible();
  });
  test("RiseIn caps stagger delay and can keep coordinates stable", () => {
    const view = render(
      <RiseIn stable delay={999}>
        Hello
      </RiseIn>,
    );
    expect(view.container.firstChild).not.toHaveClass("motion-fade");
    expect(view.container.firstChild).not.toHaveClass("motion-rise");
    expect(view.container.firstChild).toHaveStyle("--rise-delay: 320ms");
  });
  test("LayerStack is decorative and pauses offscreen, hidden and stopped", () => {
    const view = render(<LayerStack />);
    const element = view.container.firstElementChild!;
    expect(element).toHaveAttribute("aria-hidden", "true");
    expect(element).toHaveAttribute("data-motion-active", "false");
    visible();
    expect(element).toHaveAttribute("data-motion-active", "true");
    visible(false);
    expect(element).toHaveAttribute("data-motion-active", "false");
    visible();
    vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    fireEvent(document, new Event("visibilitychange"));
    expect(element).toHaveAttribute("data-motion-active", "false");
    view.rerender(<LayerStack running={false} />);
    expect(element).toHaveAttribute("data-motion-active", "false");
  });
  test("ShimmerProgress exposes progress and stops at terminal state", () => {
    const view = render(<ShimmerProgress value={48} running />);
    visible();
    expect(view.container.firstChild).toHaveAttribute(
      "data-motion-active",
      "true",
    );
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "48",
    );
    view.rerender(<ShimmerProgress value={100} />);
    expect(view.container.firstChild).toHaveAttribute(
      "data-motion-active",
      "false",
    );
  });
  test("StatusBadge animates only a running job, with a text status", () => {
    const view = render(<StatusBadge status="running">Running</StatusBadge>);
    visible();
    expect(view.container.firstChild).toHaveAttribute(
      "data-motion-active",
      "true",
    );
    expect(screen.getByText("Running")).toBeVisible();
    view.rerender(<StatusBadge status="failed">Failed</StatusBadge>);
    expect(view.container.firstChild).toHaveAttribute(
      "data-motion-active",
      "false",
    );
  });
  test("forced motion preference persists under the user's own key", () => {
    const view = render(
      <MotionProvider userId="alice">
        <MotionToggle />
        <LayerStack />
      </MotionProvider>,
    );
    visible();
    fireEvent.click(screen.getByRole("switch", { name: "Reduce motion" }));
    expect(document.documentElement).toHaveAttribute(
      "data-reduce-motion",
      "true",
    );
    expect(localStorage.getItem("proposal:reduce-motion:alice")).toBe("true");
    expect(view.container.querySelector(".layer-stage")).toHaveAttribute(
      "data-motion-active",
      "false",
    );
    view.unmount();
    render(
      <MotionProvider userId="bob">
        <MotionToggle />
      </MotionProvider>,
    );
    expect(
      screen.getByRole("switch", { name: "Reduce motion" }),
    ).not.toBeChecked();
  });
  test("system motion preference wins even when the user toggle is off", () => {
    vi.stubGlobal(
      "matchMedia",
      vi.fn(() => ({
        matches: true,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    );
    const view = render(
      <MotionProvider userId="alice">
        <LayerStack />
        <MotionToggle />
      </MotionProvider>,
    );
    visible();
    expect(
      screen.getByRole("switch", { name: "Reduce motion" }),
    ).not.toBeChecked();
    expect(document.documentElement).toHaveAttribute(
      "data-reduce-motion",
      "true",
    );
    expect(view.container.querySelector(".layer-stage")).toHaveAttribute(
      "data-motion-active",
      "false",
    );
  });
});
