import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const MIGRATED = [
  "src/components/media/SeriesRow.vue",
  "src/components/media/ReviewQueue.vue",
  "src/pages/ReviewPage.vue",
  "src/components/media/PosterFrame.vue",
  "src/components/media/ConfidenceMeter.vue",
  "src/components/media/CandidateCard.vue",
  "src/components/media/FileTable.vue",
  "src/components/media/SeasonBlock.vue",
  "src/components/media/ReviewSelectionStrip.vue",
  "src/components/media/CandidatePanel.vue",
  "src/components/media/ReviewStateFilter.vue",
  "src/components/media/SeriesDetailPanel.vue",
  "src/pages/ReviewEntryPage.vue",
  "src/components/plans/PlanSummaryBar.vue",
  "src/components/plans/PlanActionBar.vue",
  "src/components/plans/ConfirmArm.vue",
  "src/pages/PlanDetailPage.vue",
  "src/components/plans/SidecarChips.vue",
  "src/components/plans/PlanTaskStrip.vue",
  "src/components/plans/LedgerRow.vue",
  "src/components/plans/SeriesSidecars.vue",
  "src/components/plans/PlanLedger.vue",
  "src/components/plans/PlanCreateDialog.vue",
  "src/pages/PlansPage.vue",
  "src/components/settings/SettingsSection.vue",
  "src/components/settings/AppearanceSettings.vue",
  "src/components/settings/CacheSettings.vue",
  "src/components/settings/AccountSettings.vue",
  "src/components/settings/ProviderSettingsForm.vue",
  "src/components/settings/ProxySettingsForm.vue",
  "src/components/settings/SecretField.vue",
  "src/components/settings/SystemSettings.vue",
  "src/pages/SettingsPage.vue",
  "src/components/shell/ActivityPill.vue",
  "src/components/tasks/TaskProgress.vue",
  "src/components/tasks/TaskDrawer.vue",
  "src/pages/TasksPage.vue",
  "src/components/shell/CommandPalette.vue",
  "src/components/shell/ShortcutsDialog.vue",
  "src/components/shell/AppShell.vue",
  "src/components/libraries/ChipListEditor.vue",
  "src/components/libraries/ExclusionsEditor.vue",
  "src/components/libraries/DangerZone.vue",
  "src/components/libraries/ScanDialog.vue",
  "src/components/libraries/TemplateEditor.vue",
  "src/components/libraries/LibrarySettingsDrawer.vue",
  "src/components/media/SeriesTable.vue",
  "src/pages/LibraryDetailPage.vue",
  "src/pages/LibraryWizardPage.vue",
  "src/components/base/PathText.vue",
  "src/components/base/SourceStatus.vue",
  "src/components/sources/PreflightDialog.vue",
  "src/components/sources/SourceFormDrawer.vue",
  "src/pages/SourcesPage.vue",
  "src/pages/DashboardPage.vue",
  "src/pages/LibrariesPage.vue",
  "src/pages/DevTokensPage.vue",
] as const;

const LEGACY = /var\(--(?!(ms-|color-))[a-z0-9-]+\)/;

describe("invalid legacy utilities", () => {
  it("does not use text-md or text-danger anywhere in migrated files", () => {
    for (const file of MIGRATED) {
      const source = readFileSync(resolve(process.cwd(), file), "utf8");
      expect(source, file).not.toMatch(/\btext-md\b/);
      expect(source, file).not.toMatch(/\btext-danger\b/);
    }
  });
});

describe("base stylesheet", () => {
  it("uses only theme variables", () => {
    const base = readFileSync(resolve(process.cwd(), "src/styles/base.css"), "utf8");
    expect(base).not.toMatch(/var\(--(?!(ms-|color-|font-))/);
  });
});

describe.each(MIGRATED)("%s", (file) => {
  const source = readFileSync(resolve(process.cwd(), file), "utf8");

  it("has no scoped style block", () => {
    expect(source).not.toContain("<style");
  });

  it("has no legacy variables", () => {
    expect(source).not.toMatch(LEGACY);
  });
});
