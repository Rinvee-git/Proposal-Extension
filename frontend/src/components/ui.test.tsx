import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { Button, Dialog, Progress } from "./ui";
import { unsupportedHTML } from "./SectionEditor";
import { JobProgress } from "./JobProgress";

describe("accessible controls and document restrictions", () => {
  test("button uses native disabled behavior and progress exposes its value", () => {
    const click = vi.fn();
    render(
      <>
        <Button disabled onClick={click}>
          Generate
        </Button>
        <Progress value={42} />
      </>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Generate" }));
    expect(click).not.toHaveBeenCalled();
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "42",
    );
  });
  test("dialog has a name and can be closed", () => {
    const change = vi.fn();
    render(
      <Dialog open onOpenChange={change} title="External AI approval">
        <p>Document text leaves the institution.</p>
      </Dialog>,
    );
    expect(
      screen.getByRole("dialog", { name: "External AI approval" }),
    ).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Close dialog" }));
    expect(change).toHaveBeenCalledWith(false);
  });
  test("unsupported formatting is rejected before editor parsing", () => {
    expect(
      unsupportedHTML(
        "<h2>Heading</h2><p><strong>Bold</strong></p><table><tr><td>A</td></tr></table>",
      ),
    ).toBe(false);
    for (const html of [
      '<img src="x">',
      "<h4>Unsupported</h4>",
      '<a href="https://x">Link</a>',
      '<p style="text-decoration:underline">Unsupported</p>',
      '<table><tr><td colspan="2">Merged</td></tr></table>',
    ])
      expect(unsupportedHTML(html)).toBe(true);
  });
  test("empty job panel does not imply work has completed", () => {
    render(
      <MemoryRouter>
        <JobProgress />
      </MemoryRouter>,
    );
    expect(screen.getAllByText("Queued")).toHaveLength(4);
    expect(
      screen.queryByRole("link", { name: "Review proposal" }),
    ).not.toBeInTheDocument();
  });
});
