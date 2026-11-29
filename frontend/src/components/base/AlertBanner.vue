<script setup lang="ts">
type Tone = "info" | "warning" | "danger" | "success";

withDefaults(defineProps<{ tone?: Tone; title?: string }>(), { tone: "info", title: "" });

const toneClass: Record<Tone, string> = {
  info: "alert-info",
  warning: "alert-warning",
  danger: "alert-error",
  success: "alert-success",
};

const dotClass: Record<Tone, string> = {
  info: "status-info",
  warning: "status-warning",
  danger: "status-error",
  success: "status-success",
};
</script>

<template>
  <div class="alert rounded-none border border-line" :class="toneClass[tone]" role="alert">
    <span class="status status-sm" :class="dotClass[tone]" aria-hidden="true" />
    <div class="min-w-0 flex-1">
      <p v-if="title" class="text-xs font-semibold uppercase tracking-[0.08em]">{{ title }}</p>
      <div class="text-sm">
        <slot />
      </div>
    </div>
    <div v-if="$slots.actions" class="flex shrink-0 items-center gap-2">
      <slot name="actions" />
    </div>
  </div>
</template>
