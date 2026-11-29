<script setup lang="ts">
defineProps<{
  id: string;
  title: string;
  description?: string | undefined;
}>();
</script>

<template>
  <section
    :id="id"
    class="settings-section grid gap-3 rounded-xs border border-line bg-base-200 p-4"
    :data-testid="`settings-${id}`"
  >
    <header class="settings-section__header">
      <h2 class="settings-section__title">{{ title }}</h2>
      <p v-if="description" class="settings-section__description">{{ description }}</p>
    </header>
    <div class="settings-section__body">
      <slot />
    </div>
  </section>
</template>

<style scoped>
.settings-section__header {
  display: grid;
  gap: var(--space-1);
}

.settings-section__title {
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
}

.settings-section__description {
  max-width: 62ch;
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.settings-section__body {
  display: grid;
  gap: var(--space-4);
}
</style>
