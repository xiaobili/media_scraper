<script setup lang="ts">
import type { Tone } from "@/lib/labels";

defineProps<{
  tone: Tone;
  label: string;
  title?: string | undefined;
}>();
</script>

<template>
  <span class="status-badge" :class="`status-badge--${tone}`" :data-tone="tone" :title="title">
    <span class="status-badge__dot" aria-hidden="true" />
    <span>{{ label }}</span>
  </span>
</template>

<style scoped>
.status-badge {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--text);
  font-size: var(--text-xs);
  white-space: nowrap;
}

.status-badge__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--text-faint);
}

.status-badge--success .status-badge__dot {
  background: var(--success);
}

.status-badge--info .status-badge__dot {
  background: var(--info);
}

.status-badge--warning .status-badge__dot {
  background: var(--warning);
}

.status-badge--danger .status-badge__dot {
  background: var(--danger);
}

.status-badge--muted .status-badge__dot {
  background: var(--text-faint);
}
</style>
