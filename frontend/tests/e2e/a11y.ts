import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

export async function expectNoSeriousViolations(page: Page, name: string): Promise<void> {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
  const blocking = results.violations.filter(
    (violation) => violation.impact === "serious" || violation.impact === "critical",
  );
  const context =
    blocking.length === 0
      ? null
      : await page.evaluate(() => {
          const element = document.querySelector(
            '[data-testid^="series-row-"] td[aria-hidden="true"]',
          );
          return {
            theme: document.documentElement.dataset.theme,
            faint: getComputedStyle(document.documentElement).getPropertyValue("--text-faint"),
            color: element ? getComputedStyle(element).color : null,
            background: element
              ? getComputedStyle(element.closest(".app-shell") ?? element).backgroundColor
              : null,
          };
        });
  expect(
    blocking.map(
      (violation) =>
        `${violation.id}: ${violation.nodes.map((node) => node.target.join(" ")).join(", ")}`,
    ),
    `${name} axe serious/critical ${JSON.stringify(context)}`,
  ).toEqual([]);
}
