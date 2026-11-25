import { expect, test, type Page } from "@playwright/test";
import { resolve } from "node:path";

test.setTimeout(180_000);

const mediaDir = resolve("tests/e2e/.tmp/media");

function sourceRow(page: Page, name: string) {
  return page.locator('[data-testid^="source-row-"]').filter({ hasText: name });
}

function libraryRow(page: Page, name: string) {
  return page.locator('[data-testid^="library-row-"]').filter({ hasText: name });
}

async function addSource(
  page: Page,
  input: {
    name: string;
    kind: "local" | "openlist";
    path?: string;
    baseUrl?: string;
    token?: string;
  },
): Promise<void> {
  await page.goto("/sources");
  await page.getByTestId("source-add").click();
  const drawer = page.getByRole("dialog");
  await expect(drawer).toBeVisible();

  if (input.kind === "openlist") {
    await drawer.getByTestId("source-type").getByText("OpenList").click();
    await drawer
      .getByTestId("source-base-url")
      .locator("input")
      .fill(input.baseUrl ?? "");
    await drawer
      .getByTestId("source-token")
      .locator("input")
      .fill(input.token ?? "mock-token");
  } else {
    await drawer
      .getByTestId("source-base-path")
      .locator("input")
      .fill(input.path ?? mediaDir);
  }
  await drawer.getByTestId("source-name").locator("input").fill(input.name);
  await drawer.getByRole("button", { name: "保存" }).click();

  const row = sourceRow(page, input.name);
  await expect(row).toBeVisible();
  await expect(row.getByText("未通过写入预检")).toBeVisible();
}

