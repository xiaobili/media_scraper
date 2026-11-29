<script setup lang="ts">
import type { Tone } from "@/lib/labels";

defineProps<{
  tone: Tone;
  label: string;
  title?: string | undefined;
}>();

const badgeClass: Record<Tone, string> = {
  success: "badge-success",
  info: "badge-info",
  warning: "badge-warning",
  danger: "badge-error",
  muted: "badge-ghost",
};

const dotClass: Record<Tone, string> = {
  success: "status-success",
  info: "status-info",
  warning: "status-warning",
  danger: "status-error",
  muted: "status-neutral",
};
</script>

<template>
  <span
    class="badge badge-outline badge-sm gap-2"
    :class="badgeClass[tone]"
    :data-tone="tone"
    :title="title"
  >
    <span class="status status-xs" :class="dotClass[tone]" aria-hidden="true" />
    <span>{{ label }}</span>
  </span>
</template>
