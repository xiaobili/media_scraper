<script setup lang="ts">
withDefaults(defineProps<{ tone?: "info" | "warning" | "danger" }>(), { tone: "info" });
</script>

<template>
  <div class="banner" :class="`banner--${tone}`" :role="tone === 'info' ? 'status' : 'alert'">
    <slot />
  </div>
</template>

<style scoped>
.banner {
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--line);
  border-left-width: 3px;
  border-radius: var(--radius-1);
  background: var(--surface-1);
  font-size: var(--text-sm);
}

.banner--info {
  border-left-color: var(--info);
}

.banner--warning {
  border-left-color: var(--warning);
}

.banner--danger {
  border-left-color: var(--danger);
}
</style>
