import { expect, test } from "@playwright/test";
import { resolve } from "node:path";

const mediaDir = resolve("tests/e2e/.tmp/media");

test("review state tags wrap without horizontal overflow", async ({ page }) => {
  await page.goto("/");
  await page.waitForURL((url) => url.pathname === "/setup");
  await page.locator("#username").fill("admin");
  await page.locator("#password").fill("password123");
  await page.locator("#confirmPassword").fill("password123");
  await page.getByRole("button", { name: "创建管理员" }).click();
  await page.waitForURL((url) => url.pathname === "/");

  await page.goto("/sources");
  await page.getByTestId("source-add").click();
  const sourceDrawer = page.getByRole("dialog");
  await sourceDrawer.getByTestId("source-base-path").locator("input").fill(mediaDir);
  await sourceDrawer.getByTestId("source-name").locator("input").fill("布局测试源");
  await sourceDrawer.getByRole("button", { name: "保存" }).click();
  await expect(sourceDrawer).toBeHidden();

  await page.goto("/libraries/new");
  await page.getByTestId("wizard-name").locator("input").fill("布局测试库");
  await page.getByTestId("wizard-next").click();
  const sourceSelect = page.getByTestId("wizard-source");
  await expect(sourceSelect.locator("option", { hasText: "布局测试源" })).toHaveCount(1);
  await sourceSelect.selectOption({ label: "布局测试源" });
  await page.getByTestId("wizard-next").click();
  await page.getByTestId("wizard-create").click();
  await page.waitForURL(/\/libraries\/\d+$/);

  const libraryId = new URL(page.url()).pathname.split("/")[2];
  await page.goto(`/libraries/${libraryId}/review`);
  await expect(page.getByTestId("review-queue")).toBeVisible();

  const filter = page.locator(".review-state-filter");
  await expect(filter).toHaveCSS("display", "flex");
  await expect(filter).toHaveCSS("flex-wrap", "wrap");

  const selected = page.getByTestId("review-state-locked");
  await selected.focus();
  await page.keyboard.press("Space");
  await expect(selected).toHaveAttribute("aria-pressed", "true");
  await expect(selected).toHaveCSS("outline-width", "2px");
  const activeBackground = await selected.evaluate(
    (element) => getComputedStyle(element).backgroundColor,
  );
  const inactiveBackground = await page
    .getByTestId("review-state-unmatched")
    .evaluate((element) => getComputedStyle(element).backgroundColor);
  expect(activeBackground).not.toBe(inactiveBackground);

  await page.setViewportSize({ width: 1440, height: 900 });
  const grid = page.locator(".review__grid");
  for (const width of [320, 240]) {
    await grid.evaluate((element, queueWidth) => {
      (element as HTMLElement).style.gridTemplateColumns = `${queueWidth}px minmax(0, 1fr)`;
    }, width);
    await expect(filter).toBeVisible();
    const layout = await filter.evaluate((element) => ({
      width: element.clientWidth,
      scrollWidth: element.scrollWidth,
      buttonRows: Array.from(element.children, (button) =>
        Math.round(button.getBoundingClientRect().top),
      ),
    }));
    expect(layout.width).toBe(width);
    expect(layout.scrollWidth).toBeLessThanOrEqual(width);
    expect(new Set(layout.buttonRows).size).toBeGreaterThan(1);
  }
});
