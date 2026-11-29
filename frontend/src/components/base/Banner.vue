<script setup lang="ts">
type Tone = "info" | "warning" | "danger" | "success";

withDefaults(defineProps<{ tone?: Tone }>(), { tone: "info" });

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
  <div
    class="alert rounded-xs border border-line"
    :class="toneClass[tone]"
    :role="tone === 'info' ? 'status' : 'alert'"
  >
    <span class="status status-sm" :class="dotClass[tone]" aria-hidden="true" />
    <slot />
  </div>
</template>