async function preflight(
  page: Page,
  name: string,
  expectedMessage: string,
  expectedPath: string,
): Promise<void> {
  const row = sourceRow(page, name);
  await row.getByRole("button", { name: "写入预检" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByTestId("preflight-path").locator("input")).toHaveValue(expectedPath);
  await dialog.getByRole("button", { name: "开始预检" }).click();
  await expect(dialog.getByText(expectedMessage)).toBeVisible();
  await dialog.getByLabel("关闭").click();
  await expect(dialog).toBeHidden();
}

async function selectWizardSource(page: Page, name: string): Promise<void> {
  const select = page.getByTestId("wizard-source");
  await expect(select.locator("option", { hasText: name })).toHaveCount(1);
  await select.selectOption({ label: name });
}

test("asset flow", async ({ page }) => {
  // 1. First boot redirects to setup; creating the admin lands on the dashboard.
  await page.goto("/");
  await page.waitForURL((url) => url.pathname === "/setup");
  await page.locator("#username").fill("admin");
  await page.locator("#password").fill("password123");
  await page.locator("#confirmPassword").fill("password123");
  await page.getByRole("button", { name: "创建管理员" }).click();
  await page.waitForURL((url) => url.pathname === "/");
  await expect(page.getByText("空闲")).toBeVisible();

  // 2. Local source: save auto-tests the connection, preflight proves it writable.
  await addSource(page, { name: "E2E 本地", kind: "local", path: mediaDir });
  await preflight(page, "E2E 本地", "目录可写", mediaDir);
  await expect(sourceRow(page, "E2E 本地").getByText("可写", { exact: true })).toBeVisible();

  // 3. Writable OpenList source.
  await addSource(page, {
    name: "E2E OpenList 可写",
    kind: "openlist",
    baseUrl: "http://127.0.0.1:5244",
  });
  await preflight(page, "E2E OpenList 可写", "OpenList 目录可写", "/");
  await expect(
    sourceRow(page, "E2E OpenList 可写").getByText("可写", { exact: true }),
  ).toBeVisible();

  // 4. Read-only OpenList source: writable stays false, the reason is shown.
  await addSource(page, {
    name: "E2E OpenList 只读",
    kind: "openlist",
    baseUrl: "http://127.0.0.1:5245",
  });
  const readOnlyRow = sourceRow(page, "E2E OpenList 只读");
  await readOnlyRow.getByRole("button", { name: "写入预检" }).click();
  const readOnlyDialog = page.getByRole("dialog");
  await expect(readOnlyDialog.getByTestId("preflight-path").locator("input")).toHaveValue("/");
  await readOnlyDialog.getByRole("button", { name: "开始预检" }).click();
  await expect(readOnlyDialog.getByText("只读", { exact: true })).toBeVisible();
  await readOnlyDialog.getByLabel("关闭").click();
  await expect(readOnlyDialog).toBeHidden();
  await expect(readOnlyRow.getByText("只读", { exact: true })).toBeVisible();

  // 5. TV library on the local source: detail overview starts empty but writable.
  await page.goto("/libraries/new");
  await page.getByTestId("wizard-name").locator("input").fill("E2E 剧集库");
  await page.getByTestId("wizard-next").click();
  await selectWizardSource(page, "E2E 本地");
  await expect(page.getByTestId("wizard-root-path").locator("input")).toHaveValue(mediaDir);
  await page.getByTestId("wizard-next").click();
  await page.getByTestId("wizard-create").click();
  await page.waitForURL(/\/libraries\/\d+$/);
  await expect(page.getByRole("heading", { name: "E2E 剧集库" })).toBeVisible();
  await expect(page.getByTestId("library-stats")).toContainText("0");
  await expect(page.getByText("可写", { exact: true }).first()).toBeVisible();

  // 6. Anime library on the read-only source shows the read-only banner.
  await page.goto("/libraries/new");
  await page.getByTestId("wizard-name").locator("input").fill("E2E 动漫库");
  await page.getByTestId("wizard-media-type").getByText("动漫").click();
  await page.getByTestId("wizard-next").click();
  await selectWizardSource(page, "E2E OpenList 只读");
  await page.getByTestId("wizard-root-path").locator("input").fill("/anime");
  await page.getByTestId("wizard-next").click();
  await page.getByTestId("wizard-create").click();
  await page.waitForURL(/\/libraries\/\d+$/);
  await expect(page.getByRole("heading", { name: "E2E 动漫库" })).toBeVisible();
  await expect(page.getByText("只读媒体库")).toBeVisible();
  await expect(page.getByText("只读", { exact: true }).first()).toBeVisible();

  // 7. Duplicate root conflict lists the existing library and blocks creation.
  await page.goto("/libraries/new");
  await page.getByTestId("wizard-name").locator("input").fill("E2E 重复");
  await page.getByTestId("wizard-next").click();
  await selectWizardSource(page, "E2E 本地");
  await expect(page.getByText("根路径与已有媒体库重叠")).toBeVisible();
  await expect(page.getByText("E2E 剧集库")).toBeVisible();
  await page.getByTestId("wizard-next").click();
  await expect(page.getByTestId("wizard-create")).toBeDisabled();

  // 8. A referenced source cannot be deleted; the referencing library is listed.
  await page.goto("/sources");
  await sourceRow(page, "E2E 本地").getByRole("button", { name: "删除" }).click();
  const deleteDialog = page.getByRole("alertdialog");
  await expect(deleteDialog).toContainText("E2E 剧集库");
  await expect(deleteDialog.getByRole("button", { name: "删除" })).toBeDisabled();
  await deleteDialog.getByRole("button", { name: "取消" }).click();
  await expect(deleteDialog).toBeHidden();

  // 9. Mobile: both asset pages fit 375px and row actions stay reachable.
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/sources");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
    ),
  ).toBe(true);
  await expect(sourceRow(page, "E2E 本地").getByRole("button", { name: "编辑" })).toBeVisible();

  await page.goto("/libraries");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
    ),
  ).toBe(true);
  await expect(libraryRow(page, "E2E 剧集库").getByRole("button", { name: "概览" })).toBeVisible();
});
