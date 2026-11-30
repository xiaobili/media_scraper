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
  "--color-base-100",
  "--color-base-200",
  "--color-base-300",
  "--color-base-content",
  "--color-primary",
  "--color-primary-content",
  "--color-secondary",
  "--color-accent",
  "--color-neutral",
  "--color-info",
  "--color-success",
  "--color-warning",
  "--color-error",
  "--ms-line",
  "--ms-line-strong",
  "--ms-surface-3",
  "--ms-muted",
  "--ms-faint",
  "--ms-focus",
  "--ms-grid",
];

const typeScale: Array<[string, string]> = [
  ["--text-2xs", "11px"],
  ["--text-xs", "12px"],
  ["--text-sm", "14px"],
  ["--text-base", "16px"],
  ["--text-lg", "18px"],
  ["--text-xl", "20px"],
  ["--text-2xl", "24px"],
  ["--text-3xl", "30px"],
  ["--text-4xl", "36px"],
];

const spacing: Array<[string, string]> = [
  ["space-1", "4px"],
  ["space-2", "8px"],
  ["space-3", "12px"],
  ["space-4", "16px"],
  ["space-5", "20px"],
  ["space-6", "24px"],
  ["space-8", "32px"],
  ["space-12", "48px"],
];

const radii: Array<[string, string]> = [
  ["--radius-selector", "2px"],
  ["--radius-field", "2px"],
  ["--radius-box", "2px"],
];
</script>

<template>
  <main
    class="dev-tokens mx-auto grid max-w-[1600px] gap-12 px-6 pb-16 pt-6 [&_code]:font-mono [&_code]:text-xs [&_code]:text-muted"
  >
    <header class="grid gap-4">
      <h1 class="text-[32px]">{{ t("dev.tokensTitle") }}</h1>
      <Banner tone="info">{{ t("dev.notice") }}</Banner>
    </header>

    <section class="grid gap-4 border-t border-line pt-4 [&_h2]:text-lg [&_h2]:font-semibold">
      <h2>{{ t("dev.palette") }}</h2>
      <div
        class="grid gap-3 rounded-xs border border-line bg-base-100 p-4 text-base-content [&_h3]:text-sm [&_h3]:font-medium"
        data-theme="ms-dark"
      >
        <h3>{{ t("dev.dark") }}</h3>
        <ul class="m-0 grid list-none grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-3 p-0">
          <li v-for="token in colorTokens" :key="`dark-${token}`" class="grid gap-1">
            <span class="h-8 border border-line-strong" :style="{ background: `var(${token})` }" />
            <code>{{ token }}</code>
          </li>
        </ul>
      </div>
      <div
        class="grid gap-3 rounded-xs border border-line bg-base-100 p-4 text-base-content [&_h3]:text-sm [&_h3]:font-medium"
        data-theme="ms-light"
      >
        <h3>{{ t("dev.light") }}</h3>
        <ul class="m-0 grid list-none grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-3 p-0">
          <li v-for="token in colorTokens" :key="`light-${token}`" class="grid gap-1">
            <span class="h-8 border border-line-strong" :style="{ background: `var(${token})` }" />
            <code>{{ token }}</code>
          </li>
        </ul>
      </div>
    </section>

    <section class="grid gap-4 border-t border-line pt-4 [&_h2]:text-lg [&_h2]:font-semibold">
      <h2>{{ t("dev.typography") }}</h2>
      <div
        v-for="[token, value] in typeScale"
        :key="token"
        class="flex items-baseline justify-between gap-4 border-b border-line py-2"
      >
        <code class="whitespace-nowrap">{{ token }} · {{ value }}</code>
        <span :style="{ fontSize: `var(${token})`, lineHeight: 1.15 }">媒体库 Aa 0123</span>
      </div>
    </section>

    <section class="grid gap-4 border-t border-line pt-4 [&_h2]:text-lg [&_h2]:font-semibold">
      <h2>{{ t("dev.spacing") }}</h2>
      <div class="grid gap-2">
        <div v-for="[token, value] in spacing" :key="token" class="flex items-center gap-3">
          <code>{{ token }} · {{ value }}</code>
          <span class="block h-2 max-w-full bg-primary" :style="{ width: value }" />
        </div>
      </div>
      <div class="flex flex-wrap gap-5">
        <div v-for="[token, value] in radii" :key="token" class="grid justify-items-center gap-2">
          <span
            class="block h-12 w-12 border-solid border-info"
            :style="{
              borderRadius: `var(${token})`,
              borderWidth: '1px',
            }"
          />
          <code>{{ token }} · {{ value }}</code>
        </div>
      </div>
    </section>

    <section class="grid gap-4 border-t border-line pt-4 [&_h2]:text-lg [&_h2]:font-semibold">
      <h2>{{ t("dev.components") }}</h2>
      <div class="flex flex-wrap items-center gap-3">
        <AppButton variant="primary" data-testid="tokens-primary">
          {{ t("dev.primary") }}
        </AppButton>
        <AppButton>{{ t("dev.secondary") }}</AppButton>
        <AppButton variant="danger" data-testid="tokens-danger">{{ t("dev.danger") }}</AppButton>
        <AppButton loading>{{ t("dev.loading") }}</AppButton>
        <AppButton disabled>{{ t("dev.disabled") }}</AppButton>
      </div>

      <div class="grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-4">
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

      <div class="grid gap-2">
        <Banner tone="info">{{ t("dev.infoBanner") }}</Banner>
        <Banner tone="warning">{{ t("dev.warningBanner") }}</Banner>
        <Banner tone="danger">{{ t("dev.dangerBanner") }}</Banner>
      </div>
    </section>
  </main>
</template>
