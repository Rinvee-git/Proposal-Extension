import { expect, test } from "@playwright/test";
import path from "node:path";
import { readFile } from "node:fs/promises";
test("login, upload, extraction correction, stub draft and versioned edit", async ({
  page,
}) => {
  await page.goto("/login");
  await page
    .getByLabel("Email address", { exact: true })
    .fill("admin@example.org");
  await page
    .getByLabel("Password", { exact: true })
    .fill("testing-password-123");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Projects", exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Templates", exact: true }).click();
  await page
    .getByRole("button", { name: "Upload template", exact: true })
    .click();
  await page
    .getByLabel("Name", { exact: true })
    .fill("E2E institution template");
  await page
    .getByLabel("DOCX template", { exact: true })
    .setInputFiles(
      path.resolve("../backend/tests/fixtures/sample_template.docx"),
    );
  await page
    .getByRole("button", { name: "Save template", exact: true })
    .click();
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await page.getByRole("link", { name: "Projects", exact: true }).click();
  await page
    .getByRole("link", { name: "New conversion", exact: true })
    .first()
    .click();
  await page.getByLabel("Project title").fill("Community water conservation");
  await page
    .getByLabel("Source document", { exact: true })
    .setInputFiles(path.resolve("../backend/tests/fixtures/research.docx"));
  await page
    .getByRole("button", { name: "Upload and preview extraction" })
    .click();
  await expect(
    page.getByRole("heading", { name: "Extraction preview", exact: true }),
  ).toBeVisible();
  await page
    .getByLabel("Objectives", { exact: true })
    .fill("Train community gardeners to assess local water use.");
  await page.getByLabel("AI provider", { exact: true }).selectOption("stub");
  await page
    .getByRole("button", { name: "Generate proposal", exact: true })
    .click();
  await page
    .getByRole("link", { name: "Review proposal", exact: true })
    .click({ timeout: 60000 });
  const editor = page.getByRole("textbox", {
    name: "Proposal section content",
  });
  await expect(editor).toBeVisible();
  await editor.click();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.insertText("Reviewed community extension rationale.");
  await expect(
    page.getByText("Draft v2 — saved", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Objectives", exact: true }).click();
  await page.getByRole("button", { name: "Rationale", exact: true }).click();
  await expect(editor).toHaveText("Reviewed community extension rationale.");
  const proposalUrl = page.url();
  await editor.click();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.insertText("Final reviewed community rationale.");
  await page.getByRole("link", { name: "Projects", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Projects", exact: true }),
  ).toBeVisible();
  await page.goto(proposalUrl);
  await expect(editor).toHaveText("Final reviewed community rationale.");
  await page.getByRole("button", { name: "Export DOCX", exact: true }).click();
  await expect(
    page.getByRole("dialog", { name: "Review before export" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Confirm DOCX export" }),
  ).toBeDisabled();
  await page
    .getByRole("checkbox", {
      name: "I have reviewed every section at the listed versions.",
    })
    .check();
  await page.getByRole("button", { name: "Confirm DOCX export" }).click();
  const ready = page.getByRole("link", { name: "Download file", exact: true });
  await expect(ready).toBeVisible({ timeout: 60000 });
  const downloading = page.waitForEvent("download");
  await ready.click();
  const download = await downloading;
  expect(download.suggestedFilename()).toBe("proposal.docx");
  const savedPath = await download.path();
  expect(savedPath).toBeTruthy();
  expect((await readFile(savedPath!)).subarray(0, 2).toString()).toBe("PK");
  await page.screenshot({
    path: "test-results/proposal-editor.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  await expect(
    page.getByRole("link", { name: "Jobs", exact: true }),
  ).toBeVisible();
});
