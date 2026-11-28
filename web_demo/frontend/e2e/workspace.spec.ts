import { expect, test, type Page } from "@playwright/test";

async function startSession(page: Page) {
  const created = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/sessions" &&
    response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "New session" }).click();
  const response = await created;
  expect(response.status()).toBe(201);
  return response;
}

async function runCommand(page: Page, command: string, output: string | RegExp) {
  const input = page.getByRole("textbox", { name: "Command", exact: true });
  await expect(input).toBeEditable();
  await input.fill(command);
  await input.press("Enter");
  await expect(page.getByText(output, { exact: typeof output === "string" })).toBeVisible();
}

test("reflects real heap order and promotes a newly eligible parent", async ({ page }) => {
  await page.goto("/");
  await startSession(page);

  const formulaForm = page.getByRole("form", { name: "Set formula" });
  await formulaForm.getByRole("textbox", { name: "Expression" }).fill("visits");
  await formulaForm.getByRole("button", { name: "FORMULA", exact: true }).click();
  await expect(page.getByText("Formula accepted.", { exact: true })).toBeVisible();
  await runCommand(page, "OPEN 20 parent=0 visits=0 idle=0", "Opened T20 (score 0)");
  await runCommand(page, "OPEN 21 parent=20 visits=1 idle=0", "Opened T21 (score 1)");
  await runCommand(page, "OPEN 30 parent=0 visits=9 idle=0", "Opened T30 (score 9)");
  await runCommand(page, "OPEN 40 parent=0 visits=5 idle=0", "Opened T40 (score 5)");

  const graph = page.getByLabel("Inspect graph tab");
  const heap = page.getByRole("list", { name: "Heap array order" });
  await expect(graph.locator("option").filter({ hasText: /^T20 · Blocked/ })).toHaveCount(1);
  await expect(heap.getByRole("button", { name: /^Index 0, T21,/ })).toBeVisible();
  await expect(heap.getByRole("button", { name: /^Index 1, T30,/ })).toBeVisible();
  await expect(heap.getByRole("button", { name: /^Index 2, T40,/ })).toBeVisible();

  await runCommand(page, "SUSPEND 1", "Suspend 1: T21 (score 1)");
  await expect(graph.locator("option").filter({ hasText: /^T20 · Eligible/ })).toHaveCount(1);
  await expect(graph.locator("option").filter({ hasText: /^T21 · Suspended/ })).toHaveCount(1);
  await expect(heap.getByRole("button", { name: /^Index 0, T20,/ })).toBeVisible();
  await graph.selectOption("20");
  const details = page.getByRole("region", { name: "Tab details" });
  await expect(details.getByText("T20", { exact: true })).toBeVisible();

  await runCommand(page, "OPEN 21 parent=0 visits=8 idle=0", /^Error: tab id 21 .*used/);
  await expect(heap.getByRole("button", { name: /^Index 0, T20,/ })).toBeVisible();

  await runCommand(page, "CLOSE 20", "Closed T20");
  await expect(graph.locator("option").filter({ hasText: /^T21 · Suspended.*No parent$/ })).toHaveCount(1);
  await expect(heap.getByRole("button", { name: /^Index 0, T40,/ })).toBeVisible();
});

test("sessions isolate browser state and END stops command entry", async ({ page, browser, baseURL }) => {
  await page.goto("/");
  const firstResponse = await startSession(page);
  const firstBody: { session_id: string } = await firstResponse.json();
  await runCommand(page, "FORMULA idle", "Formula accepted.");
  await runCommand(page, "OPEN 777 parent=0 visits=0 idle=4", "Opened T777 (score 4)");

  const otherContext = await browser.newContext({ baseURL });
  try {
    const other = await otherContext.newPage();
    await other.goto("/");
    const secondResponse = await startSession(other);
    const secondBody: { session_id: string } = await secondResponse.json();
    expect(secondBody.session_id).not.toBe(firstBody.session_id);
    await runCommand(other, "LIST", /^Active:\s+none$/);
    await expect(page.getByRole("list", { name: "Heap array order" }).getByRole("button", {
      name: /\bT777\b/,
    })).toBeVisible();
  } finally {
    await otherContext.close();
  }

  await runCommand(page, "END", "Session ended.");
  await expect(page.getByRole("textbox", { name: "Command", exact: true })).not.toBeEditable();
  await expect(page.getByRole("button", { name: "Run" })).toBeDisabled();
  await startSession(page);
  await runCommand(page, "LIST", /^Active:\s+none$/);
});

test("a narrow viewport fits the page and accepts commands by keyboard", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await startSession(page);
  await runCommand(page, "FORMULA visits + idle", "Formula accepted.");
  await expect(page.getByRole("heading", { name: "Dependency graph" })).toBeVisible();
  await runCommand(page, "OPEN 91 parent=0 visits=2 idle=8", "Opened T91 (score 10)");
  const overflow = await page.evaluate(() => ({
    pixels: document.documentElement.scrollWidth - window.innerWidth,
    elements: [...document.querySelectorAll("body *")].filter((node) => {
      const { right } = node.getBoundingClientRect();
      return right > window.innerWidth + 1 && !node.closest(".tab-graph-canvas");
    }).slice(0, 12).map((node) => `${node.tagName}.${node.getAttribute("class")}`),
  }));
  expect(overflow.pixels, overflow.elements.join(", ")).toBeLessThanOrEqual(1);
  await page.getByRole("list", { name: "Heap array order" }).getByRole("button", {
    name: /\bT91\b/,
  }).click();
  const details = page.getByRole("dialog", { name: "Tab details" });
  await expect(details.getByText("T91", { exact: true })).toBeVisible();
  await details.getByRole("button", { name: "Close details" }).click();
  await expect(details).toBeHidden();
});
