<script setup lang="ts">
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import Banner from "@/components/base/Banner.vue";
import Field from "@/components/base/Field.vue";

const { t } = useI18n();
const sample = ref("/media/tv");

const colorTokens = [
  "--bg",
  "--surface-1",
  "--surface-2",
  "--surface-3",
  "--line",
  "--text",
  "--text-muted",
  "--accent",
  "--info",
  "--success",
  "--warning",
  "--danger",
];

const typeScale: Array<[string, string]> = [
  ["--text-2xs", "11px"],
  ["--text-xs", "12px"],
  ["--text-sm", "13px"],
  ["--text-base", "14px"],
  ["--text-md", "16px"],
  ["--text-lg", "20px"],
  ["--text-xl", "25px"],
  ["--text-2xl", "32px"],
  ["--text-3xl", "40px"],
];

const spacing: Array<[string, string]> = [
  ["--space-1", "4px"],
  ["--space-2", "8px"],
  ["--space-3", "12px"],
  ["--space-4", "16px"],
  ["--space-5", "24px"],
  ["--space-6", "32px"],
  ["--space-7", "48px"],
  ["--space-8", "64px"],
];

const radii: Array<[string, string]> = [
  ["--radius-0", "0"],
  ["--radius-1", "2px"],
  ["--radius-2", "4px"],
];
</script>

<template>
  <main class="dev-tokens">
    <header class="dev-tokens__header">
      <h1>{{ t("dev.tokensTitle") }}</h1>
      <Banner tone="info">{{ t("dev.notice") }}</Banner>
    </header>

    <section class="dev-section">
      <h2>{{ t("dev.palette") }}</h2>
      <div class="theme-panel" data-theme="ms-dark">
        <h3>{{ t("dev.dark") }}</h3>
        <ul class="swatches">
          <li v-for="token in colorTokens" :key="`dark-${token}`" class="swatch">
            <span class="swatch__color" :style="{ background: `var(${token})` }" />
            <code>{{ token }}</code>
          </li>
        </ul>
      </div>
      <div class="theme-panel" data-theme="ms-light">
        <h3>{{ t("dev.light") }}</h3>
        <ul class="swatches">
          <li v-for="token in colorTokens" :key="`light-${token}`" class="swatch">
            <span class="swatch__color" :style="{ background: `var(${token})` }" />
            <code>{{ token }}</code>
          </li>
        </ul>
      </div>
    </section>

    <section class="dev-section">
      <h2>{{ t("dev.typography") }}</h2>
      <div v-for="[token, value] in typeScale" :key="token" class="type-row">
        <code class="type-row__token">{{ token }} · {{ value }}</code>
        <span :style="{ fontSize: `var(${token})`, lineHeight: 1.15 }">媒体库 Aa 0123</span>
      </div>
    </section>

    <section class="dev-section">
      <h2>{{ t("dev.spacing") }}</h2>
      <div class="spacing-grid">
        <div v-for="[token, value] in spacing" :key="token" class="spacing-row">
          <code>{{ token }} · {{ value }}</code>
          <span class="spacing-bar" :style="{ width: `var(${token})` }" />
        </div>
      </div>
      <div class="radius-grid">
        <div v-for="[token, value] in radii" :key="token" class="radius-item">
          <span
            class="radius-box"
            :style="{
              borderRadius: `var(${token})`,
              borderWidth: token === '--radius-0' ? '2px' : '1px',
            }"
          />
          <code>{{ token }} · {{ value }}</code>
        </div>
      </div>
    </section>

    <section class="dev-section">
      <h2>{{ t("dev.components") }}</h2>
      <div class="component-row">
        <AppButton variant="primary" data-testid="tokens-primary">
          {{ t("dev.primary") }}
        </AppButton>
        <AppButton>{{ t("dev.secondary") }}</AppButton>
        <AppButton variant="danger" data-testid="tokens-danger">{{ t("dev.danger") }}</AppButton>
        <AppButton loading>{{ t("dev.loading") }}</AppButton>
        <AppButton disabled>{{ t("dev.disabled") }}</AppButton>
      </div>

      <div class="field-grid">
        <Field id="dev-field-default" :label="t('dev.fieldLabel')">
          <template #default="{ id, describedBy, invalid }">
            <AppInput :id="id" v-model="sample" :described-by="describedBy" :invalid="invalid" />
          </template>
        </Field>
        <Field id="dev-field-hint" :label="t('dev.fieldLabel')" :hint="t('dev.fieldHint')">
          <template #default="{ id, describedBy, invalid }">
            <AppInput :id="id" v-model="sample" :described-by="describedBy" :invalid="invalid" />
          </template>
        </Field>
        <Field id="dev-field-error" :label="t('dev.fieldLabel')" :error="t('dev.fieldError')">
          <template #default="{ id, describedBy, invalid }">
            <AppInput :id="id" v-model="sample" :described-by="describedBy" :invalid="invalid" />
          </template>
        </Field>
      </div>

      <div class="banner-stack">
        <Banner tone="info">{{ t("dev.infoBanner") }}</Banner>
        <Banner tone="warning">{{ t("dev.warningBanner") }}</Banner>
        <Banner tone="danger">{{ t("dev.dangerBanner") }}</Banner>
      </div>
    </section>
  </main>
</template>

<style scoped>
.dev-tokens {
  display: grid;
  gap: var(--space-7);
  max-width: var(--content-max);
  margin: 0 auto;
  padding: var(--space-6) var(--gutter) var(--space-8);
}

.dev-tokens__header {
  display: grid;
  gap: var(--space-4);
}

.dev-tokens h1 {
  font-size: var(--text-2xl);
}

.dev-section {
  display: grid;
  gap: var(--space-4);
  padding-top: var(--space-4);
  border-top: 1px solid var(--line);
}

.dev-section h2 {
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
}

.theme-panel {
  display: grid;
  gap: var(--space-3);
  padding: var(--space-4);
  border: 1px solid var(--line);
  background: var(--bg);
  color: var(--text);
}

.theme-panel h3 {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.swatches {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.swatch {
  display: grid;
  gap: var(--space-1);
}

.swatch__color {
  height: 32px;
  border: 1px solid var(--line-strong);
}

code {
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  color: var(--text-muted);
}

.type-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-2) 0;
  border-bottom: 1px solid var(--line);
}

.type-row__token {
  white-space: nowrap;
}

.spacing-grid {
  display: grid;
  gap: var(--space-2);
}

.spacing-row {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

.spacing-bar {
  display: block;
  height: 8px;
  max-width: 100%;
  background: var(--accent);
}

.radius-grid {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-5);
}

.radius-item {
  display: grid;
  justify-items: center;
  gap: var(--space-2);
}

.radius-box {
  display: block;
  width: 48px;
  height: 48px;
  border-style: solid;
  border-color: var(--info);
}

.component-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.field-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: var(--space-4);
}

.banner-stack {
  display: grid;
  gap: var(--space-2);
}
</style>
