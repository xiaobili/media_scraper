import { expect, test, type Page } from "@playwright/test";
import { resolve } from "node:path";
import { expectNoSeriousViolations } from "./a11y";

test.setTimeout(180_000);
test.use({ colorScheme: "dark" });

const mediaDir = resolve("tests/e2e/.tmp/media");

function sourceRow(page: Page, name: string) {
  return page.locator('[data-testid^="source-row-"]').filter({ hasText: name });
}

function libraryRow(page: Page, name: string) {
  return page.locator('[data-testid^="library-row-"]').filter({ hasText: name });
}

async function expectMobileLayout(page: Page): Promise<void> {
  await expect(page.getByTestId("mobile-tab-bar")).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
    ),
  ).toBe(true);
}

async function expectCardTable(page: Page): Promise<void> {
  await expect(page.locator(".data-table--cards thead").first()).toBeHidden();
}

function screenshotOptions(page: Page) {
  return {
    animations: "disabled" as const,
    caret: "hide" as const,
    maxDiffPixelRatio: 0.01,
    mask: [
      page.locator(".relative-time"),
      page.getByTestId("activity-pill"),
      page.locator(".toast-host"),
    ],
  };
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
  await expectNoSeriousViolations(page, "setup");
  await page.locator("#username").fill("admin");
  await page.locator("#password").fill("password123");
  await page.locator("#confirmPassword").fill("password123");
  await page.getByRole("button", { name: "创建管理员" }).click();
  await page.waitForURL((url) => url.pathname === "/");
  await expect(page.getByText("空闲")).toBeVisible();
  await expectNoSeriousViolations(page, "dashboard");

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
  await expectNoSeriousViolations(page, "library overview");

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

  // 9. Scan the library from its detail page; the task ends in the task center.
  await page.goto("/libraries");
  await expect(libraryRow(page, "E2E 剧集库")).toBeVisible();
  await expectNoSeriousViolations(page, "libraries list");
  await libraryRow(page, "E2E 剧集库").getByRole("button", { name: "概览" }).click();
  await page.waitForURL(/\/libraries\/\d+$/);
  await page.getByTestId("library-scan").click();
  const scanDialog = page.getByRole("dialog");
  await expect(scanDialog.getByText("增量扫描")).toBeVisible();
  await scanDialog.getByRole("button", { name: "开始扫描" }).click();
  await expect(page.getByText("扫描任务已创建")).toBeVisible();

  await page.goto("/tasks");
  const scanRow = page.locator('[data-testid^="task-row-"]').filter({ hasText: "扫描" }).first();
  await expect(scanRow).toBeVisible();
  await expect(scanRow.getByText("已完成")).toBeVisible({ timeout: 30_000 });
  await scanRow.getByRole("button", { name: "详情" }).click();
  const taskDrawer = page.getByRole("dialog");
  await expect(taskDrawer.getByRole("heading", { name: "操作记录" })).toBeVisible();
  await expect(taskDrawer.getByText("任务结束: succeeded")).toBeVisible();
  await taskDrawer.getByLabel("关闭").click();
  await expect(taskDrawer).toBeHidden();

  // 9b. Review workbench: auto-match, serial batch lock+scrape, candidates, files.
  await page.goto("/review");
  const reviewEntry = page.locator(".review-entry__row").filter({ hasText: "E2E 剧集库" });
  await reviewEntry.getByRole("button", { name: "进入审核" }).click();
  await page.waitForURL(/\/libraries\/\d+\/review/);
  await expect(page.getByTestId("review-root")).toBeVisible();

  const reviewRows = page.locator('[data-testid^="series-row-"]');
  await expect(reviewRows).toHaveCount(2, { timeout: 30_000 });
  await expectNoSeriousViolations(page, "review workbench");
  await page.setViewportSize({ width: 1440, height: 900 });
  await expect(page).toHaveScreenshot("review.png", screenshotOptions(page));

  await page.getByTestId("review-auto-match").click();
  await expect(page.getByRole("alertdialog")).toContainText("已锁定的不会被覆盖");
  await page.getByTestId("confirm-auto-match").click();
  await page.getByTestId("review-state-low_confidence").click();
  await expect(reviewRows).toHaveCount(2, { timeout: 30_000 });

  await page.locator('[data-testid^="series-select-"]').nth(0).check();
  await page.locator('[data-testid^="series-select-"]').nth(1).check();
  await expect(page.getByTestId("batch-start")).toBeEnabled();
  await page.getByTestId("batch-start").click();
  await expect(page.locator(".batch-strip__item[data-status='done']")).toHaveCount(2, {
    timeout: 30_000,
  });

  await page.getByTestId("review-state-locked").click();
  await expect(reviewRows).toHaveCount(2, { timeout: 30_000 });
  const showRow = reviewRows.filter({ hasText: "Show" }).filter({ hasNotText: "Second" }).first();
  await showRow.click();
  await expect(page.getByTestId("review-detail")).toContainText("解析");
  await page.getByTestId("detail-tab-files").click();
  await expect(page.getByTestId("review-detail")).toContainText("Show.S01E01.mkv");
  await expect(page.getByTestId("review-detail")).toContainText("Show.S01E02.mkv");

  await page.setViewportSize({ width: 1024, height: 900 });
  await expect(page.getByTestId("candidate-query")).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.getByTestId("candidate-query").locator("input").fill("Show");
  await page.getByTestId("candidate-search").click();
  const candidateCard = page.locator('[data-testid^="candidate-card-"]');
  await expect(candidateCard).toHaveCount(1, { timeout: 30_000 });
  await expect(candidateCard).toContainText("已锁定");

  await page.getByTestId("detail-scrape").click();
  await expect(page.getByText("刮削任务已创建")).toBeVisible();
  await page.reload();
  await expect(page).toHaveURL(/state=locked/);
  await expect(page.getByTestId("review-detail")).toContainText("已锁定");
  const reviewUrl = page.url();

  // 9c. Plan loop: generate → confirm → execute → undo.
  await page.goto("/tasks?type=scrape&page_size=50");
  const scrapeRows = page.locator('[data-testid^="task-row-"]').filter({ hasText: "刮削" });
  await expect(scrapeRows.first()).toBeVisible();
  await expect(scrapeRows.filter({ hasText: "已完成" })).toHaveCount(3, { timeout: 30_000 });
  await expectNoSeriousViolations(page, "tasks");

  const libraryId = new URL(reviewUrl).pathname.split("/")[2];

  await page.goto(`/libraries/${libraryId}?tab=series`);
  await expect(page.getByTestId("series-table")).toBeVisible();
  await expect(page.locator('[data-testid^="series-table-row-"]').first()).toBeVisible();
  await expectNoSeriousViolations(page, "library series");

  await page.goto(`/libraries/${libraryId}?tab=exclusions`);
  await expect(page.getByTestId("exclusions-editor")).toBeVisible();
  await expectNoSeriousViolations(page, "library exclusions");

  await page.goto(`/libraries/${libraryId}?tab=templates`);
  await expect(page.getByTestId("template-editor")).toBeVisible();
  await expectNoSeriousViolations(page, "library templates");

  await page.goto(`/libraries/${libraryId}`);
  await page.getByTestId("library-generate-plan").click();
  const planDialog = page.getByRole("dialog");
  await expect(planDialog.getByTestId("plan-create-form")).toContainText("只生成计划，不写文件");
  await planDialog.getByTestId("plan-mode").getByText("整理归档").click();
  await planDialog.getByTestId("plan-create-submit").click();
  await page.waitForURL(/\/plans\/\d+$/, { timeout: 30_000 });
  const planUrl = page.url();
  await expect(page.getByTestId("plan-status")).toContainText("草稿");
  await expect(page.getByTestId("plan-kpi-total")).toContainText("3");
  await expect(page.locator('[data-testid^="plan-row-"]')).toHaveCount(3);
  await expectNoSeriousViolations(page, "plan detail");

  await page.getByTestId("plan-action-confirm").click();
  await expect(page.getByTestId("confirm-arm")).toBeVisible();
  await expect(page.getByTestId("confirm-arm-submit")).toBeDisabled();
  await page.getByTestId("confirm-arm-checkbox").check();
  await page.getByTestId("confirm-arm-submit").click();
  await expect(page.getByTestId("plan-status")).toContainText("已确认");

  await page.getByTestId("plan-action-execute").click();
  const executeDialog = page.getByRole("alertdialog");
  await expect(executeDialog).toContainText("目标已存在则默认跳过");
  await page.getByTestId("plan-execute-confirm").click();
  await expect(page.getByTestId("plan-status")).toContainText("已完成", { timeout: 30_000 });
  await expect(page.getByTestId("plan-result")).toContainText("成功 3");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
    ),
  ).toBe(true);
  await expect(page).toHaveScreenshot("plan-ledger.png", screenshotOptions(page));

  await page.getByTestId("plan-action-undo").click();
  const undoDialog = page.getByRole("alertdialog");
  await expect(undoDialog).toContainText("只删除本工具新建的 NFO");
  await page.getByTestId("plan-undo-confirm").click();
  await expect(page.getByTestId("plan-status")).toContainText("已撤销", { timeout: 30_000 });
  await expect(page.getByTestId("plan-action-undo")).toHaveCount(0);

  await page.goto("/plans");
  await expect(page.locator('[data-testid^="plan-row-"]').first()).toBeVisible();
  await expectNoSeriousViolations(page, "plans list");

  await page.goto("/settings");
  await expect(page.getByTestId("settings-page")).toBeVisible();
  await expect(page.getByTestId("providers-save")).toBeVisible();
  await expectNoSeriousViolations(page, "settings");

  // 10. SSE failure shows the offline pill; reconnect returns to idle.
  await page.route("**/api/v1/events", (route) => route.abort());
  await page.reload();
  await expect(page.getByTestId("activity-pill")).toContainText("离线，正在重连", {
    timeout: 15_000,
  });
  await page.unroute("**/api/v1/events");
  await expect(page.getByTestId("activity-pill")).toContainText("空闲", { timeout: 30_000 });

  // 11. Mobile: tables become cards and the bottom tab bar is available.
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/sources");
  await expectMobileLayout(page);
  await expectCardTable(page);
  const editButton = sourceRow(page, "E2E 本地").getByRole("button", { name: "编辑" });
  await expect(editButton).toBeVisible();
  const editBox = await editButton.boundingBox();
  expect(editBox?.height ?? 0).toBeGreaterThanOrEqual(44);

  await page.goto("/libraries");
  await expectMobileLayout(page);
  await expectCardTable(page);
  await expect(libraryRow(page, "E2E 剧集库").getByRole("button", { name: "概览" })).toBeVisible();

  await page.goto("/tasks");
  await expectMobileLayout(page);
  await expectCardTable(page);
  await expect(
    page.locator('[data-testid^="task-row-"]').first().getByRole("button", { name: "详情" }),
  ).toBeVisible();

  await page.goto("/plans");
  await expectMobileLayout(page);
  await expectCardTable(page);

  await page.goto(`/libraries/${libraryId}?tab=series`);
  await expectMobileLayout(page);
  await expectCardTable(page);
  const seriesStateBox = await page.getByTestId("series-state").boundingBox();
  expect(seriesStateBox?.height ?? 0).toBeGreaterThanOrEqual(44);
  const seriesNextBox = await page.getByTestId("series-next").boundingBox();
  expect(seriesNextBox?.height ?? 0).toBeGreaterThanOrEqual(44);

  await page.goto("/settings");
  await expectMobileLayout(page);
  await expect(page.getByTestId("providers-save")).toBeVisible();
  const cacheSelectBox = await page.getByTestId("cache-provider").boundingBox();
  expect(cacheSelectBox?.height ?? 0).toBeGreaterThanOrEqual(44);
  const settingsSaveBox = await page.getByTestId("providers-save").boundingBox();
  expect(settingsSaveBox?.height ?? 0).toBeGreaterThanOrEqual(44);

  await page.getByTestId("mobile-tab-more").click();
  const moreDrawer = page.getByRole("dialog");
  await expect(moreDrawer.getByText("设置")).toBeVisible();
  await moreDrawer.getByLabel("关闭").click();
  await expect(moreDrawer).toBeHidden();

  // 12. Mobile review: queue / detail switch fits 375px.
  const mobileReviewUrl = new URL(reviewUrl);
  mobileReviewUrl.searchParams.delete("series");
  await page.goto(mobileReviewUrl.toString());
  await expectMobileLayout(page);
  await expect(page.getByTestId("review-queue")).toBeVisible();
  await page.locator('[data-testid^="series-row-"]').first().click();
  await expect(page.getByTestId("review-detail")).toBeVisible();
  await page.getByTestId("review-mobile-back").click();
  await expect(page.getByTestId("review-queue")).toBeVisible();

  // 13. Mobile plan ledger keeps its stacked layout and before/after labels.
  await page.goto(planUrl);
  await expect(page.locator('[data-testid^="plan-row-"]').first()).toBeVisible();
  await expectMobileLayout(page);
  await expect(page.getByTestId("plan-ledger")).toBeVisible();
  await expect(page.getByTestId("plan-ledger")).toContainText("执行前");
  await expect(page.getByTestId("plan-ledger")).toContainText("执行后");

  const barGeometry = await page.evaluate(() => {
    const bar = document.querySelector(".plan-action-bar")?.getBoundingClientRect();
    const tabs = document.querySelector('[data-testid="mobile-tab-bar"]')?.getBoundingClientRect();
    return { barBottom: bar?.bottom ?? null, tabsTop: tabs?.top ?? null };
  });
  expect(barGeometry.barBottom).not.toBeNull();
  expect(barGeometry.tabsTop).not.toBeNull();
  expect(barGeometry.barBottom!).toBeLessThanOrEqual(barGeometry.tabsTop! + 1);

  // 14. Login page axe scan (session cleared).
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.context().clearCookies();
  await page.goto("/login");
  await expect(page.locator("#username")).toBeVisible();
  await expectNoSeriousViolations(page, "login");
  await expect(page).toHaveScreenshot("login.png", screenshotOptions(page));
});

test("console snapshots", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/login");
  await page.locator("#username").fill("admin");
  await page.locator("#password").fill("password123");
  await page.getByRole("button", { name: "登录" }).click();
  await page.waitForURL((url) => url.pathname === "/");
  await expect(page.getByTestId("library-matrix")).toBeVisible();
  await expect(page).toHaveScreenshot("dashboard.png", screenshotOptions(page));

  await page.goto("/libraries");
  await expect(page.getByTestId("libraries-matrix")).toBeVisible();
  await expect(page).toHaveScreenshot("libraries.png", screenshotOptions(page));

  await page.goto("/settings");
  await expect(page.getByTestId("settings-nav")).toBeVisible();
  await expect(page).toHaveScreenshot("settings.png", screenshotOptions(page));

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/libraries");
  await expect(page.getByTestId("libraries-matrix")).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
    ),
  ).toBe(true);
  await expectNoSeriousViolations(page, "mobile libraries");

  await page.setViewportSize({ width: 768, height: 900 });
  await page.goto("/libraries");
  await expect(page.getByTestId("mobile-tab-bar")).toBeVisible();
  await expectNoSeriousViolations(page, "tablet libraries");
});
